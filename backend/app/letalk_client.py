"""Leitura (só GET) da API interna do painel da Letalk — a mesma que a tela do Gestor usa.

A Letalk não tem chave de API oficial; o acesso é o cookie de sessão "x-account-auth-token" de
um usuário logado (LETALK_SESSION_TOKEN). Este módulo NUNCA grava nada na Letalk: só existem
funções de leitura aqui, de propósito. Rotas conferidas em 30/11/2026:

  GET /clients/count-or-search?search=<texto>  -> {"clients": [{id, name, contacts: [{data: {phone}}], ...}]}
  GET /clients/<id>                            -> {"client": {..., "tags": [{name, tags_associations: {created_at}}]}}
  GET /inbox/channel/chats-with-messages?instanceId=9167&text=<clientId>
                                               -> {"inboxChannelChats": [{clientId, status, attendance:
                                                   {userId, userName, createdAt, status}, ...}]}
     (conferida em 03/12/2026: `attendance` é o atendimento atual da conversa — quem atendeu)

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
    # Sessão vencida às vezes volta como redirecionamento pra tela de login (3xx) ou como página
    # HTML com 200 — antes isso virava "erro de rede" e o aviso só saía 18h depois.
    if resp.is_redirect:
        raise LetalkSemAcesso(f"Letalk redirecionou pro login (HTTP {resp.status_code}) — sessão expirada?")
    resp.raise_for_status()
    try:
        return resp.json()
    except ValueError:
        raise LetalkSemAcesso("Letalk respondeu uma página em vez de dados — sessão expirada?")


def buscar_clientes(texto: str) -> list[dict]:
    """Busca de contatos igual à caixa de busca do Gestor (nome ou telefone)."""
    return _get("/clients/count-or-search", {"search": texto}).get("clients") or []


def cliente(client_id: int | str) -> dict:
    return _get(f"/clients/{client_id}").get("client") or {}


INSTANCIA = 9167  # conta do Grupo Raviera na Letalk


def conversas(client_id: int | str) -> list[dict]:
    """Conversas do contato (a busca é aproximada: filtra pelo clientId exato)."""
    chats = _get("/inbox/channel/chats-with-messages", {"instanceId": INSTANCIA, "text": str(client_id)}).get("inboxChannelChats") or []
    return [c for c in chats if str(c.get("clientId")) == str(client_id)]


def mensagens(chat: dict) -> list[dict]:
    """Últimas 200 mensagens de uma conversa (da mais nova pra mais antiga). Atenção:
    `sentByCustomer: true` é mensagem do NOSSO lado (atendente ou bot)."""
    return _get("/inbox/channel/chat/messages", {
        "inboxChannelChatId": chat["id"], "inboxChannelId": chat.get("inboxChannelId"),
        "instanceId": INSTANCIA, "rowsPerPage": 200, "page": 0,
    }).get("inboxChannelChatMessages") or []
