import threading
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from sqlalchemy import inspect, text

from app.config import AGENDADOR_LIGADO, LER_LETALK_LIGADO
from app.database import Base, SessionLocal, engine
from app.models import Notificacao, SaldoCache, SistemaEstado
from app.notas_versao import NOTAS_VERSAO
from app.paths import FROZEN, app_dir
from app.routers import (
    admin_router, arvore_router, auth_router, redes_router, dashboard_router, followize_router, funil_leads_router, historico_router, jornada_router, letalk_router,
    notificacoes_router,
)
from app.sync import DIAS_JANELA_SYNC_PADRAO, SyncEmAndamento, _sync_news, sync_all

VERSAO_ATUAL = "0.78"

Base.metadata.create_all(bind=engine)


def _migrar_colunas_novas():
    """`create_all` só cria TABELA nova — uma coluna nova em tabela já existente precisa de
    ALTER TABLE manual. Seguro rodar toda vez: só altera o que ainda não existe."""
    colunas_users = {c["name"] for c in inspect(engine).get_columns("users")}
    if "ordem_blocos" not in colunas_users:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN ordem_blocos VARCHAR"))
    if "notificacoes_lidas_ate" not in colunas_users:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN notificacoes_lidas_ate DATETIME"))

    colunas_daily = {c["name"] for c in inspect(engine).get_columns("daily_metrics")}
    if "leads_site" not in colunas_daily:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE daily_metrics ADD COLUMN leads_site INTEGER DEFAULT 0"))

    colunas_estado = {c["name"] for c in inspect(engine).get_columns("sistema_estado")}
    if "meta_leads_mes" not in colunas_estado:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE sistema_estado ADD COLUMN meta_leads_mes INTEGER"))

    colunas_brands = {c["name"] for c in inspect(engine).get_columns("brands")}
    if "orcamento_diario_real" not in colunas_brands:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE brands ADD COLUMN orcamento_diario_real FLOAT"))
    if "orcamento_atualizado_em" not in colunas_brands:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE brands ADD COLUMN orcamento_atualizado_em DATETIME"))
    if "ultimo_status_saldo" not in colunas_brands:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE brands ADD COLUMN ultimo_status_saldo VARCHAR"))
    if "ultimo_orcamento_real_zerado" not in colunas_brands:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE brands ADD COLUMN ultimo_orcamento_real_zerado BOOLEAN"))

    colunas_token_saude = {c["name"] for c in inspect(engine).get_columns("token_saude")}
    if "alertado" not in colunas_token_saude:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE token_saude ADD COLUMN alertado BOOLEAN"))

    colunas_google_cache = {c["name"] for c in inspect(engine).get_columns("google_account_cache")}
    if "saldo" not in colunas_google_cache:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE google_account_cache ADD COLUMN saldo FLOAT"))
    if "saldo_zerado_alertado" not in colunas_google_cache:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE google_account_cache ADD COLUMN saldo_zerado_alertado BOOLEAN"))

    colunas_ad_accounts = {c["name"] for c in inspect(engine).get_columns("ad_accounts")}
    if "billing_business_id" not in colunas_ad_accounts:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE ad_accounts ADD COLUMN billing_business_id VARCHAR"))
    if "billing_asset_id" not in colunas_ad_accounts:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE ad_accounts ADD COLUMN billing_asset_id VARCHAR"))
    if "billing_payment_account_id" not in colunas_ad_accounts:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE ad_accounts ADD COLUMN billing_payment_account_id VARCHAR"))

    colunas_leads = {c["name"] for c in inspect(engine).get_columns("leads")}
    if "letalk_client_ids" not in colunas_leads:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE leads ADD COLUMN letalk_client_ids VARCHAR"))
    if "letalk_conferido_em" not in colunas_leads:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE leads ADD COLUMN letalk_conferido_em DATETIME"))
    for coluna, tipo in (("meta_lead_id", "VARCHAR"), ("meta_form_id", "VARCHAR"), ("meta_bruto", "TEXT"),
                         ("letalk_atendente", "VARCHAR"), ("letalk_atendente_id", "VARCHAR"),
                         ("letalk_atendimento_em", "DATETIME"), ("canal", "VARCHAR"),
                         ("letalk_link_id", "INTEGER"), ("letalk_link_titulo", "VARCHAR")):
        if coluna not in colunas_leads:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE leads ADD COLUMN {coluna} {tipo}"))
    with engine.begin() as conn:
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_leads_meta_lead_id ON leads (meta_lead_id)"))


