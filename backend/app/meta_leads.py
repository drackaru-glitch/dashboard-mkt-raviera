"""Leads lidos direto dos formulários de cadastro do Meta (Lead Ads) — o caminho que não depende
do Followize nem da TI pra saber de onde cada lead veio.

Cada lead do Meta já vem com o anúncio, o conjunto e a campanha EXATOS (ad_id, adset_id,
campaign_id) e a rede (fb/ig): o vínculo é sempre exato, sem precisar do "| ID" no nome do anúncio.

Acesso: META_LEADS_TOKEN (token de usuário com leads_retrieval — ver app.config). A partir dele
pegamos o token de cada página (/me/accounts) e lemos /{página}/leadgen_forms e /{form}/leads.

Custo: são ~650 formulários. A cada rodada lemos a lista de formulários (com a contagem de leads
de cada um) e só buscamos leads nos formulários cuja contagem mudou desde a última leitura
(MetaLeadForm.leads_count) — numa rodada normal são poucas chamadas.

Dedupe com as outras fontes: o mesmo cliente pode chegar também pelo Followize (aviso) e pela
Letalk. Pelo telefone, dentro de 7 dias, o lead é o mesmo: o do Meta completa o que já existia
(e passa a mandar no anúncio, por ser exato) em vez de criar outro.
"""

import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy.orm import Session

from app.config import META_API_VERSION, META_LEADS_TOKEN
from app.funil_leads import _JANELA_ADOCAO, normalizar_nome, normalizar_telefone, registrar_etapa
from app.models import AdDailyMetric, AnuncioMeta, Lead, LeadEvento, MetaLeadForm

BASE = f"https://graph.facebook.com/{META_API_VERSION}"
# Primeira leitura de um formulário: até onde voltar. Cobre o mês anterior inteiro e o mês fiscal
# anterior (que começa no dia 26 do mês retrasado).
DIAS_PRIMEIRA_LEITURA = 75


class MetaLeadsSemAcesso(Exception):
    pass


def disponivel() -> bool:
    return bool(META_LEADS_TOKEN)


def _get(caminho: str, token: str, **params) -> dict:
    params["access_token"] = token
    resp = httpx.get(caminho if caminho.startswith("http") else f"{BASE}/{caminho}", params=params, timeout=60)
    dados = resp.json()
    if "error" in dados:
        erro = dados["error"]
        if erro.get("code") in (190, 102) or resp.status_code == 401:
            raise MetaLeadsSemAcesso(erro.get("message", "token recusado"))
        raise RuntimeError(f"{caminho.split('?')[0]}: {erro.get('message')}")
    return dados


def _todas_as_paginas(caminho: str, token: str, **params) -> list[dict]:
    itens, dados = [], _get(caminho, token, **params)
    while True:
        itens += dados.get("data", [])
        proxima = (dados.get("paging") or {}).get("next")
        if not proxima:
            return itens
        resp = httpx.get(proxima, timeout=60).json()  # o link "next" já traz o token
        if "error" in resp:
            raise RuntimeError(resp["error"].get("message"))
        dados = resp


def _data_meta(valor: str | None) -> datetime | None:
    """'2026-11-30T14:05:11+0000' -> datetime UTC sem fuso (como o resto do banco)."""
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%Y-%m-%dT%H:%M:%S%z").astimezone(timezone.utc).replace(tzinfo=None)
    except ValueError:
        return None


def campos_do_formulario(lead: dict) -> dict[str, str]:
    """field_data do Meta -> {nome do campo: primeira resposta}."""
    saida = {}
    for campo in lead.get("field_data") or []:
        valores = campo.get("values") or []
        if campo.get("name") and valores:
            saida[campo["name"]] = str(valores[0])
    return saida


def _procurar(campos: dict[str, str], *trechos: str) -> str | None:
    for nome, valor in campos.items():
        alvo = normalizar_nome(nome).replace(" ", "_")
        if any(t in alvo for t in trechos):
            return valor
    return None


