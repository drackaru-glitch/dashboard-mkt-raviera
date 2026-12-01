"""Resolução de caminhos que funciona tanto rodando do código-fonte (`uvicorn app.main:app`
dentro de `backend/`) quanto empacotado como .exe pelo PyInstaller (ver `desktop_app.py`).

Rodando do código, cada caminho usa `__file__` normalmente. Empacotado, `__file__` aponta pra
dentro do bundle temporário do PyInstaller — por isso ali usamos a pasta do .exe (onde a gente
deixa `frontend/`, `media/` e o banco como pastas/arquivos normais ao lado dele).
"""

import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)


def app_dir() -> Path:
    """Pasta base do app: ao lado do .exe quando empacotado, raiz do repositório quando
    rodando do código-fonte (backend/app/paths.py -> app -> backend -> raiz)."""
    if FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent
