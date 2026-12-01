"""Aba "Funil de Leads": leads que entraram no período (pelo Followize), quantos chegaram em cada
etapa e quanto custou cada etapa, por marca / campanha / conjunto / anúncio.

A conta é por SAFRA: um lead que entrou em novembro e comprou em dezembro conta como venda de
novembro — é o que diz se o dinheiro gasto em novembro trouxe venda. O gasto vem do Meta
(AdDailyMetric, por anúncio e dia), o mesmo do resto do painel.

Devolve uma linha por anúncio (o menor nível); a tela agrupa em marca/campanha/conjunto. Lead
sem anúncio exato (vínculo por nome ambíguo, pendente, sem anúncio) entra numa linha própria
com os nomes que vieram do Followize, sem gasto — pra não sumir do total nem inventar custo.

Cada linha tem uma `chave`; a janela de detalhe (clique numa barra ou célula) manda as chaves
do grupo clicado pra /funil-leads/leads e recebe exatamente os leads que formaram aquele número.
"""

import hashlib
import json
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import allowed_brand_ids, get_current_user
from app.database import get_db
from app.funil_leads import _FUSO_CONTAS, extrair_id_anuncio, normalizar_nome, normalizar_telefone
from app.letalk_client import disponivel as letalk_disponivel
from app.models import (AdAccount, AdDailyMetric, AnuncioMeta, Brand, FollowizeLeadEvent, Lead, LeadEvento,
                        LetalkLeadEvent, User)

router = APIRouter(prefix="/api", tags=["funil-leads"])

ETAPAS = ["lead", "nao_respondeu", "simulacao", "test_drive", "venda"]
NOMES_ETAPA = {"lead": "Entrou como lead", "nao_respondeu": "Não respondeu", "simulacao": "Simulação",
               "test_drive": "Test drive", "venda": "Venda", "proposta": "Proposta", "perdido": "Perdido"}
FOLLOWIZE_LEAD_URL = "https://app.followize.com.br/leads/{}"
META_AD_URL = "https://adsmanager.facebook.com/adsmanager/manage/ads?act={}&selected_ad_ids={}"


def _utc_do_dia_local(d: date) -> datetime:
    """Meia-noite no fuso das contas (Cuiabá) convertida pro UTC sem fuso que o banco guarda."""
    return datetime.combine(d, time.min) - _FUSO_CONTAS.utcoffset(None)


def _iso(dt: datetime | None) -> str | None:
    return (dt.isoformat() + "Z") if dt else None


def plataforma(*textos: str | None) -> str:
    """Rede de origem a partir do que o Followize informou (origem, tracking source/medium)."""
    alvo = normalizar_nome(" ".join(t for t in textos if t))
    for trecho, nome in (("instagram", "Instagram"), ("facebook", "Facebook"), ("messenger", "Facebook"),
                         ("google", "Google"), ("youtube", "Google"), ("whatsapp", "WhatsApp"), ("tiktok", "TikTok"),
                         ("site", "Site"), ("organico", "Orgânico"), ("indicacao", "Indicação")):
        if trecho in alvo:
            return nome
    return "Não informado"


