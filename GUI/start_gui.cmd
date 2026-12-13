@echo off
setlocal
cd /d "%~dp0.."
set "fallback="
set "qt5="
set "qt6="
if defined VIRTUAL_ENV call :probe "%VIRTUAL_ENV%\Scripts\python.exe"
if defined CONDA_PREFIX call :probe "%CONDA_PREFIX%\python.exe"
call :probe "%CD%\.venv\Scripts\python.exe"
for /f "delims=" %%P in ('where python.exe 2^>nul') do call :probe "%%P"
for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do call :probe "%%P"
call :probe "%USERPROFILE%\anaconda3\python.exe"
call :probe "%USERPROFILE%\miniconda3\python.exe"
call :probe "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
set "runtime=%fallback%"
if defined qt5 set "runtime=%qt5%"
if defined qt6 set "runtime=%qt6%"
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
if defined qt6 exit /b
if not exist "%~1" exit /b
if /i "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b
setlocal
set "PATH=%~dp1Library\bin;%PATH%"
"%~1" -c "import sys,tkinter,importlib.util as u;tkinter.Tcl();sys.exit(1 if sys.version_info[:2] < (3,9) else 6 if u.find_spec('PySide6') else 5 if u.find_spec('PyQt5') else 0)" >nul 2>&1
endlocal & set "kind=%errorlevel%"
if "%kind%"=="6" set "qt6=%~1"
if "%kind%"=="5" if not defined qt5 set "qt5=%~1"
if "%kind%"=="0" if not defined fallback set "fallback=%~1"
exit /b
