@echo off
setlocal EnableExtensions

set "SCRIPT_DIR=%~dp0"
set "BATCH_SCRIPT=%SCRIPT_DIR%png_to_webp_batch.py"

if not exist "%BATCH_SCRIPT%" (
    echo Missing batch script: "%BATCH_SCRIPT%"
    pause
    exit /b 1
)

set "PYTHON_CMD_EXE="
set "PYTHON_CMD_ARGS="

if "%PYTHON_CMD_EXE%"=="" if defined PYTHON_EXE call :try_python "%PYTHON_EXE%" ""

if "%PYTHON_CMD_EXE%"=="" (
    for %%P in (
        "%ProgramFiles%\Python313\python.exe"
        "%ProgramFiles%\Python312\python.exe"
        "%ProgramFiles%\Python311\python.exe"
        "%LocalAppData%\Programs\Python\Python313\python.exe"
        "%LocalAppData%\Programs\Python\Python312\python.exe"
        "%LocalAppData%\Programs\Python\Python311\python.exe"
    ) do (
        if "%PYTHON_CMD_EXE%"=="" call :try_python "%%~fP" ""
    )
)

if "%PYTHON_CMD_EXE%"=="" call :try_python "python" ""
if "%PYTHON_CMD_EXE%"=="" call :try_python "py" "-3"

:python_found
if "%PYTHON_CMD_EXE%"=="" (
    echo Python not found on PATH or in common install locations.
    echo.
    echo Set a full path before running, for example:
    echo   set PYTHON_EXE=C:\Program Files\Python313\python.exe
    echo   tools\run_png_to_webp_prompt.cmd
    pause
    exit /b 1
)

echo.
echo Source and destination can be typed or dragged into this window.
echo.

set /p "SRC=Source PNG root folder: "
set "SRC=%SRC:"=%"
if "%SRC%"=="" (
    echo Source folder is required.
    pause
    exit /b 1
)

if not exist "%SRC%" (
    echo Source folder does not exist: "%SRC%"
    pause
    exit /b 1
)

set /p "DST=Destination WEBP root folder: "
set "DST=%DST:"=%"
if "%DST%"=="" (
    echo Destination folder is required.
    pause
    exit /b 1
)

set /p "QUALITY=WebP quality 1-100 [85]: "
set "QUALITY=%QUALITY:"=%"
if "%QUALITY%"=="" set "QUALITY=85"

set /p "LOSSLESS=Use lossless mode? [y/N]: "
set "LOSSLESS_ARG="
if /I "%LOSSLESS%"=="y" set "LOSSLESS_ARG=--lossless"
if /I "%LOSSLESS%"=="yes" set "LOSSLESS_ARG=--lossless"

set /p "OVERWRITE=Overwrite existing .webp files? [y/N]: "
set "OVERWRITE_ARG="
if /I "%OVERWRITE%"=="y" set "OVERWRITE_ARG=--overwrite"
if /I "%OVERWRITE%"=="yes" set "OVERWRITE_ARG=--overwrite"

echo.
echo Running conversion...
echo Python: "%PYTHON_CMD_EXE%" %PYTHON_CMD_ARGS%
echo.

"%PYTHON_CMD_EXE%" %PYTHON_CMD_ARGS% "%BATCH_SCRIPT%" --src "%SRC%" --dst "%DST%" --quality %QUALITY% %LOSSLESS_ARG% %OVERWRITE_ARG%
set "EXITCODE=%ERRORLEVEL%"

echo.
if "%EXITCODE%"=="0" (
    echo Conversion completed successfully.
) else (
    echo Conversion exited with code %EXITCODE%.
)

pause
exit /b %EXITCODE%

:try_python
set "TRY_EXE=%~1"
set "TRY_ARGS=%~2"
if "%TRY_EXE%"=="" goto :eof
"%TRY_EXE%" %TRY_ARGS% --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PYTHON_CMD_EXE=%TRY_EXE%"
    set "PYTHON_CMD_ARGS=%TRY_ARGS%"
)
goto :eof