def _montar(db: Session, user: User, inicio: date, fim: date):
    """Gasto por anúncio + leads do período agrupados nas mesmas linhas. Devolve (linhas por
    chave, leads, etapas de cada lead, chave da linha de cada lead, marcas visíveis)."""
    if fim < inicio:
        raise HTTPException(status_code=400, detail="Data final antes da inicial.")
    permitidas = allowed_brand_ids(user, db)  # None = vê tudo
    marcas = {b.id: b.nome for b in db.query(Brand).all() if permitidas is None or b.id in permitidas}
    linhas: dict[str, dict] = {}

    def linha(chave, **campos):
        if chave not in linhas:
            linhas[chave] = {"chave": chave, **campos, "gasto": 0.0, "valor_vendas": 0.0, **{e: 0 for e in ETAPAS}}
        return linhas[chave]

    cadastro = {a.ad_id: a for a in db.query(AnuncioMeta).all()}

    def dados_do_anuncio(ad_id, brand_id, nome_reserva=None):
        a = cadastro.get(ad_id)
        return dict(
            brand_id=brand_id, marca=marcas.get(brand_id, "Sem marca"), ad_id=ad_id,
            campanha=(a.nome_campanha if a else None) or "—", conjunto=(a.nome_conjunto if a else None) or "—",
            anuncio=(a.nome_anuncio if a else None) or nome_reserva or ad_id,
        )

    # 1) gasto por anúncio no período
    metricas = db.query(AdDailyMetric).filter(AdDailyMetric.data >= inicio, AdDailyMetric.data <= fim)
    if permitidas is not None:
        metricas = metricas.filter(AdDailyMetric.brand_id.in_(permitidas or [-1]))
    for m in metricas.all():
        if m.gasto:
            linha(f"ad:{m.ad_id}", **dados_do_anuncio(m.ad_id, m.brand_id, m.nome_anuncio))["gasto"] += m.gasto

    # 2) leads que entraram no período e as etapas deles
    de, ate = _utc_do_dia_local(inicio), _utc_do_dia_local(fim + timedelta(days=1))
    q = db.query(Lead).filter(Lead.criado_em >= de, Lead.criado_em < ate)
    if permitidas is not None:
        q = q.filter(Lead.brand_id.in_(permitidas or [-1]))
    leads = q.all()
    eventos: dict[int, dict[str, LeadEvento]] = {l.id: {} for l in leads}
    ids = list(eventos)
    for i in range(0, len(ids), 500):  # SQLite tem limite de parâmetros num IN
        for e in db.query(LeadEvento).filter(LeadEvento.lead_id.in_(ids[i:i + 500])):
            eventos[e.lead_id][e.etapa] = e

    chave_do_lead: dict[int, str] = {}
    origens: dict[tuple, dict] = {}
    for l in leads:
        if l.ad_id:
            chave = f"ad:{l.ad_id}"
            alvo = linha(chave, **dados_do_anuncio(l.ad_id, l.brand_id, l.nome_anuncio))
        else:
            rotulo = {"ambiguo": "Anúncio não identificado (nome repetido)", "pendente": "Anúncio não identificado",
                      "sem_anuncio": "Sem anúncio (WhatsApp, site...)"}.get(l.vinculo, "Anúncio não identificado")
            sem_anuncio = l.vinculo == "sem_anuncio"
            partes = (l.brand_id, l.vinculo, l.nome_campanha, l.nome_conjunto, l.nome_anuncio)
            chave = "sem:" + hashlib.md5(repr(partes).encode()).hexdigest()[:16]
            alvo = linha(
                chave, brand_id=l.brand_id, marca=marcas.get(l.brand_id, "Sem marca"), ad_id=None,
                campanha="—" if sem_anuncio else (l.nome_campanha or "—"),
                conjunto="—" if sem_anuncio else (l.nome_conjunto or "—"),
                anuncio=rotulo if sem_anuncio else f"{l.nome_anuncio or '—'} · {rotulo.lower()}",
            )
        chave_do_lead[l.id] = chave
        etapas_lead = eventos[l.id]
        for etapa in ETAPAS:
            if etapa in etapas_lead or etapa == "lead":
                alvo[etapa] += 1
        venda = etapas_lead.get("venda")
        if venda is not None and venda.valor:
            alvo["valor_vendas"] += venda.valor
        chave_origem = (alvo["marca"], plataforma(l.origem))
        o = origens.setdefault(chave_origem, {"marca": chave_origem[0], "plataforma": chave_origem[1], **{e: 0 for e in ETAPAS}})
        for etapa in ETAPAS:
            if etapa in etapas_lead or etapa == "lead":
                o[etapa] += 1
    return linhas, leads, eventos, chave_do_lead, marcas, list(origens.values())