def _marca_do_anuncio(db: Session, ad_id: str | None, campaign_id: str | None = None) -> int | None:
    """Marca pelo anúncio (cadastro ou gasto já sincronizados); sem ele, por outro anúncio da
    mesma campanha — a marca do FEFO é decidida por conta + nome da campanha, então a campanha basta."""
    if ad_id:
        cad = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == ad_id).first()
        if cad and cad.brand_id:
            return cad.brand_id
        m = db.query(AdDailyMetric.brand_id).filter(AdDailyMetric.ad_id == ad_id).first()
        if m:
            return m[0]
    if campaign_id:
        cad = db.query(AnuncioMeta).filter(AnuncioMeta.campaign_id == campaign_id, AnuncioMeta.brand_id.isnot(None)).first()
        if cad:
            return cad.brand_id
    return None


def gravar_lead_meta(db: Session, bruto: dict, form: MetaLeadForm | None = None) -> tuple[Lead, str]:
    """Grava (ou completa) um lead vindo do Meta. Devolve (lead, "novo" | "completado" | "ja_existia").
    Não faz commit."""
    meta_id = str(bruto["id"])
    existente = db.query(Lead).filter(Lead.meta_lead_id == meta_id).first()
    if existente:
        return existente, "ja_existia"

    campos = campos_do_formulario(bruto)
    telefone = normalizar_telefone(_procurar(campos, "phone", "telefone", "celular", "whatsapp"))
    criado = _data_meta(bruto.get("created_time")) or datetime.utcnow()
    rede = {"ig": "Instagram", "fb": "Facebook"}.get((bruto.get("platform") or "").lower())
    organico = bool(bruto.get("is_organic"))

    lead = None
    if telefone:
        # Mesmo cliente que já chegou pelo Followize ou pela Letalk: completa em vez de duplicar.
        lead = (
            db.query(Lead)
            .filter(Lead.telefone == telefone, Lead.meta_lead_id.is_(None),
                    Lead.criado_em >= criado - _JANELA_ADOCAO, Lead.criado_em <= criado + _JANELA_ADOCAO)
            .order_by(Lead.criado_em.desc())
            .first()
        )
    novo = lead is None
    if novo:
        lead = Lead(criado_em=criado)
        db.add(lead)
    elif criado < lead.criado_em:
        lead.criado_em = criado  # a entrada de verdade é quando o cliente preencheu o formulário
        lead.canal = None  # entrou pelo formulário, antes do link da Letalk
        etapa = db.query(LeadEvento).filter(LeadEvento.lead_id == lead.id, LeadEvento.etapa == "lead").first() if lead.id else None
        if etapa:
            etapa.ocorrido_em = criado

    lead.meta_lead_id = meta_id
    lead.meta_form_id = str(bruto.get("form_id") or (form.form_id if form else "")) or None
    lead.meta_bruto = json.dumps(bruto, ensure_ascii=False)
    lead.telefone = lead.telefone or telefone
    lead.nome = lead.nome or _procurar(campos, "full_name", "nome", "name")
    lead.email = lead.email or _procurar(campos, "email")
    if rede and (not lead.origem or lead.origem == "Letalk"):
        lead.origem = f"{rede} lead ads" if not organico else f"{rede} (formulário orgânico)"
    # O anúncio do Meta é exato: passa por cima do que o vínculo por nome tinha achado.
    if bruto.get("ad_id") and not organico:
        lead.ad_id = str(bruto["ad_id"])
        lead.nome_anuncio = bruto.get("ad_name") or lead.nome_anuncio
        lead.nome_conjunto = bruto.get("adset_name") or lead.nome_conjunto
        lead.nome_campanha = bruto.get("campaign_name") or lead.nome_campanha
        lead.vinculo = "id"
        lead.brand_id = _marca_do_anuncio(db, lead.ad_id, bruto.get("campaign_id")) or lead.brand_id
    elif novo:
        lead.vinculo = "sem_anuncio"
    lead.atualizado_em = datetime.utcnow()
    db.flush()
    registrar_etapa(db, lead, "lead", lead.criado_em, "meta")
    return lead, "novo" if novo else "completado"