def _checar_nova_versao():
    """Compara a versão rodando agora com a última que o sino já avisou. Diferente = alguém
    atualizou o servidor — gera uma notificação geral (brand_id nulo, todo mundo vê) com o
    resumo dessa versão. Primeira vez que essa checagem roda no banco (sem linha em
    SistemaEstado ainda) não notifica nada — só grava a versão atual como "já avisada", senão
    todo mundo seria avisado da versão que já está instalada desde sempre."""
    db = SessionLocal()
    try:
        estado = db.query(SistemaEstado).first()
        if not estado:
            db.add(SistemaEstado(ultima_versao_notificada=VERSAO_ATUAL))
            db.commit()
            return
        if estado.ultima_versao_notificada != VERSAO_ATUAL:
            texto = NOTAS_VERSAO.get(VERSAO_ATUAL, "Nova versão do FEFO no ar — sem detalhes registrados desta vez.")
            db.add(Notificacao(tipo="versao", titulo=f"Nova versão: {VERSAO_ATUAL}", mensagem=texto))
            estado.ultima_versao_notificada = VERSAO_ATUAL
            db.commit()
    finally:
        db.close()


_migrar_colunas_novas()
_checar_nova_versao()

app = FastAPI(title="FEFO API", version=VERSAO_ATUAL)


class _GzipSoParaTexto:
    """Comprime só a API e a página (JSON e HTML, que comprimem ~9x: o /api/dashboard passa de 3,1 MB
    pra ~370 KB). Vídeo e imagem já são comprimidos — passar por gzip só gasta processador à toa."""

    def __init__(self, app):
        self.asgi_app = app
        self.gzip = GZipMiddleware(app, minimum_size=1000)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (scope["path"].startswith("/api") or scope["path"] == "/"):
            await self.gzip(scope, receive, send)
        else:
            await self.asgi_app(scope, receive, send)


app.add_middleware(_GzipSoParaTexto)

app.include_router(auth_router.router)
app.include_router(admin_router.router)
app.include_router(dashboard_router.router)
app.include_router(followize_router.router)
app.include_router(letalk_router.router)
app.include_router(funil_leads_router.router)
app.include_router(jornada_router.router)
app.include_router(arvore_router.router)
app.include_router(redes_router.router)
app.include_router(notificacoes_router.router)
app.include_router(historico_router.router)


def _rodar_sync_news_agendado():
    db = SessionLocal()
    try:
        novos = _sync_news(db)
        db.commit()
        print(f"[agendador] notícias sincronizadas — {novos} itens novos")
    finally:
        db.close()


def _rodar_sync_geral_agendado(days: int | None = None):
    db = SessionLocal()
    try:
        resultado = sync_all(db, **({"days": days} if days else {}))
        print(f"[agendador] sincronização geral (Meta/Google/Instagram/funil) concluída — {resultado}")
    except SyncEmAndamento:
        print("[agendador] sincronização geral pulada — já havia uma sincronização em andamento")
    except Exception as exc:
        # Nunca deixa um erro de sincronização (ex.: limite de taxa da API do Meta)
        # derrubar o servidor inteiro — só registra e segue.
        print(f"[agendador] falha na sincronização geral: {exc}")
    finally:
        db.close()


# Última rodada da Letalk que terminou sem erro — só pra decidir o alerta de "Letalk parada"
# (ver notificacoes.gerar_alerta_letalk). Começa em "agora" ao abrir o FEFO.
_letalk_ultima_rodada_ok = datetime.utcnow()


def _rodar_etiquetas_letalk_agendado():
    global _letalk_ultima_rodada_ok
    from app import funil_leads

    db = SessionLocal()
    try:
        from app import letalk_links

        print(f"[agendador] links da Letalk — {letalk_links.importar_entradas(db)}")
    except Exception as exc:
        db.rollback()
        print(f"[agendador] falha lendo os links da Letalk: {exc}")
    try:
        resumo = funil_leads.ler_etiquetas_letalk(db)
        print(f"[agendador] etiquetas da Letalk — {resumo}")
        if resumo.get("parou") in (None, "limite de consultas da rodada"):
            _letalk_ultima_rodada_ok = datetime.utcnow()
    except Exception as exc:
        db.rollback()
        print(f"[agendador] falha lendo etiquetas da Letalk: {exc}")
        resumo = {"parou": f"erro de rede: {type(exc).__name__}"}
    try:
        from app import notificacoes

        if notificacoes.gerar_alerta_letalk(db, resumo, _letalk_ultima_rodada_ok):
            db.commit()
    except Exception as exc:
        db.rollback()
        print(f"[agendador] falha gerando alerta da Letalk: {exc}")
    finally:
        db.close()


def _rodar_leads_meta_agendado():
    from app import meta_leads

    db = SessionLocal()
    try:
        print(f"[agendador] leads do Meta — {meta_leads.ler_leads_meta(db)}")
    except Exception as exc:
        db.rollback()
        print(f"[agendador] falha lendo leads do Meta: {exc}")
    finally:
        db.close()


