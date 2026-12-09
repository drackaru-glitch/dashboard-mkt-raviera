"""Funil por lead: transforma os avisos do Followize em um cadastro de leads (Lead) com as
etapas por que cada um passou (LeadEvento), e liga cada lead ao anúncio do Meta que o gerou.

O Followize não manda ID de anúncio, só NOMES (anúncio e conjunto nas anotações do "Novo
lead", campanha nos detalhes). Por isso, desde 30/11/2026 o padrão é colocar o ID do anúncio
no fim do nome dele no Meta ("... | ID 120253205495150325"): com isso o vínculo é exato. Lead
de anúncio sem ID cai na busca por nomes (campanha + conjunto + anúncio), que resolve a maioria
mas não tudo — ver Lead.vinculo.

O formato do aviso do Followize ainda não foi visto de verdade (o FEFO só roda local e o
Followize não alcança). Por isso a leitura aqui é tolerante: procura cada campo por vários
nomes possíveis e lê as anotações como texto livre. O aviso bruto continua salvo em
FollowizeLeadEvent — se algum campo vier com outro nome, dá pra reprocessar tudo depois.
"""

import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

import httpx

from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import AdDailyMetric, AnuncioMeta, FollowizeTeamMap, Lead, LeadEvento

# "ID 1202...", "ID: 1202...", "ID#1202..." — o ID de anúncio do Meta tem 15 a 20 dígitos.
_RE_ID_ANUNCIO = re.compile(r"\bID\s*[:#]?\s*(\d{15,20})\b", re.IGNORECASE)
_RE_NOME_ANUNCIO = re.compile(r"Nome do an[uú]ncio\s*:\s*(.+)", re.IGNORECASE)
_RE_NOME_CONJUNTO = re.compile(r"Nome do conjunto\s*:\s*(.+)", re.IGNORECASE)
_RE_CAMPANHA = re.compile(r"(?<!\w)Campanha\s*:\s*(.+)", re.IGNORECASE)
_RE_ORIGEM = re.compile(r"(?<!\w)Origem\s*:\s*(.+)", re.IGNORECASE)

# Sem fuso no horário do aviso, assume o de Brasília (o servidor do Followize). A confirmar
# com o primeiro aviso real — erro de 1-2h não muda o dia na grande maioria dos leads.
_FUSO_PADRAO_FOLLOWIZE = timezone(timedelta(hours=-3))
# Dia "do lead" pra comparar com o gasto do anúncio: contas de anúncio do grupo usam o
# horário de Cuiabá/Campo Grande.
_FUSO_CONTAS = timezone(timedelta(hours=-4))


# ---------------------------------------------------------------- normalização

def normalizar_telefone(valor) -> str | None:
    """Deixa no formato 55 + DDD + número, só dígitos. Corrige os dois defeitos vistos nas
    planilhas: sem o 55 na frente e celular antigo sem o 9."""
    if not valor:
        return None
    digitos = re.sub(r"\D", "", str(valor)).lstrip("0")
    if len(digitos) in (10, 11):
        digitos = "55" + digitos
    if len(digitos) == 12 and digitos.startswith("55") and digitos[4] in "6789":
        digitos = digitos[:4] + "9" + digitos[4:]  # celular de 8 dígitos: falta o 9
    return digitos if len(digitos) in (12, 13) and digitos.startswith("55") else None


def normalizar_nome(valor: str | None) -> str:
    """Pra comparar nomes de anúncio/conjunto/campanha: sem acento, sem caixa, espaços únicos.
    O Followize às vezes traz espaço duplo onde o Meta tem um só ("2027  | R$")."""
    if not valor:
        return ""
    sem_acento = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.casefold().split())


def extrair_id_anuncio(nome_anuncio: str | None) -> str | None:
    if not nome_anuncio:
        return None
    achado = _RE_ID_ANUNCIO.search(nome_anuncio)
    return achado.group(1) if achado else None


# ---------------------------------------------------------------- leitura do aviso

def _procurar_chave(payload, chaves: tuple[str, ...]):
    """Primeiro valor não vazio de qualquer uma das chaves, em qualquer nível do JSON."""
    if isinstance(payload, dict):
        for chave in chaves:
            valor = payload.get(chave)
            if valor not in (None, "", [], {}) and not isinstance(valor, (dict, list)):
                return valor
        for valor in payload.values():
            achado = _procurar_chave(valor, chaves)
            if achado not in (None, ""):
                return achado
    elif isinstance(payload, list):
        for item in payload:
            achado = _procurar_chave(item, chaves)
            if achado not in (None, ""):
                return achado
    return None


