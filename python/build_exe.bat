@echo off
rem Build a stand-alone Windows app folder: dist\CompositeStudio\CompositeStudio.exe (no Python needed to run it).
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run run.bat once first to create the virtual environment.
    exit /b 1
)
.venv\Scripts\python -m pip install -q "pyinstaller>=6.5" || goto :error
.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --name CompositeStudio ^
    --add-data "compstudio\wiki;compstudio\wiki" ^
    --add-data "compstudio\assets;compstudio\assets" ^
    --collect-data plotly ^
    --collect-submodules compstudio ^
    --exclude-module pandas --exclude-module tkinter ^
    compstudio\__main__.py || goto :error
echo.
echo Done: dist\CompositeStudio\CompositeStudio.exe  (zip the whole dist\CompositeStudio folder to share it)
exit /b 0
:error
echo Build failed.
exit /b 1
