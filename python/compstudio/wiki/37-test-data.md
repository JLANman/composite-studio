<!-- cat: Formula Student -->
# 37 · Test data (panels, raw data, pictures, videos)

The *Test data* page holds what came out of the test lab: one entry per physical **test panel**. Each panel is made with one sandwich layup and has two tests, a **3-point bend** and a **perimeter shear** test. The *Correlation with theory* section at the bottom of the page then compares these tests with theory (see *Test correlation*).

## A panel

| Field | Meaning |
|---|---|
| Panel name, test date, notes | Identification. Use the notes for manufacturing, cure, batch, fixture and the failure description. |
| Sandwich layup | The sandwich of the *Sandwich panels* page that the panel was made with. The theory for the panel's ratios always uses this layup. |
| 3-point bend, perimeter shear | Each has a raw load–displacement curve, notes, its own pictures, raw videos and raw files, and its **test fixture** (3PB: support span, specimen width, loading pad; PS: punch and support hole Ø). |

**Test fixture per panel.** The fixture inputs on each test card belong to the selected panel. They start at the *Test set-up* at the bottom of the page (the default for all panels). Change one, for example the support span of a panel tested over 500 mm, and only that panel uses it: its theory, its ratios and its SES check (the tubes are compared over the same span). A changed value is outlined and listed under the inputs; **Use set-up values** returns the panel to the defaults. Changing the set-up later changes every panel without its own value.
| Panel pictures and files | Media that belong to the whole panel, for example the layup or manufacturing photos. |

The list shows **3PB ✓ / PS ✓** for the tests that have a curve, and 📎 with the number of linked files.

## Raw data

* **Import raw data…** reads a CSV, TXT, TSV or DAT file. Metadata lines before the header are skipped, and semicolons and decimal commas are fine. In the import dialog you **select the data**:
  * the displacement, load and (optional) time columns, and their units. A time column named `…[ms]` is read as milliseconds.
  * the signs. *Negate displacement* and *Negate load* follow the selected columns (a mostly negative column is flipped) until you tick a box yourself.
  * the rows: the first and last data row keep only part of the record, for example to cut off the return stroke.

  A **live preview** shows load over displacement and, with a time column, load over time. Check that the load rises with positive displacement.

  The selection is remembered in the project, so the next file from the same machine opens with the same columns. Each curve also keeps its own selection. The curve is stored in the project, reduced to at most 2000 points, and the raw file itself is linked as *raw data*.
* **Re-select columns…** opens the dialog again on the curve's raw file (its saved path, else the linked raw file, else it asks). Use it to pick other channels or rows, or to add the time column to curves imported without one.
* **New panels from data files…** creates one panel per file in one go: pick the test type, then the files. Each panel is named after its file.
* **Paste curve** takes two columns from the clipboard.
* **Time column.** If the testing machine records a time for each data point, choose it as the *time column* in the import dialog (unit s, ms, min or h). The curve then stores the time too, which is needed for the video overlay. The panel's test status shows *time-stamped* or *no time column*.

## Pictures, raw videos and other files

* **+ Pictures…**, **+ Videos…** and **+ Raw / other files…** link files to the panel or to one of its tests. Click a thumbnail to show it in the **media viewer**: pictures are scaled to fit and videos play in the app. Double-click a thumbnail or use *Open in default app* for the system viewer.
* Files are **linked, not copied** into the `.pfoerd` project. Raw videos are often gigabytes, and the project is autosaved every few seconds. Each link stores the absolute path and the path relative to the project file. A file is found again:
  1. through the relative path, if the project folder was moved together with its files;
  2. else through the absolute path;
  3. else by its name inside the project's `<project>_media` folder.

  A file that cannot be found shows a red ✕.
* **File → Export project with media (.zip)…** packs the project and a copy of all its media into one zip for sharing, without changing your links (see *Getting started*).
* **Collect media into the project folder…** copies every linked file into `<project>_media/<panel>/<3pb | ps | panel>/` next to the `.pfoerd` file and links the copies. Use it before you share the project, for example on a team drive: the project file and its `_media` folder together are then complete. The original files are not changed.
* **Remove** only removes the link; the file stays on disk.

## Video with a load–displacement overlay

When a video belongs to a test whose raw data has a time column, the media viewer draws the load–displacement curve over the video:
* the full curve in grey;
* the part already run in blue;
* the current point in red, with the time, displacement and load.

**Synchronising is done by hand**, because the camera and the testing machine have separate clocks. Two settings are stored with each video:

