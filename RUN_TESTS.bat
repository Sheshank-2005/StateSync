@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo StateSync - Full Django Test Runner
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

echo Installing project requirements...
venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto error
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo [1/4] Django configuration check...
venv\Scripts\python.exe manage.py check
if errorlevel 1 goto error

echo.
echo [2/4] Checking for missing model migrations...
venv\Scripts\python.exe manage.py makemigrations --check --dry-run
if errorlevel 1 goto error

echo.
echo [3/4] Applying database migrations...
venv\Scripts\python.exe manage.py migrate
if errorlevel 1 goto error

echo.
echo [4/4] Running automated tests...
venv\Scripts\python.exe manage.py test
if errorlevel 1 goto error

echo.
echo ============================================
echo ALL AUTOMATED CHECKS PASSED
echo ============================================
echo To start the website, run START_STATESYNC.bat
pause
goto end

:error
echo.
echo ============================================
echo A CHECK FAILED
echo ============================================
echo Copy the complete error shown above and share it for troubleshooting.
pause

:end
endlocal
