@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto badFolder
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONHOME="
set "PYTHONPATH="

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
    if not errorlevel 1 goto existing
    echo The existing .venv is unusable. See README.md to rebuild it.
    goto failed
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto launcher
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto python
echo Python 3.11+ is required. Install Python from https://www.python.org/downloads/windows/
echo Then reopen this file. See README.md for help.
goto failed

:existing
set "RUN=.venv\Scripts\python.exe"
goto launch

:launcher
set "RUN=py -3"
goto launch

:python
set "RUN=python"

:launch
%RUN% start.py --open %*
if errorlevel 1 goto failed
popd
exit /b 0

:failed
popd
pause
exit /b 1

:badFolder
echo Cannot access the project folder. Extract the complete repository to a local, writable folder.
pause
exit /b 1
