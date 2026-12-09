import os

from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-secret-troque-em-producao")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 12

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./raviera.db")

META_ACCESS_TOKEN = os.environ.get("META_ACCESS_TOKEN", "").strip()
META_API_VERSION = "v21.0"
META_DEMO_MODE = META_ACCESS_TOKEN == ""

# Token pessoal (de usuário, não de usuário do sistema) usado só para as contas Jeep da
# Acrediesel — elas pertencem ao portfólio empresarial "DDM Stellantis" (de fora do grupo
# Raviera), que só concedeu acesso individual ao Felipe como pessoa, nunca ao usuário do
# sistema FEFO Integração. Expira a cada ~60 dias (limite do Meta pra token de usuário) e
# precisa ser renovado manualmente quando isso acontecer.
META_ACCESS_TOKEN_PESSOAL = os.environ.get("META_ACCESS_TOKEN_PESSOAL", "").strip()
CONTAS_TOKEN_PESSOAL = {
    "act_1524618444585103",  # Jeep Vilhena
    "act_325615852349556",  # Jeep Porto Velho
    "act_1509957959383806",  # Jeep Ji-Parana
    "act_1104077297007171",  # Jeep Rio Branco
    "act_1356424569467914",  # Denza Campo Grande (token do sistema não tem acesso)
}

# Tokens do Instagram ficam por conta (app.models.InstagramAccount.access_token), não aqui —
# cada portfólio/Business Manager tem o seu.

# Quais marcas têm os comentários de rede social coletados, pelo analista responsável
# (campo Brand.analista). Coletar as 23 marcas custaria tempo de sincronização que hoje não
# tem retorno: a aba nasceu pro Felipe parar de abrir conta por conta. Conjunto vazio = todas.
ANALISTAS_REDES_SOCIAIS = {"Felipe"}

# Por quantos dias guardamos comentário coletado. Passado isso vira histórico morto: a aba é
# de atendimento (o que chegou e não foi respondido), não de arquivo.
REDES_SOCIAIS_DIAS_RETENCAO = 90

# Por quantos dias um comentário pendente continua sendo reconferido a cada sincronização
# (pra ver se alguém respondeu). É o que impede o custo da coleta de crescer sem parar junto
# com o histórico: pendência de mais de três semanas não vira atendimento, vira arquivo.
REDES_SOCIAIS_DIAS_RECONFERIR = 21

GOOGLE_ADS_CLIENT_ID = os.environ.get("GOOGLE_ADS_CLIENT_ID", "").strip()
GOOGLE_ADS_CLIENT_SECRET = os.environ.get("GOOGLE_ADS_CLIENT_SECRET", "").strip()
GOOGLE_ADS_DEVELOPER_TOKEN = os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN", "").strip()
GOOGLE_ADS_REFRESH_TOKEN = os.environ.get("GOOGLE_ADS_REFRESH_TOKEN", "").strip()
GOOGLE_ADS_LOGIN_CUSTOMER_ID = os.environ.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").strip()
GOOGLE_ADS_API_VERSION = "v23"
GOOGLE_ADS_DEMO_MODE = GOOGLE_ADS_REFRESH_TOKEN == ""

# Funil de vendas (Proposta/Venda viriam do NBS — integração descartada, sem nenhuma API
# disponível). Agora migrando para o Followize/Dealer Space via webhook. Sem eventos reais
# recebidos ainda, então continua em modo demo até o primeiro webhook chegar.
NBS_DEMO_MODE = True

# Token que protege os webhooks do Followize/Dealer Space — a URL cadastrada lá dentro do
# painel deles precisa incluir "?token=" com esse valor, já que eles não assinam as requisições.
FOLLOWIZE_WEBHOOK_TOKEN = os.environ.get("FOLLOWIZE_WEBHOOK_TOKEN", "").strip()

# Mesma ideia, pro bloco de "Enviar Webhook" configurado no bot da Letalk — a documentação
# deles confirma que não mandam token nem cabeçalho nenhum, só o corpo em JSON.
LETALK_WEBHOOK_TOKEN = os.environ.get("LETALK_WEBHOOK_TOKEN", "").strip()

# Leitura das etiquetas da Letalk direto da API interna do painel (a mesma que a tela usa), sem
# mexer nos bots da empresa. A Letalk não tem chave de API oficial: o acesso é o cookie de
# sessão "x-account-auth-token" de um usuário logado. PROVISÓRIO: hoje é a sessão da Karol,
# até existir um usuário só do FEFO. Vazio = leitura desligada. O FEFO só faz GET (nunca grava
# nada na Letalk) e com limite de consultas por rodada, pra não pesar na conta de ninguém.
LETALK_SESSION_TOKEN = os.environ.get("LETALK_SESSION_TOKEN", "").strip()

# Token de USUÁRIO do Felipe (app Integração Dashboard Raviera) com leads_retrieval: o único que
# enxerga as 26 páginas, espalhadas em 10 empresas — o usuário do sistema só vê as 5 da empresa
# BMW/Consórcio. Não expira, mas o acesso aos dados vence a cada ~90 dias (28/02/2027 no token
# de 30/11/2026): renovar no Explorador da Graph API + Depurador ("Estender token").
META_LEADS_TOKEN = os.environ.get("META_LEADS_TOKEN", "").strip()
# API de Conversões (ver app.conversoes_meta): devolve as etapas do funil ao Meta, no conjunto de
# dados "FEFO – CRM" (criado pelo Felipe em 09/12/2026 na empresa Raviera BMW/Consórcio; o
# usuário do sistema FEFO Integração tem acesso total). Modo: "desligado" (padrão), "teste" (só
# aparece na aba Testar eventos, com META_CAPI_TEST_CODE, sem efeito nas campanhas) ou "ligado".
META_CAPI_DATASET_ID = os.environ.get("META_CAPI_DATASET_ID", "1820284129243316").strip()
META_CAPI_MODO = os.environ.get("META_CAPI_MODO", "desligado").strip().lower()
META_CAPI_TEST_CODE = os.environ.get("META_CAPI_TEST_CODE", "").strip()
# As 4 contas da Jeep são da empresa DDM Stellantis, que não aceitou (nem tem como, do lado do
# FEFO) o compartilhamento do FEFO – CRM. Por isso as Jeep têm um conjunto próprio, "FEFO – CRM
# Jeep", criado pelo Felipe em 09/12/2026 na Raviera Jeep/Ram e ligado às 4 contas; o envio usa o
# token pessoal (META_ACCESS_TOKEN_PESSOAL), o único que enxerga essa empresa.
META_CAPI_DATASET_JEEP = os.environ.get("META_CAPI_DATASET_JEEP", "1099348709730575").strip()
LETALK_API_URL = "https://inbox-api.appdot.letalk.com.br"
LETALK_MAX_CONSULTAS_POR_RODADA = 300
LETALK_PAUSA_ENTRE_CONSULTAS = 1.0  # segundos

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@raviera.local")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "troque-esta-senha")

# Agendamentos automáticos (sincronização, leads do Meta, Letalk, backup). "0" desliga TODOS —
# pra uma cópia do FEFO que só consulta o banco e não pode bater nas APIs em dobro.
# FEFO_LER_LETALK="0" desliga só a leitura da Letalk (sessão de uma pessoa; não pode rodar em
# duas máquinas ao mesmo tempo).
AGENDADOR_LIGADO = os.environ.get("FEFO_AGENDADOR", "1") != "0"
LER_LETALK_LIGADO = os.environ.get("FEFO_LER_LETALK", "1") != "0"