def _textos(payload) -> list[str]:
    """Todos os textos do aviso — as anotações ("Nome do anuncio: ...") podem vir em qualquer campo."""
    if isinstance(payload, str):
        return [payload]
    if isinstance(payload, dict):
        return [t for v in payload.values() for t in _textos(v)]
    if isinstance(payload, list):
        return [t for v in payload for t in _textos(v)]
    return []


def _primeira_linha(regex: re.Pattern, textos: list[str]) -> str | None:
    for texto in textos:
        achado = regex.search(texto)
        if achado:
            valor = achado.group(1).strip()
            if valor:
                return valor
    return None


def _ler_data(valor) -> datetime | None:
    """Data do aviso convertida pra UTC sem fuso (padrão de todas as datas do FEFO)."""
    if not valor:
        return None
    if isinstance(valor, (int, float)):
        return datetime.utcfromtimestamp(valor / 1000 if valor > 1e11 else valor)
    texto = str(valor).strip().replace("Z", "+00:00")
    for formato in (None, "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M:%S"):
        try:
            dt = datetime.fromisoformat(texto) if formato is None else datetime.strptime(texto, formato)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_FUSO_PADRAO_FOLLOWIZE)
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return None


def ler_aviso_followize(payload: dict) -> dict:
    textos = _textos(payload)
    tracking = payload.get("tracking") if isinstance(payload.get("tracking"), dict) else {}
    nome_anuncio = (
        _primeira_linha(_RE_NOME_ANUNCIO, textos)
        or tracking.get("ad") or tracking.get("ad_name") or tracking.get("utm_content")
    )
    return {
        "followize_lead_id": str(payload["id"]) if payload.get("id") is not None else None,
        "telefone": normalizar_telefone(_procurar_chave(payload, ("cellphone", "phone", "mobile", "celular", "telefone"))),
        "nome": _procurar_chave(payload, ("name", "nome", "full_name")),
        "email": _procurar_chave(payload, ("email", "e-mail")),
        "unidade": (payload.get("team") or {}).get("name") if isinstance(payload.get("team"), dict) else None,
        "origem": _primeira_linha(_RE_ORIGEM, textos) or tracking.get("source"),
        "nome_campanha": _primeira_linha(_RE_CAMPANHA, textos) or tracking.get("campaign") or tracking.get("utm_campaign"),
        "nome_conjunto": _primeira_linha(_RE_NOME_CONJUNTO, textos) or tracking.get("adset") or tracking.get("utm_term"),
        "nome_anuncio": nome_anuncio,
        "criado_em": _ler_data(_procurar_chave(payload, ("created_at", "createdAt", "creation_date", "date"))),
    }


# ---------------------------------------------------------------- vínculo com o anúncio

def _dia_local(dt: datetime) -> date:
    return dt.replace(tzinfo=timezone.utc).astimezone(_FUSO_CONTAS).date()


def vincular_anuncio(db: Session, lead: Lead) -> None:
    """Acha o anúncio do lead e preenche ad_id/brand_id/vinculo. Seguro rodar de novo: é o
    que a sincronização faz com os leads ainda "pendente" ou "ambiguo"."""
    if not lead.nome_anuncio:
        lead.vinculo = "sem_anuncio"
        return

    ad_id = extrair_id_anuncio(lead.nome_anuncio)
    if ad_id:
        lead.ad_id = ad_id
        lead.vinculo = "id"
        anuncio = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == ad_id).first()
        if anuncio and anuncio.brand_id and not lead.brand_id:
            lead.brand_id = anuncio.brand_id
        return

    alvo_anuncio = normalizar_nome(lead.nome_anuncio)
    candidatos = [
        a for a in db.query(AnuncioMeta).all()
        if normalizar_nome(a.nome_anuncio) == alvo_anuncio
    ]
    if lead.nome_conjunto:
        alvo = normalizar_nome(lead.nome_conjunto)
        candidatos = [a for a in candidatos if normalizar_nome(a.nome_conjunto) == alvo]
    if lead.nome_campanha and len(candidatos) > 1:
        alvo = normalizar_nome(lead.nome_campanha)
        candidatos = [a for a in candidatos if normalizar_nome(a.nome_campanha) == alvo] or candidatos
    if len(candidatos) > 1:
        # Desempate: só os anúncios que gastaram no dia em que o lead entrou.
        dia = _dia_local(lead.criado_em)
        com_gasto = {
            m.ad_id for m in db.query(AdDailyMetric).filter(
                AdDailyMetric.ad_id.in_([a.ad_id for a in candidatos]),
                AdDailyMetric.data == dia,
                AdDailyMetric.gasto > 0,
            )
        }
        candidatos = [a for a in candidatos if a.ad_id in com_gasto] or candidatos

    if len(candidatos) == 1:
        lead.ad_id = candidatos[0].ad_id
        lead.vinculo = "nome"
        if candidatos[0].brand_id and not lead.brand_id:
            lead.brand_id = candidatos[0].brand_id
    else:
        lead.ad_id = None
        lead.vinculo = "ambiguo" if candidatos else "pendente"


