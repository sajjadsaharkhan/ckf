@echo off
rem CKF bootstrap for Windows. See bootstrap.sh for usage.
setlocal
set CKF_HOME=%~dp0
where python >nul 2>nul
if errorlevel 1 (
  echo ckf: python 3.9+ is required and was not found on PATH. 1>&2
  exit /b 2
)
python "%CKF_HOME%install\installer.py" %*
