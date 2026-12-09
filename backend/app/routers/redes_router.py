"""Aba Redes Sociais: desempenho do Instagram como campanha (ver app.redes_desempenho).

Mesma regra do Funil de Leads: leads da bio que chegaram no período, com simulação e test drive
deles; a venda conta no dia em que fechou, mesmo de lead de outro mês (Felipe, 09/12/2026). Quem não tem acesso ao
funil (ver_funil) vê só investimento, visitas e seguidores.
"""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import allowed_brand_ids, get_current_user
from app.database import get_db
from app.models import (AdDailyMetric, AnuncioMeta, Brand, ConjuntoMeta, InstagramAccount, InstagramInsightDiario,
                        InstagramStatsCache, Lead, LeadEvento, User)
from app.redes_desempenho import eh_visita_perfil
from app.routers.funil_leads_router import _FUSO_CONTAS, _utc_do_dia_local, vendas_de_outra_safra

router = APIRouter(prefix="/api", tags=["redes"])

ETAPAS_FUNIL = ("simulacao", "test_drive", "venda")
MAX_DIAS = 400


def _dia_local(dt) -> date:
    return (dt + _FUSO_CONTAS.utcoffset(None)).date()


def _vazio() -> dict:
    return {"investimento": 0.0, "visitas": 0, "leads": 0, "simulacao": 0, "test_drive": 0, "venda": 0,
            "valorVendas": 0.0, "novos": 0, "perdas": 0}


