"""Ponto de entrada do FEFO empacotado como aplicativo de mesa (ver deploy/build_exe.bat).

Ao abrir, sobe o mesmo backend de sempre na porta 8000 e abre o navegador padrão sozinho —
a pessoa só dá duplo clique no .exe, sem terminal, sem instalar Python. A sincronização com o
Meta roda do jeito que já roda hoje: o próprio `app.main` dispara uma sincronização em segundo
plano assim que o servidor sobe, se o último dado salvo tiver mais de 20h (ver
`_sync_atrasada_ao_ligar` em app/main.py) — não precisa de nada especial aqui pra isso.

Só pode fazer qualquer coisa que leia variável de ambiente ou __file__ DEPOIS de ajustar
DATABASE_URL e o diretório de trabalho — por isso os imports de app.* vêm depois disso, não no
topo do arquivo.
"""

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

PORTA = 8000


def _porta_livre(porta: int) -> bool:
    """Confere ANTES de subir o uvicorn, porque quando a porta já está ocupada (ex.: outro
    FEFO já rodando, ou o servidor de desenvolvimento no PC de quem está testando) o erro do
    uvicorn sai como SystemExit — que escapa de um `except Exception` e fecha a janela na hora,
    sem a pessoa conseguir ler nada."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", porta))
            return True
        except OSError:
            return False


def _preparar_ambiente() -> Path:
    """Empacotado, o .exe pode ser aberto com qualquer pasta corrente (duplo clique no
    Explorer, atalho, etc.) — fixa tudo relativo à pasta onde o .exe realmente está, nunca à
    pasta corrente do processo."""
    frozen = getattr(sys, "frozen", False)
    base = Path(sys.executable).resolve().parent if frozen else Path(__file__).resolve().parent
    os.chdir(base)
    if frozen:
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{(base / 'raviera.db').as_posix()}")
        env_path = base / ".env"
        if env_path.exists():
            from dotenv import load_dotenv

            load_dotenv(dotenv_path=str(env_path))
    return base


def _abrir_navegador():
    time.sleep(1.5)  # dá tempo do uvicorn subir antes de abrir a aba
    webbrowser.open(f"http://127.0.0.1:{PORTA}")


def main():
    _preparar_ambiente()

    if not _porta_livre(PORTA):
        print(
            f"\nNão consegui abrir o FEFO: a porta {PORTA} já está em uso por outro programa "
            "(pode ser outro FEFO já aberto, ou o servidor de desenvolvimento no PC de quem "
            "está testando). Feche o que estiver usando essa porta e abra o FEFO de novo."
        )
        input("\nPressione Enter para fechar esta janela.")
        return

    import uvicorn

    from app.main import app  # importa só agora, com o ambiente já ajustado

    threading.Thread(target=_abrir_navegador, daemon=True).start()
    print(f"FEFO rodando em http://127.0.0.1:{PORTA} — feche esta janela para desligar.")
    uvicorn.run(app, host="127.0.0.1", port=PORTA, log_level="info")


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit):
        # Sem isso, um erro fecha a janela instantaneamente e quem está usando nem consegue
        # ler o que aconteceu pra avisar — relevante aqui porque não tem terminal por perto.
        # Pega SystemExit também porque é assim que o uvicorn sai quando falha ao subir
        # (ex.: a checagem de porta acima tem uma brecha de corrida e a porta ocupa bem na hora).
        import traceback

        traceback.print_exc()
        input("\nO FEFO fechou com um erro (acima). Pressione Enter para fechar esta janela.")
