@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" start.py
  goto finish
)
if exist "..\..\work\venv\Scripts\python.exe" if exist "..\..\work\facultyflow.sqlite3" (
  if not defined DJANGO_DB_PATH set "DJANGO_DB_PATH=%~dp0..\..\work\facultyflow.sqlite3"
  "..\..\work\venv\Scripts\python.exe" start.py
  goto finish
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,12))" >nul 2>&1
if not errorlevel 1 (
  py -3 start.py
  goto finish
)
python -c "import sys; sys.exit(sys.version_info < (3,12))" >nul 2>&1
if not errorlevel 1 (
  python start.py
  goto finish
)
echo Install Python 3.12 or newer, then open this file again.
pause
exit /b 1
:finish
if errorlevel 1 pause