@router.get("/redes-sociais/desempenho")
def get_desempenho(inicio: date, fim: date, marca: str | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if fim < inicio:
        raise HTTPException(status_code=400, detail="Data final antes da inicial.")
    if (fim - inicio).days > MAX_DIAS:
        raise HTTPException(status_code=400, detail="Período grande demais (máximo de 400 dias).")
    ver_funil = user.role == "admin" or bool(user.ver_funil)
    permitidas = allowed_brand_ids(user, db)
    marcas = [b for b in db.query(Brand).order_by(Brand.nome).all() if permitidas is None or b.id in permitidas]
    todas_marcas = [b.nome for b in marcas]
    if marca and marca != "todas":
        marcas = [b for b in marcas if b.nome == marca]
    ids_marca = {b.id for b in marcas}
    nome_marca = {b.id: b.nome for b in marcas}

    dias = [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]
    por_dia = {d: _vazio() for d in dias}
    por_marca = {b.id: _vazio() for b in marcas}

    # Investimento: gasto dos anúncios cujos conjuntos são de "Visitas ao perfil".
    visita = {c.adset_id for c in db.query(ConjuntoMeta).all() if eh_visita_perfil(c)}
    ads_visita = {a for (a, s) in db.query(AnuncioMeta.ad_id, AnuncioMeta.adset_id) if s in visita}
    if ads_visita and ids_marca:
        q = db.query(AdDailyMetric).filter(AdDailyMetric.data >= inicio, AdDailyMetric.data <= fim,
                                           AdDailyMetric.brand_id.in_(ids_marca))
        for m in q:
            if m.ad_id in ads_visita and m.gasto:
                por_dia[m.data]["investimento"] += m.gasto
                por_marca[m.brand_id]["investimento"] += m.gasto

    # Leads da bio do Instagram (Letalk) e as etapas deles.
    if ver_funil and ids_marca:
        de, ate = _utc_do_dia_local(inicio), _utc_do_dia_local(fim + timedelta(days=1))
        leads = db.query(Lead).filter(Lead.canal == "bio_instagram", Lead.brand_id.in_(ids_marca),
                                      Lead.criado_em >= de, Lead.criado_em < ate).all()
        ev: dict[int, dict[str, LeadEvento]] = {l.id: {} for l in leads}
        ids = list(ev)
        for i in range(0, len(ids), 500):
            for e in db.query(LeadEvento).filter(LeadEvento.lead_id.in_(ids[i:i + 500]),
                                                 LeadEvento.etapa.in_(ETAPAS_FUNIL)):
                ev[e.lead_id][e.etapa] = e
        for l in leads:
            d = _dia_local(l.criado_em)
            for alvo in (por_dia.get(d), por_marca[l.brand_id]):
                if alvo is None:
                    continue
                alvo["leads"] += 1
                for etapa in ("simulacao", "test_drive"):
                    if etapa in ev[l.id]:
                        alvo[etapa] += 1
        # Venda: no dia em que fechou, se fechou no período — do lead da safra ou de outro mês.
        vendas = [(l, ev[l.id]["venda"]) for l in leads if "venda" in ev[l.id]]
        vendas += vendas_de_outra_safra(db, list(ids_marca), de, ate, set(ev), "bio_instagram")
        for l, v in vendas:
            if not de <= v.ocorrido_em < ate:
                continue
            for alvo in (por_dia.get(_dia_local(v.ocorrido_em)), por_marca[l.brand_id]):
                if alvo is None:
                    continue
                alvo["venda"] += 1
                alvo["valorVendas"] += v.valor or 0.0

    # Seguidores e visitas: por conta do Instagram (duas marcas podem dividir a mesma conta,
    # então o total soma cada conta uma vez só).
    contas = {b.instagram_account_id for b in marcas if b.instagram_account_id}
    marcas_da_conta = defaultdict(list)
    for b in marcas:
        if b.instagram_account_id:
            marcas_da_conta[b.instagram_account_id].append(b.id)
    atual = {s.instagram_account_id: s.seguidores_atual or 0
             for s in db.query(InstagramStatsCache).filter(InstagramStatsCache.instagram_account_id.in_(contas or [-1]))}
    liquido_depois = defaultdict(int)  # por conta: líquido dos dias depois do fim do período
    coleta_desde = None
    for g in db.query(InstagramInsightDiario).filter(InstagramInsightDiario.instagram_account_id.in_(contas or [-1])):
        coleta_desde = g.data if coleta_desde is None or g.data < coleta_desde else coleta_desde
        if g.data > fim:
            liquido_depois[g.instagram_account_id] += (g.novos or 0) - (g.perdas or 0)
            continue
        if g.data < inicio:
            continue
        alvo = por_dia[g.data]
        alvo["novos"] += g.novos or 0
        alvo["perdas"] += g.perdas or 0
        alvo["visitas"] += g.visitas_perfil or 0
        for bid in marcas_da_conta[g.instagram_account_id][:1]:  # conta dividida: fica na 1ª marca
            por_marca[bid]["novos"] += g.novos or 0
            por_marca[bid]["perdas"] += g.perdas or 0
            por_marca[bid]["visitas"] += g.visitas_perfil or 0

    # Seguidores totais por dia: do total de hoje, voltando dia a dia pelo saldo de cada dia.
    total_fim = sum(atual.get(c, 0) - liquido_depois[c] for c in contas)
    seguidores = {}
    corrente = total_fim
    for d in reversed(dias):
        seguidores[d] = corrente
        corrente -= por_dia[d]["novos"] - por_dia[d]["perdas"]

    def fechar(v: dict) -> dict:
        v["investimento"] = round(v["investimento"], 2)
        v["valorVendas"] = round(v["valorVendas"], 2)
        v["liquidos"] = v["novos"] - v["perdas"]
        if not ver_funil:
            for k in ("leads", "simulacao", "test_drive", "venda", "valorVendas"):
                v[k] = None
        return v

    # Marca que "fica" com a conta do Instagram (a 1ª, quando duas dividem a mesma conta).
    primeira_da_conta = {ids[0]: conta for conta, ids in marcas_da_conta.items()}

    total = _vazio()
    for v in por_marca.values():
        for k in total:
            total[k] += v[k]

    return {
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "verFunil": ver_funil,
        "marcas": todas_marcas,
        "coletaDesde": coleta_desde.isoformat() if coleta_desde else None,
        "seguidoresTotal": total_fim,
        "total": fechar(total),
        "dias": [{"data": d.isoformat(), "seguidores": seguidores[d], **fechar(por_dia[d])} for d in dias],
        "porMarca": [{"marca": nome_marca[bid], "temInstagram": bid in primeira_da_conta,
                      "seguidoresTotal": (atual.get(primeira_da_conta[bid], 0) - liquido_depois[primeira_da_conta[bid]])
                      if bid in primeira_da_conta else None,
                      **fechar(v)} for bid, v in por_marca.items()],
    }
