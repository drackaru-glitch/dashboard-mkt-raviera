@echo off
REM Gera o FEFO.exe (empacotado com PyInstaller) e monta a pasta pronta pra entregar em
REM deploy\saida\FEFO-Amigo. Rode de novo sempre que quiser atualizar a versão de quem usa o
REM FEFO fora da Raviera — ele refaz o .exe com o código de hoje e recopia o banco/env atuais.
cd /d "%~dp0.."
cd backend

if not exist .venv\Scripts\python.exe (
    echo Nao achei o ambiente virtual em backend\.venv — rode esse .bat no mesmo PC onde o FEFO ja roda.
    exit /b 1
)

.venv\Scripts\python.exe -m pip install --quiet pyinstaller

del /q FEFO.spec 2>nul
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul

.venv\Scripts\python.exe -m PyInstaller --name FEFO --onedir --noconfirm ^
  --hidden-import apscheduler.triggers.cron ^
  --hidden-import apscheduler.triggers.interval ^
  --hidden-import apscheduler.executors.pool ^
  --hidden-import apscheduler.jobstores.memory ^
  --collect-submodules apscheduler ^
  --hidden-import passlib.handlers.bcrypt ^
  --collect-submodules jose ^
  --collect-submodules email_validator ^
  --hidden-import uvicorn.lifespan.on ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.logging ^
  desktop_app.py

if errorlevel 1 (
    echo PyInstaller falhou — veja o erro acima antes de continuar.
    exit /b 1
)

cd ..
backend\.venv\Scripts\python.exe deploy\gerar_pacote_amigo.py