def revincular_pendentes(db: Session) -> int:
    """Depois de cada sincronização: o cadastro de anúncios pode ter crescido, então leads que
    ainda não tinham anúncio (ou tinham mais de um candidato) ganham outra chance."""
    pendentes = db.query(Lead).filter(Lead.vinculo.in_(("pendente", "ambiguo"))).all()
    resolvidos = 0
    for lead in pendentes:
        vincular_anuncio(db, lead)
        resolvidos += lead.vinculo in ("id", "nome")
    # Leads com ID no nome mas sem marca: o anúncio pode ter entrado no cadastro agora.
    for lead in db.query(Lead).filter(Lead.vinculo == "id", Lead.brand_id.is_(None)).all():
        anuncio = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == lead.ad_id).first()
        if anuncio and anuncio.brand_id:
            lead.brand_id = anuncio.brand_id
    return resolvidos


def atualizar_cadastro_anuncios(db: Session, brand_id: int, linhas: list[dict]) -> None:
    """Grava/atualiza o AnuncioMeta a partir das linhas de get_ads_daily (uma por anúncio/dia)."""
    vistos: dict[str, dict] = {}
    for linha in linhas:
        vistos[linha["ad_id"]] = linha
    for ad_id, linha in vistos.items():
        anuncio = db.query(AnuncioMeta).filter(AnuncioMeta.ad_id == ad_id).first()
        if not anuncio:
            anuncio = AnuncioMeta(ad_id=ad_id)
            db.add(anuncio)
        anuncio.brand_id = brand_id
        anuncio.nome_anuncio = linha.get("nome_anuncio")
        anuncio.adset_id = linha.get("adset_id")
        anuncio.nome_conjunto = linha.get("adset_name")
        anuncio.campaign_id = linha.get("campaign_id")
        anuncio.nome_campanha = linha.get("campaign_name")
        anuncio.atualizado_em = datetime.utcnow()


# ---------------------------------------------------------------- etapas

def registrar_etapa(db: Session, lead: Lead, etapa: str, quando: datetime, fonte: str, valor: float | None = None) -> bool:
    """Grava a etapa só se o lead ainda não tinha — a primeira vez é a que vale."""
    existente = db.query(LeadEvento).filter(LeadEvento.lead_id == lead.id, LeadEvento.etapa == etapa).first()
    if existente:
        if valor is not None and existente.valor is None:
            existente.valor = valor
        return False
    db.add(LeadEvento(lead_id=lead.id, etapa=etapa, ocorrido_em=quando, fonte=fonte, valor=valor))
    return True


def _brand_do_time(db: Session, unidade: str | None) -> int | None:
    if not unidade:
        return None
    mapa = db.query(FollowizeTeamMap).filter(FollowizeTeamMap.team_nome == unidade).first()
    return mapa.brand_id if mapa else None


# ---------------------------------------------------------------- Letalk

