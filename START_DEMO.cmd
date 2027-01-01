@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -B "%~dp0quickstart.py" %*
    goto done
)
where python.exe >nul 2>nul
if not errorlevel 1 (
    python -B "%~dp0quickstart.py" %*
    goto done
)
echo Python 3.10+ is required. Install it yourself and run this again.
pause
exit /b 1
:done
if errorlevel 1 pause
endlocal
