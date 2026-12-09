"""API de Conversões do Meta: devolve as etapas do funil (lead, simulação, test drive, venda) ao
Meta, pra ele aprender quais leads viram cliente e a campanha poder otimizar em "Leads qualificados".

Dois destinos (conjuntos de dados):
- "FEFO – CRM" (empresa Raviera BMW/Consórcio, token do usuário do sistema): todas as marcas,
  menos as Jeep;
- "FEFO – CRM Jeep" (empresa Raviera Jeep/Ram, token pessoal do Felipe): as 4 Jeep, cujas contas
  são da DDM Stellantis e não puderam ser ligadas ao primeiro (ver config.META_CAPI_DATASET_JEEP).

Só vão leads de formulário do Meta (`Lead.meta_lead_id`): o id do lead é o que o Meta usa pra
ligar o evento ao anúncio. Bio do Instagram e WhatsApp ficam de fora por enquanto.

Regras do Meta que mandam no desenho:
- evento com mais de 7 dias é recusado, então só vai etapa recente (a sincronização roda várias
  vezes por dia, sobra folga);
- action_source "system_generated", custom_data.event_source "crm", lead_event_source = nome do CRM;
- telefone e e-mail vão em SHA-256, nunca em texto.

Modo em config.META_CAPI_MODO: "desligado" não faz nada; "teste" manda com test_event_code (só
aparece em Testar eventos, sem efeito em campanha); "ligado" manda de verdade.
"""

import hashlib
import json
from datetime import datetime, timedelta

import requests
from sqlalchemy.orm import Session

from app.config import (META_ACCESS_TOKEN, META_ACCESS_TOKEN_PESSOAL, META_API_VERSION, META_CAPI_DATASET_ID,
                        META_CAPI_DATASET_JEEP, META_CAPI_MODO, META_CAPI_TEST_CODE)
from app.models import Brand, ConversaoMetaEnvio, Lead, LeadEvento

NOME_DO_EVENTO = {"lead": "Lead", "simulacao": "Simulacao", "test_drive": "Test Drive", "venda": "Venda"}
LIMITE_IDADE = timedelta(days=6, hours=20)  # o Meta recusa depois de 7 dias; folga pro relógio
LOTE = 500  # o Meta aceita até 1000 eventos por chamada
CRM = "FEFO"


def _eh_jeep(nome_marca: str | None) -> bool:
    return (nome_marca or "").strip().lower().startswith("jeep")


def destinos() -> list[dict]:
    """Conjunto de dados, token e quais marcas vão pra cada um. `chave` entra no modo gravado em
    ConversaoMetaEnvio, pra o mesmo evento poder ir a dois conjuntos sem um bloquear o outro (o
    principal fica sem sufixo, como era antes de existir o da Jeep)."""
    d = [{"chave": "", "dataset": META_CAPI_DATASET_ID, "token": META_ACCESS_TOKEN, "jeep": False}]
    if META_CAPI_DATASET_JEEP and META_ACCESS_TOKEN_PESSOAL:
        d.append({"chave": "jeep", "dataset": META_CAPI_DATASET_JEEP, "token": META_ACCESS_TOKEN_PESSOAL, "jeep": True})
    return d


def _sha(valor: str) -> str:
    return hashlib.sha256(valor.encode("utf-8")).hexdigest()


def montar_evento(lead: Lead, ev: LeadEvento) -> dict:
    user_data: dict = {"lead_id": int(lead.meta_lead_id)}
    tel = "".join(c for c in (lead.telefone or "") if c.isdigit())
    if len(tel) >= 10:
        user_data["ph"] = [_sha(tel if tel.startswith("55") else "55" + tel)]
    email = (lead.email or "").strip().lower()
    if "@" in email:
        user_data["em"] = [_sha(email)]
    custom = {"event_source": "crm", "lead_event_source": CRM}
    if ev.etapa == "venda" and ev.valor:
        custom.update({"value": round(ev.valor, 2), "currency": "BRL"})
    return {
        "event_name": NOME_DO_EVENTO[ev.etapa],
        "event_time": int((ev.ocorrido_em.replace(tzinfo=None) - datetime(1970, 1, 1)).total_seconds()),  # UTC
        "event_id": f"fefo-{ev.id}",
        "action_source": "system_generated",
        "user_data": user_data,
        "custom_data": custom,
    }