# Trecho do nome da etiqueta (já normalizado: sem acento, minúsculo) -> etapa do funil. Por
# trecho e não nome exato porque já houve variações ("AGENDAMENTO TEST DRIVE", e o bot antigo
# "Test Drive"). Etiqueta que não bate com nenhum trecho é ignorada.
# Etiquetas existentes na Letalk em 30/11/2026 (conferido na tela): AGENDAMENTO TEST DRIVE,
# SIMULAÇÃO, VENDA, Cliente Frio, clientes de evento nissan, Clientes Emilli/Leticia/Vivian,
# Lead já existente, Teste Agente. "Não respondeu" saiu do funil em 02/12/2026 (Felipe: só
# quem respondeu interessa).
ETAPAS_POR_TAG = (
    ("simulacao", "simulacao"),
    ("test drive", "test_drive"),
    ("teste drive", "test_drive"),
)
# Venda é por nome exato: "venda" como trecho pegaria qualquer etiqueta que um dia tenha
# "venda" no meio do nome.
VENDA_TAGS = {"venda", "vendas", "venda ganha"}

# Lead que chegou pela Letalk antes do aviso do Followize (a ordem é Meta -> Letalk ->
# Followize): o aviso do Followize "adota" esse lead pelo telefone, em vez de criar outro.
_JANELA_ADOCAO = timedelta(days=7)


def ler_tags(valor) -> list[str]:
    """A Letalk manda as etiquetas como lista de textos, lista de objetos ({name: ...}) ou
    texto separado por vírgula, dependendo da configuração do bloco — aceita os três."""
    if not valor:
        return []
    if isinstance(valor, str):
        return [t.strip() for t in valor.split(",") if t.strip()]
    nomes = []
    for item in valor if isinstance(valor, list) else [valor]:
        if isinstance(item, dict):
            item = item.get("name") or item.get("nome") or item.get("title") or item.get("tag")
        if item:
            nomes.append(str(item).strip())
    return nomes


def etapas_das_tags(tags: list[str]) -> set[str]:
    etapas = set()
    for tag in tags:
        alvo = normalizar_nome(tag)
        if alvo in VENDA_TAGS:
            etapas.add("venda")
        for trecho, etapa in ETAPAS_POR_TAG:
            if trecho in alvo:
                etapas.add(etapa)
    return etapas


def processar_letalk(db: Session, payload: dict) -> Lead | None:
    """Aplica um aviso da Letalk no funil. A Letalk manda a foto ATUAL de todas as etiquetas do
    contato, não só a que mudou — como cada etapa só é gravada na primeira vez (registrar_etapa),
    a data que fica é a do primeiro aviso em que a etiqueta apareceu. Não faz commit."""
    telefone = normalizar_telefone(payload.get("phone") or _procurar_chave(payload, ("phone", "cellphone", "telefone")))
    etapas = etapas_das_tags(ler_tags(payload.get("tags")))
    if not telefone or not etapas:
        return None

    agora = datetime.utcnow()
    lead = db.query(Lead).filter(Lead.telefone == telefone).order_by(Lead.criado_em.desc()).first()
    if not lead:
        # Ainda não veio do Followize: cria já, pra etapa não se perder. O aviso do Followize,
        # quando chegar, completa este mesmo lead (ver processar_followize).
        lead = Lead(telefone=telefone, nome=payload.get("first_name") or payload.get("name"),
                    email=payload.get("email"), origem="Letalk", criado_em=agora, vinculo="pendente")
        db.add(lead)
        db.flush()
        registrar_etapa(db, lead, "lead", agora, "letalk")
    for etapa in sorted(etapas):
        registrar_etapa(db, lead, etapa, agora, "letalk")
    lead.atualizado_em = agora
    return lead



# ---------------------------------------------------------------- Letalk: leitura por lead
#
# Enquanto os bots da empresa não avisam o FEFO (decisão de 30/11/2026: não mexer neles), as
# etiquetas são LIDAS da Letalk lead a lead (app.letalk_client, só GET). Cada consulta custa
# uma chamada no login de alguém, então: só leads dos últimos 30 dias, quanto mais novo mais
# vezes, e no máximo LETALK_MAX_CONSULTAS_POR_RODADA por rodada (nunca lidos primeiro, dos mais novos pros mais antigos).

# (idade máxima do lead, de quanto em quanto tempo reler as etiquetas dele)
_RELEITURA_POR_IDADE = (
    (timedelta(days=3), timedelta(hours=6)),
    (timedelta(days=14), timedelta(hours=24)),
    (timedelta(days=30), timedelta(hours=72)),
)


