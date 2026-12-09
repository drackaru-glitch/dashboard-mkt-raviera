"""Leads que entram pelos links rastreáveis da Letalk (Bio Instagram, Meta Ads WhatsApp,
Google Meu Negócio, MidiaMax...). Só leitura na Letalk (GET).

Quem só clicou no link não conta: vira lead quem MANDOU MENSAGEM (a interação ganha clientId).
Regras combinadas com o Felipe em 04/12/2026:
  - mesmo contato (ou mesmo telefone) na mesma marca em até 30 dias = o mesmo lead, só liga a
    conversa; depois disso é lead novo;
  - histórico desde 01/11/2026;
  - o canal fica no lead (Lead.canal) pra tela filtrar: Formulário / WhatsApp de anúncio /
    Bio Instagram / Outros.
As etiquetas e o atendente desses leads chegam pela rodada normal (funil_leads.ler_etiquetas_letalk).
"""

import time
import unicodedata
from datetime import datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from app import letalk_client
from app.models import Brand, Lead, LetalkLink

DESDE_PADRAO = datetime(2026, 11, 1, 4, 0)  # 01/11/2026 00:00 em Cuiabá
JANELA_MESMO_LEAD = timedelta(days=30)
# A interação existe desde o clique; o clientId só aparece quando a pessoa manda mensagem, que
# pode ser depois da rodada. Cada rodada relê esta folga pra trás (o que já virou lead é pulado).
FOLGA_RELEITURA = timedelta(days=2)
POR_PAGINA = 200

CANAIS = {
    "formulario": "Formulário",
    "whatsapp_anuncio": "WhatsApp de anúncio",
    "bio_instagram": "Bio Instagram",
    "outros": "Outros",
}

# Marca de cada link (id na Letalk -> nome da marca no FEFO). Conferido com o Felipe em
# 04/12/2026. None = ainda sem marca definida. Link novo que não está aqui tenta pelo nome.
MARCA_DO_LINK = {
    546: "Raviera Nissan Campo Grande", 531: "Raviera Seminovos", 506: "BMW Motorrad",
    505: "Motorrad Dourados", 502: "Ram Rondônia", 501: "Raviera BYD Acre", 500: "Jeep Porto Velho",
    499: "BMW Auto Campo Grande", 498: "Raviera Nissan Campo Grande", 497: "Hyundai CG",
    496: "Xapuri Motors Toyota", 495: "Jeep Ji-Parana", 494: "Jeep Vilhena", 493: "Acrediesel",
    492: "Toyota CZS", 491: "Raviera Nissan Dourados", 490: "Denza Campo Grande", 489: "Jeep Rio Branco",
    488: "Hyundai Rio Branco", 487: "BMW Auto Dourados", 486: "Raviera Seminovos",
    485: "Raviera BYD Dourados", 476: "Raviera BYD Campo Grande",
    475: "BMW Motorrad", 474: "BMW Auto Campo Grande", 473: "Hyundai CG", 472: "Raviera Nissan Campo Grande",
    471: "Raviera BYD Acre", 470: "Acrediesel", 469: "Xapuri Motors Toyota", 468: "Jeep Ji-Parana",
    467: "Jeep Porto Velho", 466: "Jeep Vilhena", 465: "BMW Auto Dourados", 464: "Raviera Nissan Dourados",
    463: "Raviera Seminovos", 462: "Hyundai Rio Branco", 461: "Toyota CZS", 460: "Raviera BYD Dourados",
    459: "Jeep Rio Branco", 458: "Denza Campo Grande", 457: "Raviera BYD Campo Grande",
}


def _sem_acento(s: str | None) -> str:
    s = unicodedata.normalize("NFD", s or "")
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").lower().replace("-", " ").split())


def canal_do_link(titulo: str) -> str:
    t = _sem_acento(titulo)
    if t.startswith("bio instagram"):
        return "bio_instagram"
    if t.startswith("meta ads"):
        return "whatsapp_anuncio"
    return "outros"


def origem_do_canal(canal: str, titulo: str) -> str:
    """Texto de origem (a tela tira a rede daqui, ver funil_leads_router.plataforma)."""
    if canal == "bio_instagram":
        return "Instagram (bio)"
    if canal == "whatsapp_anuncio":
        return "WhatsApp (anúncio do Meta)"
    t = _sem_acento(titulo)
    if "google" in t:
        return "Google Meu Negócio (WhatsApp)"
    return f"Link da Letalk: {titulo}"


def _marca_pelo_nome(titulo: str, marcas: dict[str, int]) -> int | None:
    """Link que não está em MARCA_DO_LINK: a marca cujo nome (sem "Raviera") aparece no título."""
    t = _sem_acento(titulo)
    achadas = [bid for nome, bid in marcas.items() if _sem_acento(nome).replace("raviera ", "") in t]
    return achadas[0] if len(achadas) == 1 else None


def _data(valor) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _telefone_e_nome(cliente: dict) -> tuple[str | None, str | None]:
    from app.funil_leads import normalizar_telefone

    for c in cliente.get("contacts") or []:
        tel = normalizar_telefone((c.get("data") or {}).get("phone"))
        if tel:
            return tel, cliente.get("name") or cliente.get("nickname")
    return None, cliente.get("name") or cliente.get("nickname")


class _Limite(Exception):
    pass