def remarcar_sem_marca(db: Session) -> int:
    """Lead do Meta sem marca: tenta pelo anúncio/campanha de novo (o gasto pode ter sido
    sincronizado depois) e, se não der, pela marca predominante da PÁGINA — quando pelo menos 80%
    dos leads já marcados daquela página são de uma marca só. Página dividida fica sem marca."""
    sem = db.query(Lead).filter(Lead.meta_lead_id.isnot(None), Lead.brand_id.is_(None)).all()
    if not sem:
        return 0
    paginas = {f.form_id: f.page_id for f in db.query(MetaLeadForm)}
    contagem: dict[str, dict[int, int]] = {}
    for form_id, brand_id in db.query(Lead.meta_form_id, Lead.brand_id).filter(Lead.meta_lead_id.isnot(None), Lead.brand_id.isnot(None)):
        pg = paginas.get(form_id)
        if pg:
            contagem.setdefault(pg, {}).setdefault(brand_id, 0)
            contagem[pg][brand_id] += 1
    predominante = {}
    for pg, marcas in contagem.items():
        brand_id, n = max(marcas.items(), key=lambda kv: kv[1])
        if n >= 0.8 * sum(marcas.values()):
            predominante[pg] = brand_id
    resolvidos = 0
    for lead in sem:
        bruto = json.loads(lead.meta_bruto or "{}")
        lead.brand_id = _marca_do_anuncio(db, lead.ad_id, bruto.get("campaign_id")) or predominante.get(paginas.get(lead.meta_form_id))
        resolvidos += bool(lead.brand_id)
    return resolvidos


def ler_leads_meta(db: Session, dias_primeira_leitura: int = DIAS_PRIMEIRA_LEITURA) -> dict:
    """Uma rodada: confere todos os formulários e lê os leads novos dos que mudaram. Faz commit
    por formulário (uma rodada longa não perde tudo num erro no meio)."""
    resumo = {"paginas": 0, "formularios": 0, "formularios_lidos": 0, "leads_novos": 0, "leads_completados": 0,
              "sem_marca": 0, "erros": [], "parou": None}
    if not disponivel():
        resumo["parou"] = "sem META_LEADS_TOKEN"
        return resumo
    agora = datetime.utcnow()
    try:
        paginas = _todas_as_paginas("me/accounts", META_LEADS_TOKEN, fields="id,name,access_token", limit=100)
    except MetaLeadsSemAcesso as exc:
        resumo["parou"] = f"token recusado: {exc}"
        return resumo
    resumo["paginas"] = len(paginas)
    campos_lead = ("id,created_time,ad_id,ad_name,adset_id,adset_name,campaign_id,campaign_name,"
                   "form_id,platform,is_organic,field_data")

    for pagina in paginas:
        try:
            forms = _todas_as_paginas(f"{pagina['id']}/leadgen_forms", pagina["access_token"],
                                      fields="id,name,leads_count", limit=100)
        except Exception as exc:
            resumo["erros"].append(f"{pagina.get('name')}: {exc}")
            continue
        for f in forms:
            resumo["formularios"] += 1
            reg = db.get(MetaLeadForm, f["id"]) or MetaLeadForm(form_id=f["id"], page_id=pagina["id"])
            reg.page_nome, reg.nome, reg.verificado_em = pagina.get("name"), f.get("name"), agora
            contagem = f.get("leads_count")
            if reg.leads_count is not None and contagem == reg.leads_count:
                db.merge(reg)
                continue
            desde = (reg.lido_ate - timedelta(hours=1)) if reg.lido_ate else agora - timedelta(days=dias_primeira_leitura)
            filtro = json.dumps([{"field": "time_created", "operator": "GREATER_THAN", "value": int(desde.replace(tzinfo=timezone.utc).timestamp())}])
            try:
                leads = _todas_as_paginas(f"{f['id']}/leads", pagina["access_token"], fields=campos_lead,
                                          filtering=filtro, limit=500)
            except Exception as exc:
                resumo["erros"].append(f"{pagina.get('name')} / {f.get('name')}: {exc}")
                continue
            resumo["formularios_lidos"] += 1
            for bruto in leads:
                bruto.setdefault("form_id", f["id"])
                lead, situacao = gravar_lead_meta(db, bruto, reg)
                if situacao == "novo":
                    resumo["leads_novos"] += 1
                elif situacao == "completado":
                    resumo["leads_completados"] += 1
                if situacao != "ja_existia" and not lead.brand_id:
                    resumo["sem_marca"] += 1
                criado = _data_meta(bruto.get("created_time"))
                if criado and (not reg.lido_ate or criado > reg.lido_ate):
                    reg.lido_ate = criado
            reg.leads_count = contagem
            db.merge(reg)
            db.commit()
    remarcar_sem_marca(db)
    db.commit()
    return resumo
