"""Backup diário do banco SQLite.

O banco guarda coisas que NÃO dá pra buscar de novo nas APIs: o histórico congelado de cada dia,
as etiquetas da Letalk, as vendas importadas, as coletas de concorrentes. Até a 0.61 ele existia
num arquivo só, num PC só, sem cópia nenhuma.

Usa a cópia online do próprio SQLite (`Connection.backup`), que é segura com o FEFO gravando ao
mesmo tempo — copiar o arquivo direto no meio de uma gravação pode gerar uma cópia corrompida.

Pasta: FEFO_BACKUP_DIR no .env, ou `backups/` ao lado do banco. Guarda as BACKUP_MANTER cópias
mais recentes (uma por dia).
"""

import os
import sqlite3
from datetime import date
from pathlib import Path

from app.config import DATABASE_URL

BACKUP_MANTER = 14
PREFIXO = "raviera-"


def _arquivo_do_banco() -> Path | None:
    if not DATABASE_URL.startswith("sqlite:///"):
        return None  # Postgres tem o próprio backup (pg_dump)
    return Path(DATABASE_URL.removeprefix("sqlite:///")).resolve()


def pasta_backup() -> Path | None:
    banco = _arquivo_do_banco()
    if not banco:
        return None
    pasta = os.environ.get("FEFO_BACKUP_DIR")
    return Path(pasta) if pasta else banco.parent / "backups"


def ultimo_backup() -> Path | None:
    pasta = pasta_backup()
    if not pasta or not pasta.exists():
        return None
    copias = sorted(pasta.glob(f"{PREFIXO}*.db"))
    return copias[-1] if copias else None


def fazer_backup(forcar: bool = False) -> Path | None:
    """Faz a cópia de hoje (se ainda não existe) e apaga as mais antigas que BACKUP_MANTER.
    Devolve o caminho da cópia criada, ou None se já havia a de hoje / não é SQLite."""
    banco = _arquivo_do_banco()
    pasta = pasta_backup()
    if not banco or not pasta or not banco.exists():
        return None
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{PREFIXO}{date.today().isoformat()}.db"
    if destino.exists() and not forcar:
        return None
    temporario = destino.with_suffix(".tmp")
    origem = sqlite3.connect(str(banco), timeout=60)
    try:
        copia = sqlite3.connect(str(temporario))
        try:
            origem.backup(copia)
        finally:
            copia.close()
    finally:
        origem.close()
    temporario.replace(destino)  # só vira .db quando a cópia terminou inteira

    for antiga in sorted(pasta.glob(f"{PREFIXO}*.db"))[:-BACKUP_MANTER]:
        try:
            antiga.unlink()
        except OSError:
            pass
    return destino
