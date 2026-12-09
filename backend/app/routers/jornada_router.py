"""Aba "Jornada do Cliente": quanto tempo os leads levam em cada passagem do funil, quanto custa
cada etapa, e os "gaps" — clientes que ficaram pelo caminho por um problema que dá pra agir.

Mesma safra do Funil de Leads: entram os leads que chegaram no período, e cada etapa conta
quando aconteceu (mesmo depois do período). Tempos em dias corridos.

Quem atendeu: vem do atendimento da conversa na Letalk (`attendance.userName`), lido na rodada
da Letalk e guardado em Lead.letalk_atendente. O `account_manager_user_id` do contato vem vazio.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import allowed_brand_ids, get_current_user
from app.database import get_db
from app.models import AdDailyMetric, AnuncioMeta, Brand, Lead, LeadEvento, User
from app.letalk_links import CANAIS
from app.routers.funil_leads_router import (CANAIS_COM_GASTO, ETAPAS, _validar_canal, canais_do_periodo, FOLLOWIZE_LEAD_URL, VINCULO_TEXTO, _iso, _local,
                                            _utc_do_dia_local, fonte_do_lead, vendas_de_outra_safra)

router = APIRouter(prefix="/api", tags=["jornada"])

# Prazos combinados (dias corridos desde a etapa anterior) para virar gap.
DIAS_SEM_CONTATO = 3
DIAS_SIMULACAO_SEM_TD = 7
DIAS_TD_SEM_VENDA = 15

PASSAGENS = [  # (id, rótulo, etapa de origem, etapa de destino)
    ("lead_simulacao", "Lead → Simulação", "lead", "simulacao"),
    ("lead_test_drive", "Lead → Test drive", "lead", "test_drive"),
    ("simulacao_test_drive", "Simulação → Test drive", "simulacao", "test_drive"),
    ("test_drive_venda", "Test drive → Venda", "test_drive", "venda"),
    ("lead_venda", "Lead → Venda (ciclo total)", "lead", "venda"),
]

GAPS = {
    "sem_contato": ("alta", "Sem conversa na Letalk",
                    f"Lead com mais de {DIAS_SEM_CONTATO} dias que não aparece na Letalk: o telefone não tem conversa, "
                    "ou seja, ninguém falou com ele pelo WhatsApp da loja (ou falou por outro número)."),
    "telefone_invalido": ("alta", "Telefone faltando ou incompleto",
                          "Sem telefone ou com número curto demais (sem o 9 do celular). O vendedor pode não conseguir "
                          "chamar e a Letalk não acha a conversa."),
    "simulacao_sem_td": ("media", "Simulação sem test drive",
                         f"Fez simulação há mais de {DIAS_SIMULACAO_SEM_TD} dias e ainda não agendou test drive nem comprou."),
    "td_sem_venda": ("media", "Test drive sem venda",
                     f"Fez test drive há mais de {DIAS_TD_SEM_VENDA} dias e não tem venda registrada."),
    "venda_sem_tag": ("baixa", "Venda fora da Letalk",
                      "Venda que só aparece no relatório do Followize — a conversa na Letalk não recebeu a tag VENDA."),
    "venda_sem_valor": ("baixa", "Venda sem valor", "Venda registrada sem o valor do carro."),
    "duplicado": ("baixa", "Lead repetido",
                  "O mesmo telefone entrou mais de uma vez na mesma marca no período — infla a contagem de leads."),
    "data_fora_ordem": ("baixa", "Etapa antes da entrada",
                        "A etiqueta da etapa é anterior à entrada do lead: provavelmente a conversa já existia antes "
                        "(cliente antigo) e a etapa é de outra negociação."),
}


def _pode(user: User):
    if user.role != "admin" and not user.ver_funil:
        raise HTTPException(status_code=403, detail="Sem permissão para ver a jornada dos clientes.")


def _dias(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 86400


def _resumo_lead(l: Lead, ev: dict, marcas: dict, agora: datetime) -> dict:
    alcancadas = [e for e in ETAPAS if e in ev or e == "lead"]
    ultima = alcancadas[-1]
    desde = ev[ultima].ocorrido_em if ultima in ev else l.criado_em
    return {
        "id": l.id, "nome": l.nome, "telefone": l.telefone, "marca": marcas.get(l.brand_id, "Sem marca"),
        "entrouEm": _iso(l.criado_em), "etapaMaisAlta": ultima, "diasNaEtapa": round(max(0, _dias(desde, agora)), 1),
        "plataforma": fonte_do_lead(l), "anuncio": l.nome_anuncio or l.letalk_link_titulo,
        "atendente": l.letalk_atendente, "canal": CANAIS.get(l.canal or "formulario"),
    }


@router.get("/jornada")
def get_jornada(inicio: date, fim: date, canal: str | None = None,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _pode(user)
    filtro_canal = _validar_canal(canal)
    if fim < inicio:
        raise HTTPException(status_code=400, detail="Data final antes da inicial.")
    permitidas = allowed_brand_ids(user, db)
    marcas = {b.id: b.nome for b in db.query(Brand).all() if permitidas is None or b.id in permitidas}
    de, ate = _utc_do_dia_local(inicio), _utc_do_dia_local(fim + timedelta(days=1))
    q = db.query(Lead).filter(Lead.criado_em >= de, Lead.criado_em < ate)
    if permitidas is not None:
        q = q.filter(Lead.brand_id.in_(permitidas or [-1]))
    leads = [l for l in q.all() if not filtro_canal or (l.canal or "formulario") == filtro_canal]
    eventos: dict[int, dict[str, LeadEvento]] = {l.id: {} for l in leads}
    ids = list(eventos)
    for i in range(0, len(ids), 500):
        for e in db.query(LeadEvento).filter(LeadEvento.lead_id.in_(ids[i:i + 500])):
            eventos[e.lead_id][e.etapa] = e

    # Gasto do período por marca (Meta), pra custo por etapa
    gasto = defaultdict(float)
    mq = db.query(AdDailyMetric).filter(AdDailyMetric.data >= inicio, AdDailyMetric.data <= fim)
    if permitidas is not None:
        mq = mq.filter(AdDailyMetric.brand_id.in_(permitidas or [-1]))
    for m in (mq.all() if filtro_canal in CANAIS_COM_GASTO else []):  # bio e outros não têm verba
        if m.gasto and m.brand_id in marcas:
            gasto[marcas[m.brand_id]] += m.gasto

    agora = datetime.utcnow()
    por_marca: dict[str, dict] = {}
    tempos = defaultdict(lambda: defaultdict(list))  # marca -> passagem -> [dias]
    gaps = {g: [] for g in GAPS}
    telefones = defaultdict(list)

    for l in leads:
        marca = marcas.get(l.brand_id, "Sem marca")
        ev = eventos[l.id]
        pm = por_marca.setdefault(marca, {"marca": marca, "valorVendas": 0.0, **{e: 0 for e in ETAPAS}})
        quando = {"lead": l.criado_em, **{e: ev[e].ocorrido_em for e in ev}}
        venda_aqui = "venda" in ev and de <= ev["venda"].ocorrido_em < ate  # venda conta no mês em que fechou
        for e in ETAPAS:
            if e in quando and (e != "venda" or venda_aqui):
                pm[e] += 1
        if venda_aqui and ev["venda"].valor:
            pm["valorVendas"] += ev["venda"].valor
        fora_ordem = any(quando[e] < l.criado_em for e in quando if e != "lead")
        if fora_ordem:
            gaps["data_fora_ordem"].append(l)
        else:
            for pid, _, a, b in PASSAGENS:
                if a in quando and b in quando and quando[b] >= quando[a]:
                    d = _dias(quando[a], quando[b])
                    tempos[marca][pid].append(d)
                    tempos["__todas__"][pid].append(d)

        # Gaps
        idade = _dias(l.criado_em, agora)
        avancou = any(e in ev for e in ("simulacao", "test_drive", "venda"))
        if l.letalk_conferido_em and not l.letalk_client_ids and not avancou and idade >= DIAS_SEM_CONTATO:
            gaps["sem_contato"].append(l)
        if not l.telefone or len(l.telefone) < 13:
            gaps["telefone_invalido"].append(l)
        if "simulacao" in ev and "test_drive" not in ev and "venda" not in ev \
                and _dias(ev["simulacao"].ocorrido_em, agora) >= DIAS_SIMULACAO_SEM_TD:
            gaps["simulacao_sem_td"].append(l)
        if "test_drive" in ev and "venda" not in ev and _dias(ev["test_drive"].ocorrido_em, agora) >= DIAS_TD_SEM_VENDA:
            gaps["td_sem_venda"].append(l)
        if "venda" in ev:
            if ev["venda"].fonte != "letalk":
                gaps["venda_sem_tag"].append(l)
            if not ev["venda"].valor:
                gaps["venda_sem_valor"].append(l)
        if l.telefone:
            telefones[(l.brand_id, l.telefone)].append(l)

    # Quem atendeu: uma linha por atendente e marca (a tela filtra pela marca)
    atend: dict[tuple, dict] = {}
    for l in leads:
        if not l.letalk_atendente:
            continue
        ev = eventos[l.id]
        marca = marcas.get(l.brand_id, "Sem marca")
        a = atend.setdefault((l.letalk_atendente, marca), {"atendente": l.letalk_atendente, "marca": marca,
                                                           "valorVendas": 0.0, **{e: 0 for e in ETAPAS}})
        venda_aqui = "venda" in ev and de <= ev["venda"].ocorrido_em < ate
        for e in ETAPAS:
            if (e in ev or e == "lead") and (e != "venda" or venda_aqui):
                a[e] += 1
        if venda_aqui and ev["venda"].valor:
            a["valorVendas"] += ev["venda"].valor
    # Vendas fechadas no período de leads que entraram em outro mês: só a venda conta aqui
    for l, v in vendas_de_outra_safra(db, permitidas, de, ate, set(eventos), filtro_canal):
        marca = marcas.get(l.brand_id, "Sem marca")
        destinos = [por_marca.setdefault(marca, {"marca": marca, "valorVendas": 0.0, **{e: 0 for e in ETAPAS}})]
        if l.letalk_atendente:
            destinos.append(atend.setdefault((l.letalk_atendente, marca), {
                "atendente": l.letalk_atendente, "marca": marca, "valorVendas": 0.0, **{e: 0 for e in ETAPAS}}))
        for d in destinos:
            d["venda"] += 1
            d["valorVendas"] += v.valor or 0.0
    com_contato = [l for l in leads if l.letalk_client_ids]

    for grupo in telefones.values():
        if len(grupo) > 1:
            gaps["duplicado"].extend(sorted(grupo, key=lambda x: x.criado_em)[1:])

    def mediana(lista):
        return round(median(lista), 3) if lista else None

    def bloco_tempos(chave):
        return {pid: {"mediana": mediana(tempos[chave][pid]), "n": len(tempos[chave][pid])} for pid, *_ in PASSAGENS}

    linhas = []
    for marca, pm in sorted(por_marca.items(), key=lambda kv: -kv[1]["lead"]):
        g = gasto.get(marca, 0.0)
        linhas.append({**pm, "gasto": g, "tempos": bloco_tempos(marca)})
    total = {"marca": "Todas", "gasto": sum(gasto.get(m, 0.0) for m in por_marca),
             "valorVendas": sum(p["valorVendas"] for p in por_marca.values()),
             **{e: sum(p[e] for p in por_marca.values()) for e in ETAPAS}, "tempos": bloco_tempos("__todas__")}

    saida_gaps = []
    for gid, (grav, titulo, desc) in GAPS.items():
        lista = sorted(gaps[gid], key=lambda x: x.criado_em, reverse=True)
        saida_gaps.append({
            "id": gid, "gravidade": grav, "titulo": titulo, "descricao": desc, "total": len(lista),
            "leads": [_resumo_lead(l, eventos[l.id], marcas, agora) for l in lista[:3000]],
            "cortado": len(lista) > 3000,
        })
    contagem = canais_do_periodo(db, user, inicio, fim)
    return {
        "passagens": [{"id": p, "rotulo": r} for p, r, *_ in PASSAGENS],
        "linhas": linhas, "total": total, "gaps": saida_gaps,
        "prazos": {"semContato": DIAS_SEM_CONTATO, "simulacaoSemTd": DIAS_SIMULACAO_SEM_TD, "tdSemVenda": DIAS_TD_SEM_VENDA},
        "naoConferidosLetalk": sum(1 for l in leads if not l.letalk_conferido_em),
        "atendentes": sorted(atend.values(), key=lambda a: -a["lead"]),
        "atendimento": {"comContato": len(com_contato), "comAtendente": sum(1 for l in com_contato if l.letalk_atendente)},
        "totalLeads": len(leads),
        "canais": [{"id": c, "nome": n, "leads": contagem.get(c, 0)} for c, n in CANAIS.items()],
        "comGasto": filtro_canal in CANAIS_COM_GASTO,
    }


@router.get("/jornada/buscar")
def buscar(q: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Busca de cliente por nome ou telefone (qualquer data), só nas marcas que a pessoa vê."""
    _pode(user)
    texto = q.strip()
    if len(texto) < 3:
        return {"leads": []}
    permitidas = allowed_brand_ids(user, db)
    marcas = {b.id: b.nome for b in db.query(Brand).all() if permitidas is None or b.id in permitidas}
    digitos = "".join(ch for ch in texto if ch.isdigit())
    filtros = [Lead.nome.ilike(f"%{texto}%")]
    if len(digitos) >= 4:
        filtros.append(Lead.telefone.like(f"%{digitos}%"))
    consulta = db.query(Lead).filter(or_(*filtros))
    if permitidas is not None:
        consulta = consulta.filter(Lead.brand_id.in_(permitidas or [-1]))
    achados = consulta.order_by(Lead.criado_em.desc()).limit(30).all()
    ev = defaultdict(dict)
    if achados:
        for e in db.query(LeadEvento).filter(LeadEvento.lead_id.in_([l.id for l in achados])):
            ev[e.lead_id][e.etapa] = e
    agora = datetime.utcnow()
    return {"leads": [_resumo_lead(l, ev[l.id], marcas, agora) for l in achados]}


@router.get("/jornada/lead/{lead_id}")
def ficha(lead_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Linha do tempo de um cliente: etapas com data e dias entre elas, custo do lead (CPL do
    anúncio que o trouxe, no mês em que entrou), valor da venda e outros contatos do mesmo telefone."""
    _pode(user)
    l = db.get(Lead, lead_id)
    permitidas = allowed_brand_ids(user, db)
    if not l or (permitidas is not None and l.brand_id not in permitidas):
        raise HTTPException(status_code=404, detail="Cliente não encontrado.")
    marca = db.get(Brand, l.brand_id).nome if l.brand_id else "Sem marca"
    ev = {e.etapa: e for e in db.query(LeadEvento).filter(LeadEvento.lead_id == l.id)}

    etapas = [{"etapa": "lead", "em": _iso(l.criado_em), "fonte": "meta" if l.meta_lead_id else "followize", "valor": None}]
    for e in ("simulacao", "test_drive", "proposta", "venda", "perdido"):
        if e in ev:
            etapas.append({"etapa": e, "em": _iso(ev[e].ocorrido_em), "fonte": ev[e].fonte, "valor": ev[e].valor})
    etapas.sort(key=lambda x: x["em"])
    for i, et in enumerate(etapas):
        et["diasDesdeAnterior"] = round(_dias(datetime.fromisoformat(etapas[i - 1]["em"][:-1]),
                                              datetime.fromisoformat(et["em"][:-1])), 3) if i else None
    ultima = etapas[-1]
    parado = round(_dias(datetime.fromisoformat(ultima["em"][:-1]), datetime.utcnow()), 1) if ultima["etapa"] not in ("venda", "perdido") else None

    # Custo: gasto do anúncio no mês de entrada ÷ leads do mesmo anúncio no mesmo mês
    custo = None
    if l.ad_id:
        local = _local(l.criado_em)
        ini_mes = date(local.year, local.month, 1)
        fim_mes = (date(local.year + local.month // 12, local.month % 12 + 1, 1) - timedelta(days=1))
        g = sum(m.gasto or 0 for m in db.query(AdDailyMetric).filter(
            AdDailyMetric.ad_id == l.ad_id, AdDailyMetric.data >= ini_mes, AdDailyMetric.data <= fim_mes))
        n = db.query(Lead).filter(Lead.ad_id == l.ad_id, Lead.criado_em >= _utc_do_dia_local(ini_mes),
                                  Lead.criado_em < _utc_do_dia_local(fim_mes + timedelta(days=1))).count()
        if g and n:
            custo = {"cplAnuncio": g / n, "gastoAnuncioMes": g, "leadsAnuncioMes": n, "mes": ini_mes.isoformat()}

    a = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == l.ad_id).first() if l.ad_id else None
    outros = []
    if l.telefone:
        for o in db.query(Lead).filter(Lead.telefone == l.telefone, Lead.id != l.id).order_by(Lead.criado_em.desc()).limit(10):
            if permitidas is None or o.brand_id in permitidas:
                outros.append({"id": o.id, "marca": (o.brand.nome if o.brand else "Sem marca"), "entrouEm": _iso(o.criado_em)})
    return {
        "id": l.id, "nome": l.nome, "telefone": l.telefone, "email": l.email, "marca": marca, "unidade": l.unidade,
        "atendente": l.letalk_atendente, "atendimentoEm": _iso(l.letalk_atendimento_em),
        "plataforma": fonte_do_lead(l), "origem": l.origem,
        "canal": CANAIS.get(l.canal or "formulario"), "link": l.letalk_link_titulo,
        "campanha": (a.nome_campanha if a else None) or l.nome_campanha, "conjunto": (a.nome_conjunto if a else None) or l.nome_conjunto,
        "anuncio": (a.nome_anuncio if a else None) or l.nome_anuncio, "vinculo": VINCULO_TEXTO.get(l.vinculo, l.vinculo),
        "etapas": etapas, "diasParado": parado, "custo": custo,
        "valorVenda": ev["venda"].valor if "venda" in ev else None,
        "letalk": {"encontrado": bool(l.letalk_client_ids), "conferidoEm": _iso(l.letalk_conferido_em)},
        "followizeUrl": FOLLOWIZE_LEAD_URL.format(l.followize_lead_id) if l.followize_lead_id else None,
        "outrasEntradas": outros,
    }
