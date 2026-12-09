"""Aba "Árvore de Leads": os leads do período abertos em níveis —
Leads → Marca → Origem → Por onde entrou → Atendente — com quantos chegaram em cada etapa.

Mesma regra do Funil de Leads e da Jornada: lead, simulação e test drive pela safra (leads que
chegaram no período); a venda conta no mês em que fechou, mesmo de lead de outro mês.

Verba: o Meta só separa o gasto por marca (AdDailyMetric não diz se o anúncio rodou no Instagram
ou no Facebook), então o custo por lead só existe no total e em cada marca, e só conta os leads
dos canais que têm verba (Formulário e WhatsApp de anúncio).
"""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import allowed_brand_ids, get_current_user
from app.database import get_db
from app.letalk_links import CANAIS
from app.models import AdDailyMetric, Brand, Lead, LeadEvento, User
from app.routers.funil_leads_router import (CANAIS_COM_GASTO, ETAPAS, _utc_do_dia_local, _validar_canal,
                                            canais_do_periodo, fonte_do_lead, vendas_de_outra_safra)

router = APIRouter(prefix="/api", tags=["arvore"])

NIVEIS = [
    ("marca", "Marca"),
    ("origem", "Origem"),
    ("canal", "Por onde entrou"),
    ("atendente", "Atendente"),
]
SEM_ATENDENTE = "Sem atendente identificado"


def _novo_no(chave: str, nome: str, nivel: str) -> dict:
    return {"id": chave, "nome": nome, "nivel": nivel, "valorVendas": 0.0, **{e: 0 for e in ETAPAS},
            "filhos": {}}


@router.get("/arvore-leads")
def get_arvore(inicio: date, fim: date, canal: str | None = None,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin" and not user.ver_funil:
        raise HTTPException(status_code=403, detail="Sem permissão para ver a árvore de leads.")
    if fim < inicio:
        raise HTTPException(status_code=400, detail="Data final antes da inicial.")
    filtro_canal = _validar_canal(canal)
    permitidas = allowed_brand_ids(user, db)
    marcas = {b.id: b.nome for b in db.query(Brand).all() if permitidas is None or b.id in permitidas}

    de, ate = _utc_do_dia_local(inicio), _utc_do_dia_local(fim + timedelta(days=1))
    q = db.query(Lead).filter(Lead.criado_em >= de, Lead.criado_em < ate)
    if permitidas is not None:
        q = q.filter(Lead.brand_id.in_(permitidas or [-1]))
    leads = [l for l in q.all() if not filtro_canal or (l.canal or "formulario") == filtro_canal]

    eventos: dict[int, dict[str, LeadEvento]] = {l.id: {} for l in leads}
    ids = list(eventos)
    for i in range(0, len(ids), 500):  # SQLite tem limite de parâmetros num IN
        for e in db.query(LeadEvento).filter(LeadEvento.lead_id.in_(ids[i:i + 500])):
            eventos[e.lead_id][e.etapa] = e

    gasto = defaultdict(float)  # por nome de marca
    if filtro_canal in CANAIS_COM_GASTO:
        mq = db.query(AdDailyMetric).filter(AdDailyMetric.data >= inicio, AdDailyMetric.data <= fim)
        if permitidas is not None:
            mq = mq.filter(AdDailyMetric.brand_id.in_(permitidas or [-1]))
        for m in mq.all():
            if m.gasto and m.brand_id in marcas:
                gasto[marcas[m.brand_id]] += m.gasto

    raiz = _novo_no("raiz", "Leads", "raiz")
    com_verba = defaultdict(int)  # leads de canal com verba, por marca (pro custo por lead)
    extras = vendas_de_outra_safra(db, permitidas, de, ate, set(eventos), filtro_canal)
    for l, v in extras:
        eventos[l.id] = {"venda": v}
    for l in leads + [l for l, _ in extras]:
        ev = eventos[l.id]
        da_safra = not any(l.id == x.id for x, _ in extras)
        venda_aqui = "venda" in ev and de <= ev["venda"].ocorrido_em < ate
        canal_l = l.canal or "formulario"
        valores = {
            "marca": marcas.get(l.brand_id, "Sem marca"),
            "origem": fonte_do_lead(l),
            "canal": CANAIS.get(canal_l, "Outros"),
            "atendente": l.letalk_atendente or SEM_ATENDENTE,
        }
        if da_safra and canal_l in CANAIS_COM_GASTO:
            com_verba[valores["marca"]] += 1
        no, caminho = raiz, []
        for nivel in [None] + [n for n, _ in NIVEIS]:
            if nivel:
                caminho.append(valores[nivel])
                no = no["filhos"].setdefault(valores[nivel], _novo_no("/".join(caminho), valores[nivel], nivel))
            if da_safra:
                no["lead"] += 1
                for e in ("simulacao", "test_drive"):
                    if e in ev:
                        no[e] += 1
            if venda_aqui:
                no["venda"] += 1
                no["valorVendas"] += ev["venda"].valor or 0.0

    def fechar(no: dict) -> dict:
        filhos = sorted(no.pop("filhos").values(), key=lambda f: (f["nome"] == SEM_ATENDENTE, -f["lead"], f["nome"]))
        no["filhos"] = [fechar(f) for f in filhos]
        return no

    fechar(raiz)
    for m in raiz["filhos"]:
        m["gasto"] = round(gasto.get(m["nome"], 0.0), 2)
        m["leadsComVerba"] = com_verba.get(m["nome"], 0)
    raiz["gasto"] = round(sum(m["gasto"] for m in raiz["filhos"]), 2)
    raiz["leadsComVerba"] = sum(com_verba.values())

    contagem = canais_do_periodo(db, user, inicio, fim)
    return {
        "arvore": raiz,
        "niveis": [{"id": n, "nome": r} for n, r in NIVEIS],
        "semAtendente": SEM_ATENDENTE,
        "comGasto": filtro_canal in CANAIS_COM_GASTO,
        "naoConferidosLetalk": sum(1 for l in leads if not l.letalk_conferido_em),
        "canais": [{"id": c, "nome": n, "leads": contagem.get(c, 0)} for c, n in CANAIS.items()],
    }
