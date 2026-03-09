@echo off
REM Double-click this file or run: jarvis\run_jarvis.bat (from main5) or run_jarvis.bat (from jarvis)
REM It switches to the jarvis folder, installs deps, then starts Jarvis.

cd /d "%~dp0"
pip install -r requirements.txt
python run.py
pause
