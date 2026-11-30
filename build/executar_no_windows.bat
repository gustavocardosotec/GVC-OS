
@echo off
setlocal

where wsl.exe >nul 2>&1
if errorlevel 1 (
    echo WSL nao encontrado.
    echo Instale Debian ou Ubuntu pelo WSL.
    pause
    exit /b 1
)

set "GVC_BUILD_DIR=%~dp0"
set "WSLENV=GVC_BUILD_DIR/p:%WSLENV%"

echo Iniciando GVC OS Builder...

wsl.exe -e bash -lc "exec bash \"$GVC_BUILD_DIR/gerar_iso.sh\""

echo.
echo Processo finalizado.
pause