def _data_iso_utc(valor) -> datetime | None:
    if not valor:
        return None
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def _precisa_reler(lead: Lead, agora: datetime) -> bool:
    idade = agora - lead.criado_em
    for idade_max, intervalo in _RELEITURA_POR_IDADE:
        if idade <= idade_max:
            return lead.letalk_conferido_em is None or agora - lead.letalk_conferido_em >= intervalo
    return False


def _ids_letalk_do_telefone(telefone: str) -> list[str]:
    """Contatos da Letalk com exatamente este telefone. Busca pelos 8 últimos dígitos (a Letalk
    guarda número com e sem o nono dígito) e confere o número inteiro depois de normalizado."""
    from app import letalk_client

    ids = []
    for c in letalk_client.buscar_clientes(telefone[-8:]):
        fones = {normalizar_telefone((ct.get("data") or {}).get("phone")) for ct in (c.get("contacts") or [])}
        if telefone in fones and c.get("id") is not None:
            ids.append(str(c["id"]))
    return ids


def etiquetas_com_data(cliente: dict) -> list[tuple[str, datetime | None]]:
    """(nome da etiqueta, quando foi colocada no contato) de um /clients/<id> da Letalk."""
    saida = []
    for tag in cliente.get("tags") or []:
        if not isinstance(tag, dict) or not tag.get("name"):
            continue
        assoc = tag.get("tags_associations")
        if isinstance(assoc, list):
            assoc = assoc[0] if assoc else None
        saida.append((tag["name"], _data_iso_utc((assoc or {}).get("created_at"))))
    return saida


# Folga pra etiqueta posta um pouco antes do lead entrar no FEFO (relógios/fuso diferentes).
ETIQUETA_TOLERANCIA = timedelta(days=1)


class _LimiteDaRodada(Exception):
    pass


def _data_letalk(valor) -> datetime | None:
    """A Letalk manda data em ISO ou no formato do JavaScript ("Wed Dec 02 2026 12:21:09 GMT+0")."""
    dt = _data_iso_utc(valor)
    if dt or not valor:
        return dt
    try:
        return datetime.strptime(str(valor)[:24], "%a %b %d %Y %H:%M:%S")
    except ValueError:
        return None


def atendente_das_conversas(chats: list[dict]) -> tuple[str, str, datetime | None] | None:
    """(nome, id, início do atendimento) do atendimento humano mais recente nas conversas."""
    achados = []
    for c in chats:
        at = c.get("attendance") or {}
        if at.get("userName") and at.get("userId") is not None:
            achados.append((str(at["userName"]).strip(), str(at["userId"]), _data_letalk(at.get("createdAt"))))
    if not achados:
        return None
    return max(achados, key=lambda a: a[2] or datetime.min)


# Quantas conversas do contato (as mais recentes) abrir pra achar o atendente pelas mensagens.
CONVERSAS_PARA_ATENDENTE = 1  # quase todo contato tem uma conversa só; cada uma a mais custa uma consulta
_ASSINATURA = re.compile(r"^\*([^*\n]{2,60}):\*")
_EVENTO_ATENDENTE = re.compile(r"^Atendente \*([^*\n]{2,60})\*")


def atendente_das_mensagens(mensagens: list[dict], desde: datetime | None = None) -> tuple[str, str, datetime | None] | None:
    """Quem atendeu, pelas mensagens: a Letalk esvazia `attendance` quando o atendimento é
    finalizado, mas as mensagens do atendente vêm assinadas ("*Julia Medeiros:*") e os avisos
    do sistema dizem "Atendente *Fulana* ...". Fica o atendente humano mais recente; o início é
    a primeira mensagem dele na conversa. O bot não assina, então não entra. `desde`: ignora o
    que é anterior à entrada do lead (cliente que voltou não herda o atendente antigo)."""
    por_usuario: dict[str, dict] = {}
    for m in mensagens:
        uid = m.get("userId")
        texto = (m.get("content") or "").strip()
        achou = (_ASSINATURA.match(texto) if m.get("sentByCustomer") else None) or _EVENTO_ATENDENTE.match(texto)
        if uid is None or not achou:
            continue
        quando = _data_letalk(m.get("createdAt"))
        if desde and quando and quando < desde:
            continue
        d = por_usuario.setdefault(str(uid), {"nome": achou.group(1).strip(), "ultima": quando, "primeira": quando})
        if quando and (not d["ultima"] or quando > d["ultima"]):
            d["ultima"] = quando
        if quando and (not d["primeira"] or quando < d["primeira"]):
            d["primeira"] = quando
    if not por_usuario:
        return None
    uid, d = max(por_usuario.items(), key=lambda kv: kv[1]["ultima"] or datetime.min)
    # O início real: a primeira mensagem desse usuário (ex.: "Atendimento assumido pelo...").
    for m in mensagens:
        if str(m.get("userId")) == uid:
            quando = _data_letalk(m.get("createdAt"))
            if desde and quando and quando < desde:
                continue
            if quando and (not d["primeira"] or quando < d["primeira"]):
                d["primeira"] = quando
    return d["nome"], uid, d["primeira"]


