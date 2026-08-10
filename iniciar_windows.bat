@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  py -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)

if not exist ".env" (
  python scripts\prepare_env.py
  if errorlevel 1 exit /b 1
)

echo.
echo Sistema disponivel em http://localhost:8000
echo Pressione Ctrl+C para encerrar.
python -m app
endlocal
