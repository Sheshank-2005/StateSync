@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo StateSync - Windows setup and start
echo ============================================
where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py"
) else (
  set "PY=python"
)
if not exist "venv\Scripts\python.exe" (
  echo Creating virtual environment...
  %PY% -m venv venv
  if errorlevel 1 goto error
)
echo Installing requirements...
venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto error
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
echo Applying database migrations...
venv\Scripts\python.exe manage.py migrate
if errorlevel 1 goto error
echo Checking Django configuration...
venv\Scripts\python.exe manage.py check
if errorlevel 1 goto error
echo Starting StateSync at http://127.0.0.1:8000/
echo Keep this window open while using the website.
venv\Scripts\python.exe manage.py runserver
goto end
:error
echo.
echo Setup failed. Read the error above and share it for help.
pause
:end
endlocal