| Setting | Meaning |
|---|---|
| Offset | The video time at which the data time is 0. |
| Speed | Data seconds per video second: 1 for real time. Slow motion recorded at 240 fps and played at 30 fps is 0.125. |

$$t_\text{data} = (t_\text{video} - \text{offset}) \cdot \text{speed}$$

1. Step to a frame you can identify in the data, for example first contact or the failure (load drop). Use *−1 s*, *◀ frame*, *frame ▶*, *+1 s* or the slider.
2. **Choose the force data point** that belongs to this frame in the small plot under the sync settings (load over time, or load over displacement):
   * click or drag to select the nearest sample; when zoomed in, the individual samples are shown as dots;
   * ← and → step one data point (Shift: ten);
   * the mouse wheel zooms around the cursor, and double-click resets the zoom;
   * *= peak load* and *= start of data* select those points.

   The chosen point is shown in green with its number, t, δ and P. The red marker is where the video is now, and the dashed line is the first sync point.
3. Press **Sync: this frame = chosen point**. This sets the offset so that the chosen sample's time falls on the current frame.
4. If the video is slow motion or its clock runs differently, go to a second, later event, choose its data point and press **2nd point: this frame = chosen point**. This sets the speed from the two points.

You can also type the offset and speed directly. *Overlay data* chooses which test's curve is shown (useful for videos stored at panel level). *Corner*, *Size* and *Show overlay* place the overlay. The overlay is shown in the app only; it is not burned into the video file.

## Moving overlays, picture overlays and exporting the video

* **Move and resize.**
  * Drag an overlay in the video to move it, and drag its bottom-right corner (the small square) to resize it.
  * The position is stored relative to the video picture, so it stays in place at any window size and in the export.
  * *Put the plot in a corner* snaps the load–displacement plot back to a corner. *Plot size* and the picture *Width* show the current width as a fraction of the video width, and you can type it too.
* **Picture overlays.** *+ Picture overlay…* puts any picture of the panel or its tests over the video, for example the team logo, the layup sketch or a photo of the failed panel.
  * *Other picture file…* links a new file to the test first, so *Collect media* and the panel export include it.
  * Each picture overlay has its own position, width, opacity and *Show* switch. Remove deletes only the overlay, not the picture.
* **Export video with overlays…** writes an MP4 (H.264) at the video's own resolution with every visible overlay burned in, exactly as placed on screen. The plot follows the video through the hand-set synchronisation.
  * Choose the whole video, only the part with test data (± 2 s), or from the current frame to the end.
  * The video is played once in the background, so the export takes about as long as the exported part. A progress window lets you cancel.
  * The **sound is exported** too, in sync with the picture (checked to 0.1 ms with a test video, also for part ranges). It is written as **mono** (the channels are mixed down), because Qt's stereo encoding would delay the sound by about 20 ms. A video without sound gives an export without sound.

## Export

The data that went in can be taken out again:
* **Export curve CSV…** for one test writes `time_s, displacement_mm, load_N`, or just displacement and load if there is no time column.
* **Save copy…** in a media strip copies the selected files, or all of them if none is selected, to a folder.
* **Export panel…** and **Export all panels…** write one folder per panel:

  | File | Contents |
  |---|---|
  | `info.txt` | Layup, date, notes, curve summary, the test/theory results and the video sync settings. |
  | `panel.json` | Everything, including the curves and video sync settings. |
  | `3pb/curve.csv`, `ps/curve.csv` | The curves. |
  | `panel/`, `3pb/`, `ps/` | Copies of every linked raw file, picture and video. |

  Files that cannot be found are listed in `info.txt` and in the message after the export.

## Parsed points & max gradient

The card *Parsed points & max gradient* shows, for the selected panel and test (3-point bend or perimeter shear), how the stiffness is found:
* the points picked from the recorded curve (300 by default) and the recorded curve, with displacement and force both starting at 0 at the first recorded point (the stiffness line starts where it crosses zero load; the analysis itself uses the toe-corrected curve, so k is unchanged);
* the linear segment and the two points with the highest positive gradient inside the linear elastic region;
* the stiffness line, the theory line, the peak, the end of the elastic region, and a summary box with k, both points, Δδ, ΔP and the R² check.

*◀ panel* and *panel ▶* step through the panels that have this test.

**Settings.** The point count, minimum spacing and R² limit come from the test set-up in *Correlation with theory* at the bottom of the page (defaults: 300 points, 1 mm, R² ≥ 0.995). If the set-up uses the load-window fit for its stiffness, the card says so; the chart always shows the max. two-point gradient.

