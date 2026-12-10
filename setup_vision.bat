@echo off
setlocal
set "OLLAMA_EXE=ollama"
where ollama >nul 2>nul
if not errorlevel 1 goto found
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
    set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    goto found
)
echo Install Ollama for Windows from https://ollama.com/download/windows
echo Open the Ollama app, then run this script again.
exit /b 1
:found
"%OLLAMA_EXE%" list
if errorlevel 1 (
    echo Start the Ollama app so its local server is running, then retry.
    exit /b 1
)
echo Downloading gemma3:4b, a vision model of approximately 3.4 GB.
"%OLLAMA_EXE%" pull gemma3:4b
if errorlevel 1 exit /b 1
echo Vision model is ready. Enable screen reading in Chess Sparring.
