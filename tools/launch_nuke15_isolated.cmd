@echo off
setlocal

rem Nuke 15 executable
set "NUKE_EXE=C:\Program Files\Nuke15.0v4\Nuke15.0.exe"

rem Per-version user profile root (Nuke uses %HOME%\.nuke)
set "NUKE15_HOME=%USERPROFILE%\nuke15_profile"

rem Menu/plugin path for this production only
set "NUKE_PATH=C:\Users\mr-admin\Documents\GITHUB\risc-tools"

if not exist "%NUKE_EXE%" (
    echo Nuke executable not found:
    echo   %NUKE_EXE%
    pause
    exit /b 1
)

if not exist "%NUKE15_HOME%\.nuke" (
    mkdir "%NUKE15_HOME%\.nuke" >nul 2>&1
)

set "HOME=%NUKE15_HOME%"

echo Nuke EXE: %NUKE_EXE%
echo HOME: %HOME%
echo NUKE_PATH: %NUKE_PATH%
echo.

"%NUKE_EXE%" %*
exit /b %ERRORLEVEL%
