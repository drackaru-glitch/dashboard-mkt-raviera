"""Monta a pasta pronta pra copiar pro PC de quem vai usar o FEFO fora da Raviera: o .exe
empacotado (já deve existir em backend/dist/FEFO, gerado pelo build_exe.bat), mais uma cópia do
banco de dados, do .env e do frontend com o menu de módulos escondido (só Meta Ads visível).

Roda depois do PyInstaller, nunca antes — é só montagem de pasta, não gera o .exe.
"""

import json
import shutil
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BACKEND = RAIZ / "backend"
DIST = BACKEND / "dist" / "FEFO"
SAIDA = RAIZ / "deploy" / "saida" / "FEFO-Amigo"

FLAG_ORIGINAL = "const SOMENTE_META = false;"
FLAG_LIGADA = "const SOMENTE_META = true;"

# False = a pessoa vê o FEFO inteiro, igual ao do Felipe (Funil de Leads incluso). Desde 01/12/2026
# o Renã usa a versão completa e atualizando sozinha (todos os tokens do .env vão junto).
SOMENTE_META = False

# Logins desta cópia ficam FORA do código (não vão pro GitHub): deploy/pacote_logins.local.json,
# ignorado pelo git. Formato:
#   {"login_email_real": "...@gruporaviera.com", "login_novo": "rena", "senha_nova": "...",
#    "usuarios_extras": [["lari", "Lari", "..."], ...]}
# Troca só NESSA cópia do banco, nunca no raviera.db de verdade.
_LOGINS = json.loads((Path(__file__).resolve().parent / "pacote_logins.local.json").read_text(encoding="utf-8"))
LOGIN_EMAIL_REAL = _LOGINS["login_email_real"]
LOGIN_NOVO = _LOGINS["login_novo"]
SENHA_NOVA = _LOGINS["senha_nova"]
# Usuários criados só nesta cópia (login simples, sem @), todos admin. (login, nome, senha)
USUARIOS_EXTRAS = [tuple(u) for u in _LOGINS.get("usuarios_extras", [])]


def _simplificar_login(caminho_db: Path):
    """Troca o e-mail/senha SÓ nesta cópia do banco (não no raviera.db de verdade que você usa
    no dia a dia) por um login mais simples de passar pra quem vai usar essa cópia."""
    from passlib.context import CryptContext

    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    hash_novo = pwd_context.hash(SENHA_NOVA)

    conn = sqlite3.connect(str(caminho_db))
    try:
        cur = conn.execute("UPDATE users SET email = ?, password_hash = ? WHERE email = ?", (LOGIN_NOVO, hash_novo, LOGIN_EMAIL_REAL))
        if cur.rowcount == 0:
            print(f"Aviso: não achei o usuário {LOGIN_EMAIL_REAL!r} nessa cópia do banco — login não foi trocado.")
        conn.commit()
    finally:
        conn.close()


def _criar_usuarios_extras(caminho_db: Path):
    """Cria (ou atualiza a senha de) cada login de USUARIOS_EXTRAS SÓ nesta cópia do banco."""
    from datetime import datetime

    from passlib.context import CryptContext

    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    conn = sqlite3.connect(str(caminho_db))
    try:
        for login, nome, senha in USUARIOS_EXTRAS:
            conn.execute(
                "INSERT INTO users (nome, email, password_hash, role, ativo, criado_em,"
                " ver_saldo, ver_investimento, ver_funil, ver_noticias)"
                " VALUES (?, ?, ?, 'admin', 1, ?, 1, 1, 1, 1)"
                " ON CONFLICT(email) DO UPDATE SET nome = excluded.nome,"
                " password_hash = excluded.password_hash, role = 'admin', ativo = 1",
                (nome, login, pwd_context.hash(senha), datetime.utcnow().isoformat(sep=" ")),
            )
        conn.commit()
    finally:
        conn.close()


def main():
    if not DIST.exists():
        raise SystemExit(f"Não achei {DIST} — rode build_exe.bat primeiro pra gerar o .exe.")

    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    SAIDA.mkdir(parents=True)

    # .exe + tudo que o PyInstaller empacotou junto
    shutil.copytree(DIST, SAIDA, dirs_exist_ok=True)

    # Banco e credenciais de hoje — a mesma cópia que a pessoa vai usar no dia a dia dela
    shutil.copy2(BACKEND / "raviera.db", SAIDA / "raviera.db")
    env = BACKEND / ".env"
    if env.exists():
        shutil.copy2(env, SAIDA / ".env")

    # Frontend com o menu de módulos escondido — só a flag muda, o resto é o mesmo arquivo
    frontend_saida = SAIDA / "frontend"
    frontend_saida.mkdir(exist_ok=True)
    shutil.copytree(RAIZ / "frontend" / "assets", frontend_saida / "assets", dirs_exist_ok=True)

    html = (RAIZ / "frontend" / "index.html").read_text(encoding="utf-8")
    if html.count(FLAG_ORIGINAL) != 1:
        raise SystemExit(
            f"Esperava achar exatamente 1 ocorrência de {FLAG_ORIGINAL!r} em index.html, achei {html.count(FLAG_ORIGINAL)}. "
            "A flag SOMENTE_META deve ter sido renomeada ou movida — ajuste este script antes de gerar o pacote."
        )
    if SOMENTE_META:
        html = html.replace(FLAG_ORIGINAL, FLAG_LIGADA)
    (frontend_saida / "index.html").write_text(html, encoding="utf-8")

    _simplificar_login(SAIDA / "raviera.db")
    _criar_usuarios_extras(SAIDA / "raviera.db")

    print(f"Pacote pronto em: {SAIDA}")
    print("Copie essa pasta inteira pro PC de destino e peça pra abrir o FEFO.exe lá dentro.")


if __name__ == "__main__":
    main()