def _atendente(chats: list[dict], consultar, desde: datetime | None = None) -> tuple[str, str, datetime | None] | None:
    """Atendimento aberto (campo `attendance`) ou, se já foi finalizado, pelas mensagens das
    conversas mais recentes do contato. `consultar(funcao, *args)` conta a consulta na rodada."""
    from app import letalk_client

    achado = atendente_das_conversas(chats)
    if achado and (not desde or not achado[2] or achado[2] >= desde):
        return achado
    recentes = sorted(chats, key=lambda c: c.get("id") or 0, reverse=True)[:CONVERSAS_PARA_ATENDENTE]
    achados = [a for a in (atendente_das_mensagens(consultar(letalk_client.mensagens, c), desde) for c in recentes) if a]
    return max(achados, key=lambda a: a[2] or datetime.min) if achados else None


def ler_etiquetas_letalk(db: Session, limite: int | None = None, pausa: float | None = None) -> dict:
    """Uma rodada de leitura das etiquetas na Letalk. Faz commit a cada lead (rodada longa não
    pode perder tudo num erro no meio). Devolve um resumo pra log."""
    import time

    from app import letalk_client
    from app.config import LETALK_MAX_CONSULTAS_POR_RODADA, LETALK_PAUSA_ENTRE_CONSULTAS

    resumo = {"leads": 0, "consultas": 0, "etapas_novas": 0, "sem_contato": 0, "etiquetas_antigas": 0,
              "erros": 0, "parou": None}
    if not letalk_client.disponivel():
        resumo["parou"] = "sem LETALK_SESSION_TOKEN"
        return resumo
    limite = LETALK_MAX_CONSULTAS_POR_RODADA if limite is None else limite
    pausa = LETALK_PAUSA_ENTRE_CONSULTAS if pausa is None else pausa

    agora = datetime.utcnow()
    candidatos = (
        db.query(Lead)
        .filter(or_(Lead.telefone.isnot(None), Lead.letalk_client_ids.isnot(None)),
                Lead.criado_em >= agora - _RELEITURA_POR_IDADE[-1][0])
        .all()
    )
    com_venda = {lid for (lid,) in db.query(LeadEvento.lead_id).filter(LeadEvento.etapa == "venda")}
    # Lead com venda não precisa reler etiqueta, mas entra uma vez a mais se ainda falta quem atendeu.
    fila = [l for l in candidatos if _precisa_reler(l, agora)
            and (l.id not in com_venda or (l.letalk_client_ids and not l.letalk_atendente))]
    # Nunca lidos primeiro, os MAIS NOVOS antes (fila atrasada não pode segurar o mês corrente);
    # depois as releituras, as que estão há mais tempo sem leitura antes.
    fila.sort(key=lambda l: (0, -l.criado_em.timestamp()) if l.letalk_conferido_em is None
              else (1, l.letalk_conferido_em.timestamp()))

    def consultar(funcao, *args):
        if resumo["consultas"] >= limite:
            raise _LimiteDaRodada
        if resumo["consultas"]:
            time.sleep(pausa)
        resumo["consultas"] += 1
        return funcao(*args)

    try:
        for lead in fila:
            ids = [i for i in (lead.letalk_client_ids or "").split(",") if i]
            if not ids and lead.telefone:
                ids = consultar(_ids_letalk_do_telefone, lead.telefone)
                lead.letalk_client_ids = ",".join(ids) or None
            etiquetas = []
            for cid in ids:
                etiquetas += etiquetas_com_data(consultar(letalk_client.cliente, cid))
            if ids and not lead.letalk_atendente:
                chats = []
                for cid in ids:
                    chats += consultar(letalk_client.conversas, cid)
                atendente = _atendente(chats, consultar, lead.criado_em - ETIQUETA_TOLERANCIA)
                if atendente:
                    lead.letalk_atendente, lead.letalk_atendente_id, lead.letalk_atendimento_em = atendente
            # A etiqueta é do CONTATO, não do lead: cliente que já tinha "SIMULAÇÃO" de meses
            # atrás e voltou por um anúncio novo não pode levar essa etapa pro lead novo (em
            # 02/12/2026 eram 33 simulações e 17 test drives assim). Só vale etiqueta posta
            # depois da entrada do lead, com 1 dia de folga. Uma etapa por lead (a mais antiga
            # que vale) — duas etiquetas da mesma etapa derrubavam a rodada na chave única.
            corte = lead.criado_em - ETIQUETA_TOLERANCIA if lead.criado_em else None
            etapas: dict[str, datetime] = {}
            for nome, quando in etiquetas:
                quando = quando or agora
                if corte and quando < corte:
                    resumo["etiquetas_antigas"] += 1
                    continue
                for etapa in etapas_das_tags([nome]):
                    if etapa not in etapas or quando < etapas[etapa]:
                        etapas[etapa] = quando
            try:
                for etapa, quando in etapas.items():
                    if registrar_etapa(db, lead, etapa, quando, "letalk"):
                        resumo["etapas_novas"] += 1
                if not ids:
                    resumo["sem_contato"] += 1
                lead.letalk_conferido_em = agora
                resumo["leads"] += 1
                db.commit()
            except SQLAlchemyError as exc:
                # Erro de banco num lead não pode parar a rodada nem prender esse lead no topo
                # da fila pra sempre: desfaz, marca como conferido e segue.
                db.rollback()
                resumo["erros"] += 1
                print(f"[letalk] erro gravando lead {lead.id}: {type(exc).__name__}: {exc}")
                lead.letalk_conferido_em = agora
                db.commit()
    except _LimiteDaRodada:
        db.rollback()  # o lead do meio fica pra próxima rodada
        resumo["parou"] = "limite de consultas da rodada"
    except letalk_client.LetalkSemAcesso as exc:
        db.rollback()
        resumo["parou"] = str(exc)
    except httpx.HTTPError as exc:
        # Letalk lenta/fora do ar: encerra a rodada sem derrubar quem chamou; o lead do meio
        # fica pra próxima (o que já foi conferido já está commitado).
        db.rollback()
        resumo["parou"] = f"erro de rede: {type(exc).__name__}"
    return resumo

