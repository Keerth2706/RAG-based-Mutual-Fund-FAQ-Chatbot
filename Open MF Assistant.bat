@echo off
title Facts-Only MF Assistant
rem Double-click to start the app. It opens in your browser.
rem Keep this window open while you use the app; close it to stop the app.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Setting up for the first time, this takes a minute...
    python -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :error
)

if not exist "data\index\chunks.json" (
    echo Building the source index...
    ".venv\Scripts\python.exe" ingest.py --offline || goto :error
)

echo Starting Facts-Only MF Assistant... keep this window open while you use it.
rem no fixed port: Streamlit uses 8501, or the next free one if that is taken
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false || goto :error
goto :eof

:error
echo.
echo Something went wrong. See the messages above.
pause
