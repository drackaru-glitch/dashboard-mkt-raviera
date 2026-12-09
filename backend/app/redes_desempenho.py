"""Aba Redes Sociais: o Instagram medido como campanha (esquema de 08/12/2026).

Investimento = gasto dos conjuntos de "Visitas ao perfil" (ConjuntoMeta); visitas, novos
seguidores e quem deixou de seguir vêm dos Insights da conta (InstagramInsightDiario); leads,
simulação, test drive e venda são os leads da Letalk que entraram pela bio do Instagram.

Coleta: roda junto da sincronização. Os Insights só entregam esses números somados no intervalo
pedido, então cada dia é uma consulta — por isso o que já foi lido fica guardado, cada rodada lê
no máximo DIAS_POR_RODADA dias por conta (os mais novos primeiro) e os últimos dias são relidos
a cada RELER_RECENTES_A_CADA, porque o Meta ainda ajusta os números por uns dias.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app import instagram_client, meta_client
from app.models import AdAccount, ConjuntoMeta, InstagramAccount, InstagramInsightDiario

JANELA_DIAS = 35              # até onde a sincronização normal olha pra trás
DIAS_POR_RODADA = 6           # dias novos por conta por sincronização (2 consultas cada)
DIAS_RECENTES = 3             # últimos dias que ainda mudam no Meta
RELER_RECENTES_A_CADA = timedelta(hours=6)
RELER_CONJUNTOS_A_CADA = timedelta(hours=12)

# Conjunto conta como "Visitas ao perfil" por qualquer um dos dois sinais.
OTIMIZACAO_VISITA = {"PROFILE_VISIT"}
DESTINO_VISITA = {"INSTAGRAM_PROFILE", "INSTAGRAM_PROFILE_AND_FACEBOOK_PAGE"}


def eh_visita_perfil(conjunto: ConjuntoMeta | None) -> bool:
    return bool(conjunto) and (conjunto.otimizacao in OTIMIZACAO_VISITA or conjunto.destino in DESTINO_VISITA)


def atualizar_conjuntos(db: Session, forcar: bool = False) -> int:
    """Otimização/destino de todos os conjuntos de todas as contas (1 chamada por conta)."""
    ultima = db.query(ConjuntoMeta.atualizado_em).order_by(ConjuntoMeta.atualizado_em.desc()).first()
    if not forcar and ultima and datetime.utcnow() - ultima[0] < RELER_CONJUNTOS_A_CADA:
        return 0
    existentes = {c.adset_id: c for c in db.query(ConjuntoMeta).all()}
    total = 0
    for conta in db.query(AdAccount).all():
        try:
            conjuntos = meta_client.get_conjuntos_objetivo(conta.meta_account_id)
        except Exception as exc:  # uma conta com problema não derruba as outras
            print(f"[redes] conjuntos de {conta.nome}: {exc}")
            continue
        for c in conjuntos:
            alvo = existentes.get(c["adset_id"])
            if not alvo:
                alvo = ConjuntoMeta(adset_id=c["adset_id"])
                db.add(alvo)
                existentes[c["adset_id"]] = alvo
            alvo.meta_account_id = conta.meta_account_id
            alvo.otimizacao = c["otimizacao"]
            alvo.destino = c["destino"]
            alvo.atualizado_em = datetime.utcnow()
            total += 1
    return total


def _dias_a_ler(guardados: dict[date, InstagramInsightDiario], inicio: date, fim: date, por_conta: int) -> list[date]:
    agora = datetime.utcnow()
    saida = []
    d = fim
    while d >= inicio and len(saida) < por_conta:
        g = guardados.get(d)
        recente = d >= fim - timedelta(days=DIAS_RECENTES - 1)
        if not g or (recente and agora - (g.atualizado_em or datetime.min) >= RELER_RECENTES_A_CADA):
            saida.append(d)
        d -= timedelta(days=1)
    return saida


def _buscar(conta_id: int, ig_id: str, token: str, dias: list[date]) -> tuple[int, list[tuple[date, dict]], str | None]:
    lidos = []
    for d in dias:
        try:
            lidos.append((d, instagram_client.get_insights_do_dia(ig_id, token, d)))
        except Exception as exc:
            return conta_id, lidos, str(exc)[:200]
    return conta_id, lidos, None


def coletar_insights(db: Session, janela_dias: int = JANELA_DIAS, por_conta: int = DIAS_POR_RODADA) -> dict:
    """Lê os dias que faltam (e relê os recentes) de cada conta do Instagram com token."""
    fim = date.today()
    inicio = fim - timedelta(days=janela_dias - 1)
    contas = db.query(InstagramAccount).filter(InstagramAccount.access_token.isnot(None)).all()
    guardados: dict[int, dict[date, InstagramInsightDiario]] = {c.id: {} for c in contas}
    for g in db.query(InstagramInsightDiario).filter(InstagramInsightDiario.data >= inicio):
        if g.instagram_account_id in guardados:
            guardados[g.instagram_account_id][g.data] = g

    resumo = {"contas": 0, "dias": 0, "erros": []}
    tarefas = {c.id: _dias_a_ler(guardados[c.id], inicio, fim, por_conta) for c in contas}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futuros = [ex.submit(_buscar, c.id, c.instagram_business_id, c.access_token, tarefas[c.id])
                   for c in contas if tarefas[c.id]]
        for f in as_completed(futuros):
            conta_id, lidos, erro = f.result()
            if erro:
                resumo["erros"].append(f"{conta_id}: {erro}")
            for d, v in lidos:
                alvo = guardados[conta_id].get(d)
                if not alvo:
                    alvo = InstagramInsightDiario(instagram_account_id=conta_id, data=d)
                    db.add(alvo)
                    guardados[conta_id][d] = alvo
                alvo.novos, alvo.perdas, alvo.visitas_perfil = v["novos"], v["perdas"], v["visitas_perfil"]
                alvo.atualizado_em = datetime.utcnow()
                resumo["dias"] += 1
            resumo["contas"] += 1
    return resumo


def coletar(db: Session) -> dict:
    """Chamado pela sincronização. Faz commit no fim; erro numa parte não impede a outra."""
    saida = {}
    try:
        saida["conjuntos"] = atualizar_conjuntos(db)
        db.commit()
    except Exception as exc:
        db.rollback()
        saida["conjuntos_erro"] = str(exc)[:200]
    try:
        saida["insights"] = coletar_insights(db)
        db.commit()
    except Exception as exc:
        db.rollback()
        saida["insights_erro"] = str(exc)[:200]
    return saida
