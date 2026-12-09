@echo off
rem Starts the application. The first run also installs what it needs.
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONDONTWRITEBYTECODE=1"
set "VENV=%LOCALAPPDATA%\VoiceComplaint\venv"
if exist "%VENV%\ready" goto start
echo Setting up for the first time. This takes about a minute...
py -3 -m venv "%VENV%" || goto failed
"%VENV%\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt || goto failed
echo ok> "%VENV%\ready"
:start
if /i "%~1"=="test" ("%VENV%\Scripts\python.exe" -m pytest -q -p no:cacheprovider tests) else ("%VENV%\Scripts\python.exe" main.py)
goto end
:failed
echo Setup failed. Check that Python 3.11 or later is installed and that you are online.
:end
if "%~1"=="" pause