def _sync_atrasada_ao_ligar():
    # Se o servidor estava desligado às 06h (ex.: PC desligado de madrugada), roda a
    # sincronização geral assim que ele voltar, em vez de esperar o próximo dia.
    db = SessionLocal()
    try:
        ultimo = db.query(SaldoCache).order_by(SaldoCache.atualizado_em.desc()).first()
        agora = datetime.utcnow()
        dias_parado = (agora - ultimo.atualizado_em).days if (ultimo and ultimo.atualizado_em) else None
        se_esta_velho = dias_parado is None or (agora - ultimo.atualizado_em) > timedelta(hours=20)
    finally:
        db.close()
    if se_esta_velho:
        # A sincronização normal só pede DIAS_JANELA_SYNC_PADRAO dias ao Meta (ver sync.py) —
        # o suficiente quando ela roda em dia. Depois de um servidor desligado por mais tempo
        # que isso, uma janela maior evita deixar dias sem dado nenhum no meio do buraco.
        janela = max(DIAS_JANELA_SYNC_PADRAO, (dias_parado or 0) + 2) if dias_parado else None
        print(f"[agendador] última sincronização tem mais de 20h — sincronizando agora (janela: {janela or 'padrão'} dias)")
        _rodar_sync_geral_agendado(days=janela)


# Vigia: o PC dormindo/desligado às 06h fazia a sincronização do dia simplesmente não acontecer
# (o agendador descarta o horário perdido). A cada 30 min confere se o último dado tem mais de
# 20h e, se tiver, sincroniza — no máximo uma tentativa a cada 2h, pra não martelar o Meta se
# a falha for de token.
_vigia_ultima_tentativa: datetime | None = None


def _vigia_sync():
    global _vigia_ultima_tentativa
    agora = datetime.utcnow()
    if _vigia_ultima_tentativa and agora - _vigia_ultima_tentativa < timedelta(hours=2):
        return
    _vigia_ultima_tentativa = agora
    _sync_atrasada_ao_ligar()


def _rodar_backup_agendado():
    from app import backup

    try:
        feito = backup.fazer_backup()
        if feito:
            print(f"[agendador] backup do banco salvo em {feito}")
    except Exception as exc:
        print(f"[agendador] falha no backup do banco: {exc}")


# Sincronização geral (Meta Ads, Google Ads, Instagram, funil, notícias): roda sozinha
# às 06h todo dia, além de rodar quando alguém clica em "Atualizar dados" no dashboard.
# Notícias também rodam de novo às 15h pra pegar matérias publicadas ao longo do dia.
# misfire_grace_time: se o PC estava dormindo na hora marcada, roda assim que acordar (até 6h
# depois) em vez de pular; coalesce junta várias perdidas numa só; max_instances evita a mesma
# tarefa rodando duas vezes ao mesmo tempo.
scheduler = BackgroundScheduler(job_defaults={"misfire_grace_time": 6 * 3600, "coalesce": True, "max_instances": 1})
if AGENDADOR_LIGADO:
    scheduler.add_job(_rodar_sync_geral_agendado, CronTrigger(hour=6, minute=0))
    scheduler.add_job(_rodar_sync_news_agendado, CronTrigger(hour=15, minute=0))
    # Etiquetas da Letalk lidas lead a lead (ver funil_leads.ler_etiquetas_letalk): 5 rodadas no
    # horário comercial, cada uma com limite de consultas. Sem LETALK_SESSION_TOKEN não faz nada.
    if LER_LETALK_LIGADO:
        scheduler.add_job(_rodar_etiquetas_letalk_agendado, CronTrigger(hour="8-20/3", minute=30))
    # Leads dos formulários do Meta de hora em hora, das 7h às 23h (só lê formulário que mudou).
    scheduler.add_job(_rodar_leads_meta_agendado, CronTrigger(hour="7-23", minute=10))
    scheduler.add_job(_vigia_sync, CronTrigger(minute="*/30"))
    scheduler.add_job(_rodar_backup_agendado, CronTrigger(hour="*", minute=45))  # 1 cópia por dia
    scheduler.start()

    # Roda em thread separada — uma sincronização de 20+ contas pode levar minutos e não pode
    # travar o servidor de responder requisições enquanto isso (já aconteceu: o servidor ficava
    # mudo até a sincronização inteira terminar).
    threading.Thread(target=_sync_atrasada_ao_ligar, daemon=True).start()
    threading.Thread(target=_rodar_backup_agendado, daemon=True).start()
else:
    print("[agendador] desligado (FEFO_AGENDADOR=0) — esta cópia só mostra o que já está no banco")

# Empacotado (.exe), media/ e frontend/ moram do lado do executável; rodando do código,
# continuam onde sempre estiveram (backend/media e a raiz do repo), sem mudar nada pra quem já
# usa o projeto do jeito de sempre.
MEDIA_DIR = (app_dir() / "media") if FROZEN else (app_dir() / "backend" / "media")
MEDIA_DIR.mkdir(exist_ok=True)
app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

FRONTEND_DIR = app_dir() / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def index():
        # Sem isto, o navegador pode decidir sozinho (por heurística, sem perguntar ao
        # servidor) que uma cópia antiga do index.html ainda está "fresca" e nem tenta
        # recarregar — quem mexe no frontend recarrega a página, vê o mesmo JS de antes, e
        # acha que a mudança não entrou. "no-cache" força revalidar (ETag) a cada carga; como
        # o navegador já manda o ETag de volta, isso não baixa o arquivo de novo à toa.
        return FileResponse(str(FRONTEND_DIR / "index.html"), headers={"Cache-Control": "no-cache"})
