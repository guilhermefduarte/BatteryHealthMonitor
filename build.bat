@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo === Battery Health Monitor: build ===
echo.

rem 1) Ambiente virtual
if not exist ".venv\Scripts\python.exe" (
    echo [1/5] A criar o ambiente virtual...
    python -m venv .venv || goto :erro
) else (
    echo [1/5] Ambiente virtual encontrado.
)
set "PY=.venv\Scripts\python.exe"

rem 2) Dependencias
echo [2/5] A instalar dependencias...
"%PY%" -m pip install --upgrade pip -q
"%PY%" -m pip install -r requirements-dev.txt -q || goto :erro

rem 3) Testes
echo [3/5] A correr os testes...
"%PY%" -m unittest discover -s tests || goto :erro

rem 4) Executavel
echo [4/5] A gerar o executavel...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
"%PY%" -m PyInstaller BatteryHealthMonitor.spec --noconfirm --clean || goto :erro

rem 5) Instalador (opcional: so se o Inno Setup 7 ou 6 estiver instalado)
for /f "usebackq delims=" %%v in (`%PY% -c "print(__import__('app_info').VERSAO)"`) do set "VERSAO=%%v"
set "ISCC="
for %%d in ("%ProgramFiles%\Inno Setup 7" "%ProgramFiles(x86)%\Inno Setup 7" "%LocalAppData%\Programs\Inno Setup 7" "%ProgramFiles(x86)%\Inno Setup 6" "%ProgramFiles%\Inno Setup 6" "%LocalAppData%\Programs\Inno Setup 6") do (
    if not defined ISCC if exist "%%~d\ISCC.exe" set "ISCC=%%~d\ISCC.exe"
)

if defined ISCC (
    echo [5/5] A gerar o instalador v%VERSAO%...
    "%ISCC%" /Q /DAppVersion=%VERSAO% installer.iss || goto :erro
    echo.
    echo Pronto!
    echo   Executavel: dist\BatteryHealthMonitor.exe
    echo   Instalador: installer\BatteryHealthMonitor-Setup-%VERSAO%.exe
) else (
    echo [5/5] Inno Setup nao encontrado: instalador ignorado.
    echo       Para o criar, instala o Inno Setup 7 ^(jrsoftware.org^) e volta a correr o build.bat.
    echo.
    echo Pronto!
    echo   Executavel: dist\BatteryHealthMonitor.exe
)
echo.
pause
exit /b 0

:erro
echo.
echo *** O build falhou. Ve as mensagens acima. ***
pause
exit /b 1
