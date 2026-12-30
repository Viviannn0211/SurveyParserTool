@echo off
setlocal
cd /d "%~dp0.."
set "runtime="
if defined VIRTUAL_ENV call :probe "%VIRTUAL_ENV%\Scripts\python.exe"
if defined CONDA_PREFIX call :probe "%CONDA_PREFIX%\python.exe"
call :probe "%CD%\.venv\Scripts\python.exe"
for /f "delims=" %%P in ('where python.exe 2^>nul') do call :probe "%%P"
for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do call :probe "%%P"
call :probe "%USERPROFILE%\anaconda3\python.exe"
call :probe "%USERPROFILE%\miniconda3\python.exe"
call :probe "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not defined runtime (
    echo Please install Python 3.9 or later.
    pause
    exit /b 1
)
for %%P in ("%runtime%") do set "PATH=%%~dpPLibrary\bin;%PATH%"
"%runtime%" gui.py %*
if errorlevel 1 pause
exit /b

:probe
if defined runtime exit /b
if not exist "%~1" exit /b
if /i "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b
setlocal
set "PATH=%~dp1Library\bin;%PATH%"
"%~1" -c "import sys;sys.exit(sys.version_info[:2] < (3,9))" >nul 2>&1
endlocal & if "%errorlevel%"=="0" set "runtime=%~1"
exit /b