**Exports.**
* *Export this chart…* writes PNG, SVG or PDF on a white background for reports, without the theory line.
* *Export all charts…* writes one chart per panel with this test into a folder.
* *Displacement from 0 in exports* (checkbox, set per test of each panel, also in the perimeter shear card): some data sets need the displacement shifted so it starts at 0. Ticked, the CSV and TXT exports write the displacement from the first recorded point; unticked, 3-point bend exports the toe-corrected and perimeter shear the raw displacement. The force always starts at 0 and the chart is not affected.
* *Export force + deflection TXT…* writes the same picked points as two text files, `…_force.txt` (kN) and `…_deflection.txt` (mm, toe-corrected); the force starts at 0, one value per line with a decimal comma and no header.
* *Export picked points CSV…* writes the picked points in two columns: load (kN, starting at 0 at the first recorded point) and the toe-corrected displacement (mm; the chart shifts it to start at 0, the export does not), with a decimal comma and `;` between the columns.

The method is described in wiki 36 (*Test correlation*).

## Perimeter shear: parsed points & peaks

The card *Perimeter shear — parsed points & peaks* parses the selected panel's shear curve into the set number of points (300 by default). It works like the gradient chart, with one difference: **every real peak is always included**.

* A real peak is a local maximum that stands out by at least 2 % of the maximum load, and the global maximum is always one.
* Each real peak replaces its nearest evenly spaced pick, so the count stays 300.
* With plain even picking, the highest load can fall between two picks. On a typical shear curve, for example, plain picking can read the peak load about 1 % low and miss every one of the real peaks.

**Peaks.**
* The automatic **1st peak** is the last maximum before the first load drop larger than the drop setting, which is the loaded skin punching through.
* The automatic **2nd peak** is the highest load after that drop, which is the second skin.
* Automatic peaks are drawn dashed, and open circles mark the other real peaks.

**Marking by hand.**
1. Choose *Marking: 1st peak* or *2nd peak*.
2. Click a parsed point. ← and → move the mark one parsed point (Shift: ten). The chart always shows the whole curve; the mouse wheel scrolls the page.
3. *Clear marks* goes back to the automatic peaks.

A marked peak is drawn filled. **The marked 1st peak replaces the automatic first failure everywhere**: the panel's shear strength and test/theory ratio, the stiffness window and the energy to the first peak in *Correlation with theory*. Marks are stored with the panel and cleared when the curve is re-imported.

**Exports.**
* *Export this chart…* writes PNG, SVG or PDF on a white background with the curve, the parsed points and the 1st and 2nd peak. A box at the bottom right reads out both peaks. In the export, marked and automatic peaks look the same.
* *Export all charts…* writes one chart per panel with a shear test.
* *Export parsed points CSV…* writes the parsed points in two columns, load (kN, starting at 0 at the first recorded point) and the raw displacement (mm), with a decimal comma and `;` between the columns (as the 3PB picked-points export).

## Combining the two tests

* **Combine with…** merges another panel into the selected one. Its 3PB or PS curve, media and notes move over,; a test left out of the correlation stays left out. This is for a panel whose 3PB and shear specimens were imported as two entries, for example `Panel_A` and `Panel_A_shear`. If both panels have a curve for the same test, the selected panel keeps its own curve.
* The **All panels** card shows both tests of every panel side by side: 3PB stiffness, peak load and test/theory ratios, the perimeter shear first-peak load and its ratio, and the number of pictures, videos and files.
* Each test is evaluated with the test set-up of its type in *Correlation with theory* (default: 3PB 275 mm × 400 mm span with a 25 mm pad, and a 25 mm punch in a 32 mm hole), with the panel's own fixture sizes where it has them.
* **Per layup** averages the ratios of all panels of a layup:

  | Test result | Knock-down it gives |
  |---|---|
  | 3PB stiffness ratio | kd stiffness |
  | 3PB strength ratio | kd strength |
  | Perimeter shear strength ratio | kd perimeter |

  The per-layup means are for information; the knock-downs for the SES zones come from the skin-thickness fits in *Correlation with theory → Knock-downs per sandwich layup*.

## Older projects

Projects from before this page kept their curves inside the correlation series. When such a project opens:

* every 3PB and perimeter shear specimen becomes a panel, with the series' layup and the raw file linked;
* a 3PB and a shear specimen with the **same name and layup** become one panel;
* others can be joined with *Combine with…*.

Core shear (ASTM C273) curves are not correlated; old series stay in the project file but are not used. The fixture and stiffness settings of the first old 3PB and perimeter shear series were taken over as the test set-up.
