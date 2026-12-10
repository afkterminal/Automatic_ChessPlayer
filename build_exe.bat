@echo off
setlocal
cd /d "%~dp0"
set "PYINSTALLER_CONFIG_DIR=%CD%\.tools\pyinstaller"
set "DIST_DIR=dist"
if not "%~1"=="" set "DIST_DIR=%~1"
set "PYTHON_EXE="
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
if defined PYTHON_EXE goto have_python
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv .venv
) else (
    python -m venv .venv
)
if errorlevel 1 goto fail
set "PYTHON_EXE=.venv\Scripts\python.exe"
:have_python
"%PYTHON_EXE%" -c "import tkinter, sys; assert sys.platform == 'win32', 'Use official Windows CPython, not MSYS2 Python'; r=tkinter.Tk(); r.withdraw(); r.destroy()"
if errorlevel 1 goto fail
"%PYTHON_EXE%" -m ensurepip --upgrade
if errorlevel 1 goto fail
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist engine\stockfish.exe (
    "%PYTHON_EXE%" tools\fetch_stockfish.py
    if errorlevel 1 goto fail
)
if not exist engine\Stockfish-source.zip goto fail
"%PYTHON_EXE%" -m unittest discover -s tests -v
if errorlevel 1 goto fail
"%PYTHON_EXE%" -m PyInstaller --noconfirm --clean --onefile --windowed --distpath "%DIST_DIR%" --name ChessSparring --add-binary "engine\stockfish.exe;engine" --add-data "engine\Stockfish-COPYING.txt;engine" --add-data "engine\Stockfish-source.zip;engine" --add-data "engine\manifest.json;engine" --add-data "LICENSE;." --add-data "THIRD_PARTY_NOTICES.md;." main.py
if errorlevel 1 goto fail
echo.
echo Built %DIST_DIR%\ChessSparring.exe - includes Python, Tk, Pillow, Stockfish, license and source.
exit /b 0
:fail
echo.
echo Build failed. See the error above. Use official 64-bit Windows CPython 3.12 or newer with Tcl/Tk.
exit /b 1