def preencher_atendentes(db: Session, limite: int = 300, pausa: float = 1.0, desde: datetime | None = None) -> dict:
    """Leitura avulsa (só GET) de quem atendeu, pros leads que já têm contato na Letalk e ainda
    não têm atendente — inclusive os antigos, que a rodada normal não relê. Mais novos primeiro.
    Uma chamada por contato; rodar só com OK (usa o login de alguém na Letalk)."""
    import time

    from app import letalk_client

    resumo = {"leads": 0, "achados": 0, "consultas": 0, "parou": None}
    q = db.query(Lead).filter(Lead.letalk_client_ids.isnot(None), Lead.letalk_atendente.is_(None))
    if desde:
        q = q.filter(Lead.criado_em >= desde)

    def consultar(funcao, *args):
        if resumo["consultas"] >= limite:
            raise _LimiteDaRodada
        if resumo["consultas"]:
            time.sleep(pausa)
        resumo["consultas"] += 1
        return funcao(*args)

    try:
        for lead in q.order_by(Lead.criado_em.desc()).all():
            chats = []
            for cid in [i for i in lead.letalk_client_ids.split(",") if i]:
                chats += consultar(letalk_client.conversas, cid)
            resumo["leads"] += 1
            atendente = _atendente(chats, consultar, lead.criado_em - ETIQUETA_TOLERANCIA)
            if atendente:
                lead.letalk_atendente, lead.letalk_atendente_id, lead.letalk_atendimento_em = atendente
                resumo["achados"] += 1
                db.commit()
    except _LimiteDaRodada:
        resumo["parou"] = "limite"
    except letalk_client.LetalkSemAcesso as exc:
        db.rollback()
        resumo["parou"] = str(exc)
    except httpx.HTTPError as exc:
        db.rollback()
        resumo["parou"] = f"erro de rede: {type(exc).__name__}"
    return resumo