@router.get("/funil-leads")
def get_funil_leads(inicio: date, fim: date, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    linhas, leads, _, _, _, origens = _montar(db, user, inicio, fim)
    vinculos: dict[str, int] = {}
    for l in leads:
        vinculos[l.vinculo] = vinculos.get(l.vinculo, 0) + 1
    ultima_leitura = db.query(Lead.letalk_conferido_em).filter(Lead.letalk_conferido_em.isnot(None)) \
        .order_by(Lead.letalk_conferido_em.desc()).first()
    return {
        "etapas": ETAPAS,
        "linhas": sorted(linhas.values(), key=lambda r: (-r["lead"], -r["gasto"])),
        "vinculos": vinculos,
        "origens": origens,
        "meta": {
            "totalLeads": len(leads),
            "letalkAtivo": letalk_disponivel(),
            "ultimaLeituraLetalk": _iso(ultima_leitura[0]) if ultima_leitura else None,
        },
    }


class FiltroLeads(BaseModel):
    inicio: date
    fim: date
    etapa: str = "lead"
    chaves: list[str] | None = None  # linhas do grupo clicado; None = tudo que a tela mostra
    marca: str | None = None
    plataforma: str | None = None  # "Instagram", "Facebook"... ou "Outros" (tudo fora da lista)


PLATAFORMAS_PRINCIPAIS = {"Instagram", "Facebook", "Google", "WhatsApp", "Site"}


@router.post("/funil-leads/leads")
def listar_leads(filtro: FiltroLeads, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Os leads por trás de um número do funil (uma barra ou uma célula da tabela)."""
    if filtro.etapa not in ETAPAS:
        raise HTTPException(status_code=400, detail="Etapa inválida.")
    linhas, leads, eventos, chave_do_lead, marcas, _ = _montar(db, user, filtro.inicio, filtro.fim)
    chaves = set(filtro.chaves) if filtro.chaves is not None else None
    saida = []
    for l in leads:
        linha = linhas[chave_do_lead[l.id]]
        if chaves is not None and chave_do_lead[l.id] not in chaves:
            continue
        if filtro.marca and linha["marca"] != filtro.marca:
            continue
        ev = eventos[l.id]
        if filtro.etapa != "lead" and filtro.etapa not in ev:
            continue
        if filtro.plataforma:
            p = plataforma(l.origem)
            if (p if p in PLATAFORMAS_PRINCIPAIS else "Outros") != filtro.plataforma:
                continue
        alcancadas = [e for e in ETAPAS if e in ev or e == "lead"]
        quando = ev[filtro.etapa].ocorrido_em if filtro.etapa in ev else l.criado_em
        saida.append({
            "id": l.id, "nome": l.nome, "telefone": l.telefone, "marca": linha["marca"], "unidade": l.unidade,
            "entrouEm": _iso(l.criado_em), "etapaEm": _iso(quando), "etapaMaisAlta": alcancadas[-1],
            "plataforma": plataforma(l.origem), "origem": l.origem,
            "campanha": linha["campanha"], "conjunto": linha["conjunto"], "anuncio": linha["anuncio"],
            "vinculo": l.vinculo, "valorVenda": ev["venda"].valor if "venda" in ev else None,
        })
    saida.sort(key=lambda x: x["etapaEm"] or "", reverse=True)
    return {"total": len(saida), "leads": saida[:500], "cortado": len(saida) > 500}


_EXPLICA_VINCULO = {
    "id": ("certeza", 'O nome do anúncio que chegou no Followize termina com "ID {ad_id}" — é exatamente este anúncio no Meta.'),
    "nome": ("provável", "Sem ID no nome: ligado pelo nome do anúncio, do conjunto e da campanha que chegaram no "
                         "Followize. Só um anúncio da marca bate com esses nomes."),
    "ambiguo": ("incerto", "Sem ID no nome e mais de um anúncio da marca tem o mesmo nome — não dá pra dizer qual foi."),
    "pendente": ("incerto", "O nome do anúncio que chegou no Followize não bate com nenhum anúncio que o FEFO conhece."),
    "sem_anuncio": ("sem anúncio", "O Followize não informou anúncio: o contato chegou por outro canal (WhatsApp direto, site, loja...)."),
}


def _resumo_payload(bruto: str | None) -> dict:
    """Campos do aviso original do Followize que servem de prova, sem despejar o JSON inteiro."""
    try:
        p = json.loads(bruto or "")
    except ValueError:
        return {}
    if isinstance(p, list):
        p = p[0] if p else {}
    if not isinstance(p, dict):
        return {}
    tracking = p.get("tracking") or {}
    resumo = {
        "Origem (tracking)": tracking.get("source"), "Mídia (tracking)": tracking.get("medium"),
        "Campanha (tracking)": tracking.get("campaign"), "Conteúdo (tracking)": tracking.get("content"),
        "Termo (tracking)": tracking.get("term"), "Time no Followize": (p.get("team") or {}).get("name"),
        "Interesse": (p.get("interests") or {}).get("brand") if isinstance(p.get("interests"), dict) else None,
        "Status": p.get("status"),
    }
    for campo in ("notes", "details", "observation", "message"):
        if isinstance(p.get(campo), str) and p[campo].strip():
            resumo[{"notes": "Anotações", "details": "Detalhes", "observation": "Observação", "message": "Mensagem"}[campo]] = p[campo].strip()
    return {k: v for k, v in resumo.items() if v not in (None, "")}


def _mascarar_documentos(campos: dict[str, str]) -> dict[str, str]:
    """CPF/RG/CNH que o formulário pediu não precisam aparecer inteiros no painel: só os 3 últimos
    dígitos, o bastante pra conferir com o Followize ou a loja."""
    saida = {}
    for nome, valor in campos.items():
        if any(t in normalizar_nome(nome) for t in ("cpf", "cnpj", "rg", "cnh", "documento")):
            digitos = "".join(ch for ch in valor if ch.isdigit())
            valor = ("•" * max(len(digitos) - 3, 3) + digitos[-3:]) if digitos else "•••"
        saida[nome] = valor
    return saida


@router.get("/funil-leads/lead/{lead_id}")
def ficha_do_lead(lead_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    l = db.get(Lead, lead_id)
    permitidas = allowed_brand_ids(user, db)
    if not l or (permitidas is not None and l.brand_id not in permitidas):
        raise HTTPException(status_code=404, detail="Lead não encontrado.")
    marca = db.get(Brand, l.brand_id) if l.brand_id else None

    avisos = []
    if l.followize_lead_id:
        for a in db.query(FollowizeLeadEvent).filter(FollowizeLeadEvent.followize_lead_id == l.followize_lead_id) \
                .order_by(FollowizeLeadEvent.recebido_em):
            avisos.append({"evento": a.evento, "recebidoEm": _iso(a.recebido_em), "campos": _resumo_payload(a.payload_bruto),
                           "bruto": a.payload_bruto})
    tracking = next((a["campos"] for a in avisos if a["evento"] == "lead_criado"), {})

    anuncio = None
    if l.ad_id:
        cad = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == l.ad_id).first()
        metricas = db.query(AdDailyMetric).filter(AdDailyMetric.ad_id == l.ad_id).all()
        thumb = next((m.thumbnail_url for m in sorted(metricas, key=lambda m: m.data, reverse=True) if m.thumbnail_url), None)
        conta = db.get(AdAccount, marca.ad_account_id) if marca and marca.ad_account_id else None
        anuncio = {
            "adId": l.ad_id, "nome": l.nome_anuncio if l.meta_lead_id else ((cad.nome_anuncio if cad else None) or l.nome_anuncio),
            "conjunto": cad.nome_conjunto if cad else None, "campanha": cad.nome_campanha if cad else None,
            "thumbnail": thumb, "gastoTotal": round(sum(m.gasto or 0 for m in metricas), 2),
            "leadsMeta": sum(m.leads or 0 for m in metricas),
            "linkMeta": META_AD_URL.format(conta.meta_account_id.replace("act_", ""), l.ad_id) if conta else None,
            "temIdNoNome": bool(extrair_id_anuncio((cad.nome_anuncio if cad else None) or l.nome_anuncio)),
        }

    # Último aviso de webhook da Letalk deste telefone (quando os bots um dia avisarem o FEFO).
    etiquetas = []
    if l.telefone:
        for e in db.query(LetalkLeadEvent).filter(LetalkLeadEvent.telefone.like(f"%{l.telefone[-4:]}"))                 .order_by(LetalkLeadEvent.id.desc()).limit(200):
            if normalizar_telefone(e.telefone) == l.telefone and e.tags:
                etiquetas.append({"quando": _iso(getattr(e, "recebido_em", None)), "tags": e.tags})
                break

    meta = None
    if l.meta_lead_id:
        from app.meta_leads import campos_do_formulario
        from app.models import MetaLeadForm
        try:
            bruto = json.loads(l.meta_bruto or "{}")
        except ValueError:
            bruto = {}
        form = db.get(MetaLeadForm, l.meta_form_id) if l.meta_form_id else None
        meta = {
            "leadId": l.meta_lead_id, "criadoEm": bruto.get("created_time"),
            "rede": {"ig": "Instagram", "fb": "Facebook"}.get((bruto.get("platform") or "").lower(), bruto.get("platform")),
            "organico": bool(bruto.get("is_organic")),
            "formulario": form.nome if form else l.meta_form_id, "pagina": form.page_nome if form else None,
            "campanha": bruto.get("campaign_name"), "conjunto": bruto.get("adset_name"), "anuncio": bruto.get("ad_name"),
            "ids": {"campanha": bruto.get("campaign_id"), "conjunto": bruto.get("adset_id"), "anuncio": bruto.get("ad_id")},
            "respostas": _mascarar_documentos(campos_do_formulario(bruto)),
        }

    confianca, explicacao = _EXPLICA_VINCULO.get(l.vinculo, ("incerto", ""))
    if l.meta_lead_id and l.vinculo == "id":
        confianca, explicacao = "certeza", "O próprio Meta informou o anúncio no cadastro deste lead (formulário de lead do Meta)."
    return {
        "id": l.id, "nome": l.nome, "telefone": l.telefone, "email": l.email,
        "marca": marca.nome if marca else "Sem marca", "unidade": l.unidade, "entrouEm": _iso(l.criado_em),
        "plataforma": plataforma(l.origem, tracking.get("Origem (tracking)"), tracking.get("Mídia (tracking)")),
        "origem": l.origem,
        "followize": {"id": l.followize_lead_id, "link": FOLLOWIZE_LEAD_URL.format(l.followize_lead_id)
                      if l.followize_lead_id and l.followize_lead_id.isdigit() else None, "avisos": avisos},
        "nomesRecebidos": {"campanha": l.nome_campanha, "conjunto": l.nome_conjunto, "anuncio": l.nome_anuncio},
        "vinculo": {"tipo": l.vinculo, "confianca": confianca, "explicacao": explicacao.format(ad_id=l.ad_id)},
        "anuncio": anuncio,
        "meta": meta,
        "letalk": {"contatos": [c for c in (l.letalk_client_ids or "").split(",") if c],
                   "conferidoEm": _iso(l.letalk_conferido_em), "avisos": etiquetas},
        "linhaDoTempo": [
            {"etapa": e.etapa, "nome": NOMES_ETAPA.get(e.etapa, e.etapa), "quando": _iso(e.ocorrido_em), "fonte": e.fonte, "valor": e.valor}
            for e in sorted(db.query(LeadEvento).filter(LeadEvento.lead_id == l.id), key=lambda e: e.ocorrido_em)
        ],
    }


# Eventos que os bots da Letalk mandam ao pixel do Meta. O Meta só devolve TOTAIS por evento e
# por hora — não diz de qual pessoa, marca ou anúncio foi cada um (dado do usuário vai em hash).
# Por isso "Não Responderam" do pixel entra no funil só como total geral, nunca por lead.
PIXEL_LETALK_ID = "1084763130768659"
PIXEL_EVENTO_ETAPA = {"Lead": "lead", "Não Responderam": "nao_respondeu", "Simulação": "simulacao",
                      "Test Drive": "test_drive", "Purchase": "venda"}
_cache_pixel: dict[tuple, tuple[datetime, dict]] = {}


@router.get("/funil-leads/pixel")
def eventos_do_pixel(inicio: date, fim: date, user: User = Depends(get_current_user)):
    import httpx

    from app.config import META_ACCESS_TOKEN, META_API_VERSION, META_DEMO_MODE

    if META_DEMO_MODE:
        return {"disponivel": False, "etapas": {}}
    chave = (inicio, fim)
    agora = datetime.utcnow()
    if chave in _cache_pixel and agora - _cache_pixel[chave][0] < timedelta(hours=1):
        return _cache_pixel[chave][1]
    de, ate = _utc_do_dia_local(inicio), _utc_do_dia_local(fim + timedelta(days=1))
    epoch = datetime(1970, 1, 1)
    try:
        resp = httpx.get(
            f"https://graph.facebook.com/{META_API_VERSION}/{PIXEL_LETALK_ID}/stats",
            params={"aggregation": "event", "start_time": int((de - epoch).total_seconds()),
                    "end_time": int((min(ate, agora) - epoch).total_seconds()), "access_token": META_ACCESS_TOKEN},
            timeout=60,
        )
        resp.raise_for_status()
    except Exception as exc:
        return {"disponivel": False, "erro": str(exc)[:200], "etapas": {}}
    totais: dict[str, int] = {}
    for bloco in resp.json().get("data", []):
        for item in bloco.get("data", []):
            totais[item.get("value")] = totais.get(item.get("value"), 0) + int(item.get("count") or 0)
    resultado = {"disponivel": True, "eventos": totais,
                 "etapas": {etapa: totais.get(ev, 0) for ev, etapa in PIXEL_EVENTO_ETAPA.items()}}
    _cache_pixel[chave] = (agora, resultado)
    return resultado


@router.get("/funil-leads/anuncios-sem-id")
def get_anuncios_sem_id(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Anúncios que gastaram nos últimos 3 dias e ainda não têm "| ID <número>" no nome — os
    leads deles caem na busca por nome, que pode errar."""
    permitidas = allowed_brand_ids(user, db)
    desde = date.today() - timedelta(days=3)
    q = db.query(AdDailyMetric).filter(AdDailyMetric.data >= desde, AdDailyMetric.gasto > 0)
    if permitidas is not None:
        q = q.filter(AdDailyMetric.brand_id.in_(permitidas or [-1]))
    marcas = {b.id: b.nome for b in db.query(Brand).all()}
    vistos = {}
    for m in q.all():
        if m.ad_id in vistos or extrair_id_anuncio(m.nome_anuncio):
            continue
        vistos[m.ad_id] = {"ad_id": m.ad_id, "anuncio": m.nome_anuncio, "marca": marcas.get(m.brand_id, "—")}
    return sorted(vistos.values(), key=lambda a: (a["marca"], a["anuncio"] or ""))
