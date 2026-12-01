@echo off
title FEFO Master
REM Abre o FEFO com TODAS as funcionalidades, usando o codigo e os dados reais deste PC
REM (backend\raviera.db). Se o FEFO ja estiver rodando, so abre o navegador nele.
REM Para desligar o servidor, feche esta janela.
cd /d "%~dp0..\backend"

curl -s -m 3 -o nul http://127.0.0.1:8000/openapi.json
if not errorlevel 1 (
    echo O FEFO ja esta rodando - abrindo o navegador.
    if not defined FEFO_SEM_NAVEGADOR start "" http://127.0.0.1:8000
    ping -n 3 127.0.0.1 >nul
    exit /b 0
)

if not exist .venv\Scripts\python.exe (
    echo Nao achei o ambiente do FEFO em backend\.venv - este atalho precisa ficar no PC onde o FEFO foi instalado.
    pause
    exit /b 1
)

REM Abre o navegador alguns segundos depois, quando o servidor ja subiu
if not defined FEFO_SEM_NAVEGADOR start "" /b powershell -NoProfile -Command "Start-Sleep 5; Start-Process 'http://127.0.0.1:8000'"

echo FEFO rodando em http://127.0.0.1:8000 - feche esta janela para desligar.
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

echo.
echo O FEFO parou. Se foi um erro, ele aparece acima.
pause