def pendentes(db: Session, modo: str, jeep: bool | None = None,
              agora: datetime | None = None) -> list[tuple[Lead, LeadEvento]]:
    """`modo` é a chave gravada (ex.: "ligado" ou "ligado:jeep"); `jeep` filtra as marcas
    (None = todas)."""
    agora = agora or datetime.utcnow()
    ja_ok = {i for (i,) in db.query(ConversaoMetaEnvio.lead_evento_id)
             .filter(ConversaoMetaEnvio.modo == modo, ConversaoMetaEnvio.ok.is_(True))}
    nome_marca = {b.id: b.nome for b in db.query(Brand)}
    q = (db.query(Lead, LeadEvento).join(LeadEvento, LeadEvento.lead_id == Lead.id)
         .filter(Lead.meta_lead_id.isnot(None), LeadEvento.etapa.in_(list(NOME_DO_EVENTO)),
                 LeadEvento.ocorrido_em >= agora - LIMITE_IDADE, LeadEvento.ocorrido_em <= agora)
         .order_by(LeadEvento.ocorrido_em))
    return [(l, e) for l, e in q
            if e.id not in ja_ok and (l.meta_lead_id or "").isdigit()
            and (jeep is None or _eh_jeep(nome_marca.get(l.brand_id)) == jeep)]


def _postar(eventos: list[dict], modo: str, dataset: str, token: str) -> tuple[bool, str]:
    corpo = {"data": json.dumps(eventos), "access_token": token}
    if modo == "teste":
        corpo["test_event_code"] = META_CAPI_TEST_CODE
    r = requests.post(f"https://graph.facebook.com/{META_API_VERSION}/{dataset}/events", data=corpo, timeout=60)
    try:
        j = r.json()
    except ValueError:
        return False, f"HTTP {r.status_code}"
    if "error" in j:
        e = j["error"]
        return False, (e.get("error_user_msg") or e.get("message") or str(e))[:500]
    return True, f"recebidos {j.get('events_received')}"


def _enviar_destino(db: Session, modo: str, dest: dict, limite: int | None) -> dict:
    chave = modo if not dest["chave"] else f"{modo}:{dest['chave']}"
    fila = pendentes(db, chave, jeep=dest["jeep"])
    if limite:
        fila = fila[:limite]
    resumo = {"enviados": 0, "falhas": 0, "erro": None, "porEvento": {}}
    for i in range(0, len(fila), LOTE):
        parte = fila[i:i + LOTE]
        ok, msg = _postar([montar_evento(l, e) for l, e in parte], modo, dest["dataset"], dest["token"])
        agora = datetime.utcnow()
        for l, e in parte:
            linha = (db.query(ConversaoMetaEnvio)
                     .filter(ConversaoMetaEnvio.lead_evento_id == e.id, ConversaoMetaEnvio.modo == chave).first())
            if not linha:
                linha = ConversaoMetaEnvio(lead_evento_id=e.id, modo=chave, evento=NOME_DO_EVENTO[e.etapa])
                db.add(linha)
            linha.ok, linha.erro, linha.enviado_em = ok, None if ok else msg, agora
            if ok:
                resumo["porEvento"][linha.evento] = resumo["porEvento"].get(linha.evento, 0) + 1
        db.commit()
        if ok:
            resumo["enviados"] += len(parte)
        else:
            resumo["falhas"] += len(parte)
            resumo["erro"] = msg
            break  # erro de lote costuma ser de configuração: não insiste na rodada
    return resumo


def enviar(db: Session, modo: str | None = None, limite: int | None = None) -> dict:
    """Manda o que falta, pra cada destino. Devolve um resumo; erro num destino não para o outro."""
    modo = modo or META_CAPI_MODO
    if modo not in ("teste", "ligado"):
        return {"modo": modo, "enviados": 0}
    if modo == "teste" and not META_CAPI_TEST_CODE:
        return {"modo": modo, "erro": "modo teste sem META_CAPI_TEST_CODE"}
    resumo = {"modo": modo, "enviados": 0, "falhas": 0, "erro": None, "porDestino": {}}
    for dest in destinos():
        if not dest["token"] or not dest["dataset"]:
            continue
        nome = dest["chave"] or "principal"
        try:
            r = _enviar_destino(db, modo, dest, limite)
        except Exception as exc:  # rede, banco: registra e segue pro próximo destino
            db.rollback()
            r = {"enviados": 0, "falhas": 0, "erro": str(exc)[:300], "porEvento": {}}
        resumo["porDestino"][nome] = r
        resumo["enviados"] += r["enviados"]
        resumo["falhas"] += r["falhas"]
        if r["erro"]:
            resumo["erro"] = f"{nome}: {r['erro']}"
    return resumo
