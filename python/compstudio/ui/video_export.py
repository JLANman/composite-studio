"""Export a video with its overlays burned in (MP4, H.264) using Qt Multimedia only (no ffmpeg needed).

The source is played (at normal speed, silently) into a QVideoSink and a QAudioBufferOutput. Every decoded frame is
drawn on with `compose(image, t_video)` and sent with its original time stamp to a QMediaRecorder through a
QVideoFrameInput; the sound goes, with its own time stamps, through a QAudioBufferInput (AAC, mixed down to mono, which
keeps it frame-exact: Qt's stereo AAC path adds ~20 ms delay). Both are shifted
by the start of the exported range, so picture and sound stay in sync. The export takes about as long as the exported
part of the video.
"""
from __future__ import annotations

import collections
import os

from PySide6.QtCore import QEventLoop, QObject, QTimer, QUrl
from PySide6.QtGui import QImage


def export_video(src: str, dst: str, compose, t0: float = 0.0, t1: float | None = None, progress=None, should_cancel=None) -> dict:
    """Write dst (.mp4). compose(QImage, t_video_s) draws on the frame in place. Frames from t0 to t1 (s) are exported.
    progress(fraction) is called now and then; should_cancel() → True aborts (the partial file is removed).
    Returns dict(frames, dropped_estimate, duration, path) or raises RuntimeError."""
    from PySide6.QtCore import QByteArray
    from PySide6.QtMultimedia import (QAudioBuffer, QAudioBufferInput, QAudioBufferOutput, QAudioFormat, QMediaCaptureSession, QMediaFormat,
                                      QMediaPlayer, QMediaRecorder, QVideoFrame, QVideoFrameInput, QVideoSink)
    loop = QEventLoop()
    st = dict(frames=0, started=False, done=False, error=None, last_t=None, fps=30.0, finishing=False, cancelled=False, audio=False,
              audio_s=0.0)
    queue = collections.deque()
    aqueue = collections.deque()
    # sound: decoded into one fixed format so the encoder input can be set up before playback. Mono on purpose: Qt's
    # stereo AAC encoding delays the sound by ~20 ms (one AAC block), mono stays exactly in sync with the picture.
    afmt = QAudioFormat()
    afmt.setSampleRate(48000)
    afmt.setChannelCount(1)
    afmt.setSampleFormat(QAudioFormat.Int16)
    abo = QAudioBufferOutput(afmt)
    ain = QAudioBufferInput(afmt)

    player = QMediaPlayer()
    sink = QVideoSink()
    player.setVideoSink(sink)
    player.setAudioBufferOutput(abo)
    session = QMediaCaptureSession()
    inp = QVideoFrameInput()
    session.setVideoFrameInput(inp)
    rec = QMediaRecorder()
    session.setRecorder(rec)
    fmt = QMediaFormat(QMediaFormat.FileFormat.MPEG4)
    fmt.setVideoCodec(QMediaFormat.VideoCodec.H264)
    rec.setMediaFormat(fmt)
    rec.setQuality(QMediaRecorder.Quality.VeryHighQuality)
    rec.setOutputLocation(QUrl.fromLocalFile(os.path.abspath(dst)))
    holder = QObject()  # keeps the lambdas' owner alive

    def push():
        while queue:
            if not inp.sendVideoFrame(queue[0]):
                break  # recorder busy: readyToSendVideoFrame calls us again
            queue.popleft()
        while st["audio"] and st["started"] and aqueue:
            if not ain.sendAudioBuffer(aqueue[0]):
                break
            aqueue.popleft()
        if st["finishing"] and not queue and not (st["audio"] and aqueue) and rec.recorderState() != QMediaRecorder.StoppedState:
            rec.stop()

    def on_audio(buf):
        """Sound of the exported range, time-shifted like the frames (partial buffers at the range ends are cut)."""
        if st["finishing"] or not st["audio"] or not buf.isValid():
            return
        f = buf.format()
        sr, bpf = f.sampleRate(), f.bytesPerFrame()
        n = buf.frameCount()
        start = buf.startTime() / 1e6 if buf.startTime() >= 0 else st["audio_s"]
        st["audio_s"] = start + n / sr
        a, b = 0, n
        if start < t0:
            a = min(n, int(round((t0 - start) * sr)))
        if t1 is not None and start + n / sr > t1:
            b = max(a, int(round((t1 - start) * sr)))
        if b <= a:
            return
        data = bytes(buf.constData())[a * bpf: b * bpf]
        rel = start + a / sr - t0
        aqueue.append(QAudioBuffer(QByteArray(data), f, int(round(rel * 1e6))))
        push()

    def finish():
        if st["finishing"]:
            return
        st["finishing"] = True
        player.stop()
        if not st["started"]:
            st["done"] = True
            loop.quit()
            return
        push()

    def on_frame(frame):
        if st["finishing"] or not frame.isValid():
            return
        t = frame.startTime() / 1e6 if frame.startTime() >= 0 else player.position() / 1000.0
        if t < t0 - 1e-6:
            return
        if t1 is not None and t > t1 + 1e-6:
            finish()
            return
        if should_cancel and should_cancel():
            st["cancelled"] = True
            finish()
            return
        img = frame.toImage()
        if img.isNull():
            return
        img = img.convertToFormat(QImage.Format_RGB32)
        compose(img, t)
        if not st["started"]:
            w, h = img.width() // 2 * 2, img.height() // 2 * 2  # H.264 needs even sizes
            rec.setVideoResolution(w, h)
            rec.setVideoFrameRate(st["fps"])
            rec.record()
            st["started"] = True
        if img.width() % 2 or img.height() % 2:
            img = img.copy(0, 0, img.width() // 2 * 2, img.height() // 2 * 2)
        out = QVideoFrame(img)
        rel = t - t0
        out.setStartTime(int(rel * 1e6))
        out.setEndTime(int((rel + 1.0 / st["fps"]) * 1e6))
        queue.append(out)
        st["frames"] += 1
        st["last_t"] = t
        push()
        if progress and player.duration() > 0:
            end = (t1 if t1 is not None else player.duration() / 1000.0)
            progress(min(1.0, max(0.0, (t - t0) / max(end - t0, 1e-6))))

    def on_status(s):
        if s == QMediaPlayer.MediaStatus.LoadedMedia and not player.isPlaying():
            try:
                from PySide6.QtMultimedia import QMediaMetaData
                fr = player.metaData().value(QMediaMetaData.Key.VideoFrameRate)
                if fr and float(fr) > 0:
                    st["fps"] = float(fr)
            except Exception:
                pass
            if player.hasAudio():  # the encoder gets a sound track only if the source has one
                st["audio"] = True
                session.setAudioBufferInput(ain)
                fmt.setAudioCodec(QMediaFormat.AudioCodec.AAC)
                rec.setMediaFormat(fmt)
                rec.setAudioSampleRate(48000)
                rec.setAudioChannelCount(1)
            if t0 > 0:
                player.setPosition(int(t0 * 1000))
            player.play()
        elif s == QMediaPlayer.MediaStatus.EndOfMedia:
            finish()
        elif s == QMediaPlayer.MediaStatus.InvalidMedia:
            st["error"] = "The video cannot be decoded."
            finish()

    def on_rec_state(s):
        if s == QMediaRecorder.StoppedState and st["finishing"]:
            st["done"] = True
            loop.quit()

    def on_rec_error(_e, msg):
        st["error"] = f"Encoder: {msg}"
        st["done"] = True
        player.stop()
        loop.quit()

    sink.videoFrameChanged.connect(on_frame)
    abo.audioBufferReceived.connect(on_audio)
    ain.readyToSendAudioBuffer.connect(push)
    player.mediaStatusChanged.connect(on_status)
    player.errorOccurred.connect(lambda _e, msg: (st.__setitem__("error", f"Player: {msg}"), finish()))
    inp.readyToSendVideoFrame.connect(push)
    rec.recorderStateChanged.connect(on_rec_state)
    rec.errorOccurred.connect(on_rec_error)
    player.setSource(QUrl.fromLocalFile(os.path.abspath(src)))
    QTimer.singleShot(6 * 3600 * 1000, loop.quit)  # safety
    loop.exec()
    del holder
    if st["cancelled"]:
        try:
            os.remove(dst)
        except OSError:
            pass
        raise RuntimeError("Export cancelled.")
    if st["error"]:
        raise RuntimeError(st["error"])
    if not st["frames"]:
        raise RuntimeError("No video frames were decoded in the chosen range.")
    span = (st["last_t"] - t0) if st["last_t"] is not None else 0.0
    return dict(frames=st["frames"], duration=span, fps=st["fps"], dropped_estimate=max(0, int(round(span * st["fps"])) + 1 - st["frames"]),
                path=rec.actualLocation().toLocalFile() or dst, audio=st["audio"])
