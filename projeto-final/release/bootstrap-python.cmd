@echo off
setlocal
if exist "%TOWER_PYTHON_ENV%\Scripts\python.exe" (
    "%TOWER_PYTHON_ENV%\Scripts\python.exe" -I -S -c "pass" >nul 2>&1
    if not errorlevel 1 exit /b 0
)

call :create
if not errorlevel 1 exit /b 0
"%TOWER_UV%" --no-config python install --no-bin --no-registry "%TOWER_PYTHON_VERSION%"
if errorlevel 1 echo Verificando se o executavel do Python ja foi baixado...
call :create
if not errorlevel 1 exit /b 0
>&2 echo Nao foi possivel preparar o Python %TOWER_PYTHON_VERSION% do Tower AI.
exit /b 1

:create
rem Use the full patch directory. The minor version junction can fail on Windows.
for /d %%D in ("%UV_PYTHON_INSTALL_DIR%\cpython-%TOWER_PYTHON_VERSION%.*-windows-x86_64-none") do (
    if exist "%%D\python.exe" (
        "%%D\python.exe" -I -m venv --without-pip "%TOWER_PYTHON_ENV%"
        if not errorlevel 1 exit /b 0
    )
)
exit /b 1