def processar_followize(db: Session, evento: str, payload: dict) -> Lead | None:
    """Aplica um aviso do Followize no funil. `evento`: "lead_criado" | "proposta_submetida" |
    "finalizacao". Não faz commit — quem chama decide."""
    dados = ler_aviso_followize(payload)
    agora = datetime.utcnow()

    lead = None
    if dados["followize_lead_id"]:
        lead = db.query(Lead).filter(Lead.followize_lead_id == dados["followize_lead_id"]).first()
    if not lead and dados["telefone"] and evento != "lead_criado":
        # Proposta/finalização de lead que entrou antes do webhook existir: acha pelo telefone.
        lead = db.query(Lead).filter(Lead.telefone == dados["telefone"]).order_by(Lead.criado_em.desc()).first()
    if not lead and dados["telefone"] and evento == "lead_criado":
        # Lead novo que a Letalk já tinha criado (ver processar_letalk) — adota, não duplica.
        limite = (dados["criado_em"] or agora) - _JANELA_ADOCAO
        lead = (
            db.query(Lead)
            .filter(Lead.telefone == dados["telefone"], Lead.followize_lead_id.is_(None), Lead.criado_em >= limite)
            .order_by(Lead.criado_em.desc())
            .first()
        )
        if lead:
            if lead.origem == "Letalk":
                lead.origem = None  # era provisório; vale a origem que o Followize mandar
            # Lead que veio do formulário do Meta já tem anúncio exato e origem certa: fica.
            if dados["criado_em"] and dados["criado_em"] < lead.criado_em:
                lead.criado_em = dados["criado_em"]  # a entrada de verdade é a do Followize
                lead.canal = None  # entrou pelo formulário, antes do link da Letalk
                etapa_lead = db.query(LeadEvento).filter(LeadEvento.lead_id == lead.id, LeadEvento.etapa == "lead").first()
                if etapa_lead:
                    etapa_lead.ocorrido_em = lead.criado_em

    if not lead:
        if not (dados["followize_lead_id"] or dados["telefone"]):
            return None  # sem como identificar — fica só o aviso bruto
        lead = Lead(followize_lead_id=dados["followize_lead_id"], criado_em=dados["criado_em"] or agora)
        db.add(lead)

    # Completa o que estiver faltando, sem apagar o que já sabíamos.
    for campo in ("followize_lead_id", "telefone", "nome", "email", "unidade", "origem",
                  "nome_campanha", "nome_conjunto", "nome_anuncio"):
        if dados[campo] and not getattr(lead, campo):
            setattr(lead, campo, dados[campo])
    if not lead.brand_id:
        lead.brand_id = _brand_do_time(db, lead.unidade)
    lead.atualizado_em = agora
    if lead.vinculo in (None, "pendente", "ambiguo") or (lead.vinculo == "sem_anuncio" and lead.nome_anuncio):
        vincular_anuncio(db, lead)
    db.flush()  # precisa do lead.id pras etapas

    registrar_etapa(db, lead, "lead", lead.criado_em, "followize")
    if evento == "proposta_submetida":
        registrar_etapa(db, lead, "proposta", agora, "followize")
    elif evento == "finalizacao":
        finalizacao = payload.get("finalization") or {}
        quando = _ler_data(finalizacao.get("date") or finalizacao.get("finished_at")) or agora
        if quando > agora:
            # Já vimos "data da finalização" no futuro (25/12 numa venda lançada em 28/11) —
            # é previsão de entrega, não a data da venda.
            quando = agora
        if finalizacao.get("sale_performed"):
            try:
                valor = float(finalizacao.get("amount"))
            except (TypeError, ValueError):
                valor = None
            # Valor 0 também é "sem valor": tem equipe que finaliza com R$ 0,00 e pedido 00000.
            registrar_etapa(db, lead, "venda", quando, "followize", valor=valor if valor and valor > 0 else None)
        elif finalizacao.get("sale_performed") is False:
            registrar_etapa(db, lead, "perdido", quando, "followize")
    return lead
