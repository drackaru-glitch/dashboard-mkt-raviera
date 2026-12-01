"""Leitura (só GET) da API interna do painel da Letalk — a mesma que a tela do Gestor usa.

A Letalk não tem chave de API oficial; o acesso é o cookie de sessão "x-account-auth-token" de
um usuário logado (LETALK_SESSION_TOKEN). Este módulo NUNCA grava nada na Letalk: só existem
funções de leitura aqui, de propósito. Rotas conferidas em 30/11/2026:

  GET /clients/count-or-search?search=<texto>  -> {"clients": [{id, name, contacts: [{data: {phone}}], ...}]}
  GET /clients/<id>                            -> {"client": {..., "tags": [{name, tags_associations: {created_at}}]}}

`tags_associations.created_at` é quando a etiqueta foi colocada NAQUELE contato (o
`created_at` da própria etiqueta é quando ela foi criada no painel — não serve).
"""

import httpx

from app.config import LETALK_API_URL, LETALK_SESSION_TOKEN


class LetalkSemAcesso(Exception):
    """Sessão vazia, expirada ou recusada — a rodada para inteira, não adianta insistir."""


def disponivel() -> bool:
    return bool(LETALK_SESSION_TOKEN)


def _get(caminho: str, params: dict | None = None) -> dict:
    if not LETALK_SESSION_TOKEN:
        raise LetalkSemAcesso("LETALK_SESSION_TOKEN vazio no .env")
    resp = httpx.get(
        f"{LETALK_API_URL}{caminho}",
        params=params,
        headers={"Cookie": f"x-account-auth-token={LETALK_SESSION_TOKEN}", "Accept": "application/json"},
        timeout=30,
    )
    if resp.status_code in (401, 403):
        raise LetalkSemAcesso(f"Letalk recusou o acesso (HTTP {resp.status_code}) — sessão expirada?")
    resp.raise_for_status()
    return resp.json()


def buscar_clientes(texto: str) -> list[dict]:
    """Busca de contatos igual à caixa de busca do Gestor (nome ou telefone)."""
    return _get("/clients/count-or-search", {"search": texto}).get("clients") or []


def cliente(client_id: int | str) -> dict:
    return _get(f"/clients/{client_id}").get("client") or {}