def importar_entradas(db: Session, limite: int = 150, pausa: float = 1.0) -> dict:
    """Uma rodada: lê as interações novas de cada link e cria/liga os leads. Faz commit a cada
    entrada. `limite` = máximo de consultas à Letalk nesta rodada (o resto fica pra próxima)."""
    from app.funil_leads import registrar_etapa

    resumo = {"links": 0, "entradas": 0, "leads_novos": 0, "ligados": 0, "ja_tinha": 0, "consultas": 0,
              "sem_marca": 0, "parou": None}
    if not letalk_client.disponivel():
        resumo["parou"] = "sem LETALK_SESSION_TOKEN"
        return resumo

    def get(caminho, params=None):
        if resumo["consultas"] >= limite:
            raise _Limite
        if resumo["consultas"]:
            time.sleep(pausa)
        resumo["consultas"] += 1
        return letalk_client._get(caminho, params)

    marcas = {b.nome: b.id for b in db.query(Brand).all()}
    agora = datetime.utcnow()
    try:
        links = get("/trackable-links", {"rowsPerPage": 200, "page": 0}).get("trackablelinks") or []
        for ln in links:
            link = db.get(LetalkLink, ln["id"])
            if not link:
                nome = MARCA_DO_LINK.get(ln["id"], "?")
                brand_id = marcas.get(nome) if nome not in (None, "?") else (
                    None if nome is None else _marca_pelo_nome(ln["title"], marcas))
                link = LetalkLink(id=ln["id"], titulo=ln["title"], canal=canal_do_link(ln["title"]),
                                  brand_id=brand_id, lido_ate=None)
                db.add(link)
                db.commit()
            resumo["links"] += 1
            if ln.get("status") not in (None, "active") and link.lido_ate:
                continue
            corte = (link.lido_ate - FOLGA_RELEITURA) if link.lido_ate else DESDE_PADRAO

            # Interações vêm da mais nova pra mais antiga: junta até o corte e processa em ordem.
            novas, pagina = [], 0
            while True:
                its = get(f"/trackable-links/{ln['id']}/interactions",
                          {"rowsPerPage": POR_PAGINA, "page": pagina}).get("trackableLinkInteractions") or []
                for it in its:
                    clique = _data(it.get("clickedAt"))
                    if clique and clique >= corte:
                        novas.append((clique, it))
                if not its or len(its) < POR_PAGINA or (_data(its[-1].get("clickedAt")) or corte) < corte:
                    break
                pagina += 1
            novas.sort(key=lambda x: x[0])

            for clique, it in novas:
                cid = it.get("clientId")
                if cid:
                    _processar(db, get, link, str(cid), _data(it.get("sentMessageAt")) or clique, resumo,
                               registrar_etapa)
                if not link.lido_ate or clique > link.lido_ate:
                    link.lido_ate = clique
                link.atualizado_em = agora
                db.commit()
    except _Limite:
        db.rollback()
        resumo["parou"] = "limite de consultas da rodada"
    except letalk_client.LetalkSemAcesso as exc:
        db.rollback()
        resumo["parou"] = str(exc)
    except httpx.HTTPError as exc:
        db.rollback()
        resumo["parou"] = f"erro de rede: {type(exc).__name__}"
    return resumo


def _processar(db: Session, get, link: LetalkLink, cid: str, entrada: datetime, resumo: dict, registrar_etapa):
    resumo["entradas"] += 1
    janela = (entrada - JANELA_MESMO_LEAD, entrada + timedelta(days=1))

    def recentes(q):
        q = q.filter(Lead.criado_em >= janela[0], Lead.criado_em <= janela[1])
        if link.brand_id:
            q = q.filter(Lead.brand_id == link.brand_id)
        return q.order_by(Lead.criado_em.desc())

    # 1) o mesmo contato da Letalk já é lead desta marca nos últimos 30 dias
    for l in recentes(db.query(Lead).filter(Lead.letalk_client_ids.isnot(None))):
        if cid in (l.letalk_client_ids or "").split(","):
            resumo["ja_tinha"] += 1
            return

    # 2) mesmo telefone (veio por formulário, ou o mesmo número em outro contato)
    contato = get(f"/clients/{cid}").get("client") or {}
    telefone, nome = _telefone_e_nome(contato)
    if telefone:
        lead = recentes(db.query(Lead).filter(Lead.telefone == telefone)).first()
        if lead:
            ids = [i for i in (lead.letalk_client_ids or "").split(",") if i]
            if cid not in ids:
                lead.letalk_client_ids = ",".join(ids + [cid])
                lead.letalk_conferido_em = None  # relê as etiquetas com o contato novo
            resumo["ligados"] += 1
            return

    # 3) lead novo
    if not link.brand_id:
        resumo["sem_marca"] += 1
    lead = Lead(telefone=telefone, nome=nome, brand_id=link.brand_id, origem=origem_do_canal(link.canal, link.titulo),
                canal=link.canal, letalk_link_id=link.id, letalk_link_titulo=link.titulo,
                letalk_client_ids=cid, criado_em=entrada, atualizado_em=datetime.utcnow(), vinculo="sem_anuncio")
    db.add(lead)
    db.flush()
    registrar_etapa(db, lead, "lead", entrada, "letalk")
    resumo["leads_novos"] += 1
