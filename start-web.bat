@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "OLLAMA_FLASH_ATTENTION=1"
set "OLLAMA_KV_CACHE_TYPE=q8_0"

curl -s http://127.0.0.1:11434/ >nul 2>nul
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe" (
        echo Ollama baslatiliyor...
        start "" "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"
        timeout /t 3 /nobreak >nul
    )
)

set "PY_CMD="
for /f "delims=" %%P in ('dir /b /ad "%LOCALAPPDATA%\Programs\Python\Python3*" 2^>nul') do (
    if exist "%LOCALAPPDATA%\Programs\Python\%%P\python.exe" set "PY_CMD=%LOCALAPPDATA%\Programs\Python\%%P\python.exe"
)
if not defined PY_CMD (
    where py >nul 2>nul && set "PY_CMD=py -3"
)
if not defined PY_CMD set "PY_CMD=python"

echo Yerel CTF RAG Asistani baslatiliyor...
echo Tarayicida http://127.0.0.1:8765 aciliyor...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8765"
%PY_CMD% "%~dp0rag_assistant.py" --web
pause
