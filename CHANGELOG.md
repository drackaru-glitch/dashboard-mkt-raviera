# Changelog — FEFO

Registro de versões do projeto. Uma versão nova é criada a cada conjunto de alterações relevantes, ou ao final de cada dia de trabalho.

---

## 0.79 — 2026-12-09

### Venda conta no mês em que fechou
- Pedido do Felipe: o lead fica no mês em que entrou; a venda conta no mês em que FECHOU (`LeadEvento.ocorrido_em`), mesmo de lead de outro mês. Simulação e test drive seguem pela safra.
- Novo `funil_leads_router.vendas_de_outra_safra()` (vendas fechadas no período de leads que entraram fora dele), usado no Funil (`_montar` agora devolve também `contadas`: as etapas que cada lead soma no período), na Jornada (marcas e atendentes), na Árvore e em Redes Sociais (venda no dia em que fechou).
- Conferido no banco: Funil, Jornada e Árvore batem (nov 18 vendas, dez 6, fiscal 26/11–26/12 13), também por canal; Redes Sociais = Funil filtrado por Bio Instagram (nov 3, dez 4).
- Textos das telas que falavam em "safra" atualizados; cartão Vendas de Redes Sociais diz "fechadas no período" (antes "tag de venda na Letalk").

### Vendas de dezembro do Followize (lançamento manual)
- Lidas da API do painel (`api.followize.com.br/leads?status=sale_performed`, só leitura, sessão do Felipe): 29 "Venda finalizada" em dezembro até 09/12; 6 são de leads do FEFO e foram gravadas com fonte `followize` e a data de `last_interaction_at`. Backup antes: `backend/backups/raviera-antes-vendas-followize-dez.db`.
- O token do painel vence em 24h; leitura automática depende de chave de API do Followize (pendente).

---

## 0.78 — 2026-12-09

- API de Conversões com dois destinos (`conversoes_meta.destinos()`): "FEFO – CRM" (1820284129243316, token do sistema) pra todas as marcas menos as Jeep, e "FEFO – CRM Jeep" (`META_CAPI_DATASET_JEEP` = 1099348709730575, empresa Raviera Jeep/Ram, `META_ACCESS_TOKEN_PESSOAL`) pras 4 Jeep, cujas contas são da DDM Stellantis e não puderam ser ligadas ao primeiro conjunto.
- `conversao_meta_envio.modo` do destino Jeep é gravado como `ligado:jeep`; o principal segue `ligado`. Erro num destino não para o outro.
- Primeiro envio do conjunto Jeep: 118 eventos (115 Lead, 3 Simulacao), sem erro.

---

## 0.77 — 2026-12-09

### API de Conversões (etapas do funil de volta ao Meta)
- Novo `app/conversoes_meta.py`: manda Lead, Simulacao, Test Drive e Venda (com valor, quando houver) dos leads de formulário (`meta_lead_id`) ao conjunto "FEFO – CRM" (1820284129243316, empresa Raviera BMW/Consórcio), com `action_source=system_generated`, `event_source=crm`, `lead_event_source=FEFO`, `lead_id` e telefone/e-mail em SHA-256. `event_id = fefo-<id do LeadEvento>`.
- Só etapas com menos de 7 dias (limite do Meta). Lotes de 500; erro num lote para a rodada.
- Nova tabela `conversao_meta_envio` (uma linha por etapa e modo; teste não conta como enviado de verdade).
- Chamado pela sincronização. `META_CAPI_MODO` = `desligado` (padrão) | `teste` (precisa de `META_CAPI_TEST_CODE`) | `ligado`.
- Teste em 09/12 com o código do Gerenciador de Eventos: 36 eventos (14 simulações, 2 test drives, 20 leads) aceitos pelo Meta.

---

## 0.76 — 2026-12-09

- Coleta de comentários do Instagram (`_sync_social`) desligada em `sync_all`, a pedido do Felipe: a tela saiu na 0.75. A função continua no código; `comentarios_novos` fica 0 no resumo da sincronização.
- Link da Letalk 474 ("Bio Instagram Raviera Motors Campo Grande") confirmado como BMW Auto Campo Grande (já estava assim no banco e em `MARCA_DO_LINK`).

---

## 0.75 — 2026-12-08

### Aba Redes Sociais refeita (esquema "Desempenho de Campanha e Funil")
- Substitui a aba de comentários. Cartões: investimento (conjuntos de "Visitas ao perfil"), visitas ao perfil, leads da bio do Instagram (Letalk), CPL, simulação, test drive, vendas, custo por venda; seguidores novos, que deixaram de seguir, líquidos, custo por seguidor e total. Funil só pra quem tem `ver_funil`.
- Gráficos: seguidores totais (3 ou 6 meses, reconstruído do total de hoje pelo saldo diário), novos × perdas por dia, e painéis empilhados de investimento, seguidores líquidos e custo por seguidor (sem eixo duplo). Tabela por marca.
- Novo `GET /api/redes-sociais/desempenho` (`routers/redes_router.py`).
- Novas tabelas `instagram_insight_diario` (novos, perdas, visitas por conta/dia; `follows_and_unfollows` com breakdown `follow_type` e `profile_views`, `metric_type=total_value`, uma consulta por dia) e `conjuntos_meta` (otimização/destino de cada conjunto; visita ao perfil = `PROFILE_VISIT` ou destino `INSTAGRAM_PROFILE`).
- Coleta em `app/redes_desempenho.py`, chamada pela sincronização: conjuntos a cada 12h; insights até 6 dias novos por conta por rodada, últimos 3 dias relidos a cada 6h. Histórico inicial de 180 dias carregado à parte.
- Lucro bruto/líquido fica pra depois (não há margem no FEFO).

---

## 0.74 — 2026-12-08

### Leitura de etiquetas da Letalk: mais novos primeiro
- `ler_etiquetas_letalk`: na fila da rodada, os leads nunca lidos vêm dos mais novos pros mais antigos (antes era o contrário, e um acúmulo de leads antigos atrasou a leitura de dezembro). Releituras continuam pela leitura mais antiga.
- Atendentes preenchidos desde 01/11 pelas mensagens das conversas (2.847 de 6.248 leads; todas as simulações e test drives).

---

## 0.73 — 2026-12-07

### Árvore de Leads no estilo do painel
- Cartões de resumo do período (Leads, Simulação, Test drive, Venda, Custo por lead) com `neon-top`, ícone na cor de acento e barra de conversão.
- Quadrados da árvore no mesmo formato dos cards (`neon-top`, ícone, rótulo do nível em caixa alta); cor por nível e, em origem/canal, pela rede (Instagram, Facebook, WhatsApp, Google). Conversão em barrinhas nas cores de etapa da Jornada (`COR_ETAPA_JORNADA`), cheias em 40%.
- Ligações curvas em SVG (largura medida com ResizeObserver), caminho escolhido na cor do quadrado de cima com brilho no tema escuro; etiqueta de quantidade e %.
- Trilha clicável (Todos os leads › marca › ...) pra voltar a qualquer nível; cartão final do atendente com barras por etapa e valor vendido.
 — 2026-12-07

### Árvore de Leads (aba nova)
- Novo `app/routers/arvore_router.py`: `GET /api/arvore-leads?inicio&fim&canal` devolve a árvore Leads → Marca → Origem (`plataforma(origem)`) → Por onde entrou (canal) → Atendente (`letalk_atendente`, ou "Sem atendente identificado"), com lead/simulação/test drive/venda e valor das vendas em cada nó. Mesma safra e mesmas permissões do funil.
- Verba só por marca (AdDailyMetric não separa Instagram/Facebook): `gasto` e `leadsComVerba` no total e em cada marca; CPL só conta Formulário e WhatsApp de anúncio.
- Tela: um caminho aberto por vez; linhas com quantidade e % do quadrado de cima; quadrados com taxa de simulação, test drive e venda; mais de 8 quadrados numa linha vira "Outros (n)" com lista; cartão final do atendente. Filtros de período, marca e canal iguais aos do funil.

### Aba Informações Gerais removida
- Só mostrava as Notícias do Setor, que seguem na aba Meta Ads. Saíram o componente `FunilVendasDashboard`, a aba e a pergunta do assistente; o rótulo da permissão `ver_funil` virou "Funil".


### Botão de Nota Fiscal na tabela de saldo
- A setinha ao lado do nome da marca virou o botão "Nota fiscal", na frente do saldo atual. Abre a tela de notas fiscais da conta no Gerenciador de Negócios (a API pública não entrega o documento das contas pré-pagas, então o download continua lá).
- IDs de cobrança preenchidos para as contas que faltavam.
- Link "Bio Instagram Raviera Motors Campo Grande" (474) ligado à BMW Auto Campo Grande.

### Atendente da Letalk pelas mensagens
- A Letalk esvazia o campo `attendance` da conversa quando o atendimento é finalizado, então só ~3% dos leads tinham atendente. Agora, sem atendimento aberto, o FEFO lê as mensagens da conversa mais recente do contato (`letalk_client.mensagens`, só GET) e pega o atendente humano mais recente pela assinatura ("*Nome:*") ou pelo aviso "Atendente *Nome*". O bot não assina e fica de fora.
- Só valem mensagens a partir da entrada do lead (1 dia de folga): cliente que voltou não herda o atendente do atendimento antigo.
- Vale para a rodada da Letalk e para `preencher_atendentes`. Custa 1 consulta a mais por lead sem atendente.

---

## 0.71 — 2026-12-04

### Leads dos links rastreáveis da Letalk no funil e na Jornada
- Novo `app/letalk_links.py` (só GET na Letalk): lê `/trackable-links` e `/trackable-links/<id>/interactions`. Vira lead quem **mandou mensagem** pelo link (interação com `clientId`); quem só clicou não conta. Data do lead = `sentMessageAt`; telefone e nome vêm de `/clients/<id>`.
- Mesmo contato ou mesmo telefone na mesma marca em até 30 dias = o mesmo lead (só liga a conversa e relê as etiquetas); depois disso, lead novo. Formulário do Followize/Meta que chega depois continua adotando o lead (janela de 7 dias já existente) e, se o formulário for anterior, o canal volta a "Formulário".
- Novos campos `Lead.canal` (vazio = formulário; `whatsapp_anuncio`, `bio_instagram`, `outros`), `Lead.letalk_link_id`, `Lead.letalk_link_titulo` e tabela `letalk_links` (marca de cada link e até onde já foi lido). Marca por link em `MARCA_DO_LINK` (conferida com o Felipe; "Bio Instagram Raviera Motors Campo Grande" = BMW Auto Campo Grande). Cada rodada relê 2 dias pra trás (a mensagem pode vir depois do clique).
- A rodada da Letalk (8h30–20h30, de 3 em 3 h) importa as entradas novas antes de ler as etiquetas (até 150 consultas). A leitura de etiquetas aceita lead sem telefone que já tem contato da Letalk.
- Funil (`/api/funil-leads`, `/leads`, `/exportar`) e Jornada (`/api/jornada`) aceitam `?canal=`; devolvem a contagem por canal. Gasto do Meta só entra em Todos, Formulário e WhatsApp de anúncio (Bio e Outros não têm verba). Leads de link agrupam numa linha por link no funil. Planilha ganhou a coluna Canal; ficha da Jornada mostra canal e link.
- Tela: botões de canal (Todos / Formulário / WhatsApp de anúncio / Bio Instagram / Outros, com a contagem) no topo do Funil de Leads e da Jornada do Cliente.
- Histórico desde 01/11/2026 preenchido uma vez pelo script de importação (com OK do Felipe).

---

## 0.70 — 2026-12-03

### Nova aba "Jornada do Cliente" (ao lado de Informações Gerais)
- `app/routers/jornada_router.py` (admin ou `ver_funil`; só marcas que a pessoa enxerga):
  - `GET /api/jornada?inicio&fim` — mesma safra do Funil de Leads. Por marca e total: leads/simulações/test drives/vendas, gasto do Meta, valor vendido e a **mediana** de dias de cada passagem (lead→simulação, lead→test drive, simulação→test drive, test drive→venda, lead→venda). Leads com etapa anterior à entrada ficam fora das medianas.
  - **Gaps** (com a lista de clientes): sem conversa na Letalk após 3 dias (só leads já conferidos), telefone faltando/incompleto, simulação sem test drive após 7 dias, test drive sem venda após 15 dias, venda fora da Letalk (sem tag VENDA), venda sem valor, lead repetido (mesmo telefone e marca no período), etapa antes da entrada. Prazos em constantes no topo do arquivo.
  - `GET /api/jornada/buscar?q=` — nome ou telefone, qualquer data (até 30).
  - `GET /api/jornada/lead/{id}` — linha do tempo com dias entre etapas, dias parado, custo do lead (gasto do anúncio no mês de entrada ÷ leads do anúncio no mês), valor da venda, origem/campanha/conjunto/anúncio, unidade, conversa na Letalk e outras entradas do mesmo telefone.
- Tela em forma de caminho: 4 estações (quantidade, % dos leads, custo de cada etapa, investimento/valor vendido/ciclo) ligadas por trechos com o tempo típico e os gaps daquele trecho embaixo (sem conversa e telefone entre Lead e Simulação, simulação parada, test drive parado). "De cada 100 leads: X simulam…". Cards "Quem atendeu" (ranking por atendente com leads, simulações, test drives, vendas e conversão) e "Problemas de registro" (venda fora da Letalk, sem valor, repetido, etapa antes da entrada). "Comparar marcas" recolhível. Listas de gap em janela; busca com resultados na hora.
- Ficha do cliente: situação em uma frase ("Está em Test drive há 15 dias" / "Comprou X dias depois…"), caminho vertical com as 4 etapas (as não alcançadas tracejadas), tempo entre etapas, quem atendeu, custo do lead, valor da venda e retorno, origem, anúncio.
- **Quem atendeu (Letalk):** o contato tem `account_manager_user_id`, mas vem vazio. O atendente está na **conversa**: `GET /inbox/channel/chats-with-messages?instanceId=9167&text=<clientId>` → `attendance.userName/userId/createdAt`. `letalk_client.conversas()`; novos campos `Lead.letalk_atendente`, `letalk_atendente_id`, `letalk_atendimento_em` (migração automática). A rodada da Letalk lê a conversa (+1 GET por contato) enquanto o lead não tem atendente; leads com venda entram na fila só pra isso. `funil_leads.preencher_atendentes(db, limite)` preenche os antigos (rodar só com OK — usa a sessão da Letalk). Testado em 25 leads da base de teste: 12 com atendente (o resto só bot).

---

## 0.69 — 2026-12-03

### Exportar do Funil de Leads
- **Excel:** `GET /api/funil-leads/exportar?inicio&fim[&marca]` devolve um .xlsx com os leads da mesma safra da tela (data de entrada no período, marcas que a pessoa enxerga), um por linha: entrou em, nome, telefone, e-mail, marca, unidade, plataforma, origem, campanha, conjunto, anúncio, ligação com o anúncio, etapa mais alta, datas de simulação/test drive/venda e valor da venda. Datas em horário de Cuiabá como data de verdade no Excel; cabeçalho congelado e filtro nas colunas. Só para admin ou quem tem permissão de ver o funil (403 para os demais), porque tem dado pessoal.
- `app/xlsx_simples.py`: gerador de .xlsx sem biblioteca externa (zip de XMLs), pra não exigir reinstalar o ambiente do Master nem da cópia do Renã.
- **PDF:** botão que troca a tela para o tema claro, põe o nome do arquivo no título da página ("Funil de Leads - <marca> - <período>") e abre a impressão do navegador ("Salvar como PDF"); ao fechar, volta o tema. CSS `@media print`: A4 deitado, sem cabeçalho/abas/filtro/assistente, cabeçalho de impressão com marca, período, tipo de mês e data de geração, cards sem quebra no meio.
- `BarraPeriodoMarca` ganhou `acoes` e `className`; ícone `IconDownload`.

---

## 0.68 — 2026-12-03

### Tabela "Saldo das Contas de Anúncios (Meta Ads)"
- Colunas sem espaçamento horizontal (valores encostavam: "R$ 19,33R$ 491") e números alinhados à esquerda. Agora `px-3` em todas as células, colunas numéricas (investimento, leads, CPL, saldo, orçamentos, fôlego) alinhadas à direita no cabeçalho, nas linhas e no total; Status e Seleção centralizados; marca sem quebra de linha.
- `SortableTh` ganhou `align`, `className` e `title` (opcionais; outras tabelas não mudam).
- Fôlego em pt-BR ("16,9 dias" em vez de "16.9d"); ícones de conta compartilhada e de orçamento subutilizado passaram para a esquerda do número, pra não desalinhar a coluna.
- Títulos mais curtos: "Orç. plan./dia" e "Orç. real/dia" (explicação completa no título do mouse e no texto do quadro), "Fôlego", "Saldo atual".

---

## 0.67 — 2026-12-03

### Desempenho por Marca
- Barras sem o trilho cinza de fundo: com ele a barra parecia progresso até um limite (não há meta por marca). Agora só comparam as marcas entre si (a maior ocupa o espaço todo), com o número colado na ponta.
- Nova coluna CPL (investimento ÷ leads, com centavos) no fim de cada linha; "—" para marca sem lead.

---

## 0.66 — 2026-12-03

### Meta mensal de leads
- Meta única do grupo (hoje 4.500/mês), contando o total do Meta (formulário + site + WhatsApp = "Leads Gerados" com todas as marcas). Não há meta por marca nem de vendas.
- Backend: coluna `sistema_estado.meta_leads_mes` (nula = padrão 4.500, migração automática), `app/metas.py`, `GET/PUT /admin/meta-leads` (só admin). `/api/dashboard` devolve `meta.metaLeadsMes` só para quem enxerga todas as marcas.
- Configurações ganhou a aba "Metas" para editar o número; salvar recarrega o painel.
- Card "Meta de leads de <mês>" no topo do Meta Ads (com "Todas as Marcas"): realizado / meta / falta, barra de progresso âmbar com traço de onde deveria estar, projeção pelo ritmo dos dias fechados (o dia de hoje entra no realizado mas não no ritmo) e quantos leads/dia faltam. Com "Mês Anterior" mostra o mês fechado (batida ou quanto faltou), avaliado com a meta atual.

---

## 0.65 — 2026-12-03

### Gráficos
- "Investimento Diário vs. Leads Gerados" virou dois painéis alinhados no mesmo eixo de dias (investimento em área azul em cima, leads em barras âmbar embaixo) — sem as duas escalas no mesmo gráfico. Linha-guia + caixa com investimento, leads e CPL do dia ao passar o mouse ou o dedo (pointer events, funciona no celular).
- "Desempenho por Marca" virou barras horizontais com o valor escrito no fim: coluna Leads (âmbar) e coluna Investimento (azul), cada uma com sua régua; no celular o nome da marca vai numa linha própria.
- Saíram `PAD`, `CHART_H`, `scaleFn`, `Tooltip` e `ChartLegend` (sem uso).

### Carregamento e erro
- `EsqueletoPainel` (blocos cinza no formato dos cards) enquanto carrega, em Meta, Google, Informações Gerais, Funil de Leads, Redes Sociais e Concorrência — antes aparecia "R$ 0 / 0 leads" ou "Carregando…".
- `ErroCarga` com "Tentar de novo" quando a primeira carga falha (antes tela vazia/zerada).

### Sino
- Clicar num aviso abre a aba certa já filtrada na marca (`destinoNotificacao`): Google sem saldo → Google Ads; Letalk parada → Funil de Leads; demais avisos de marca → Meta Ads. Nova versão, token e falha de sincronização só informam.

### Ajustes finos
- CPL com centavos (`fmtCpl`: R$ 10,40) no KPI, tabela de saldo, criativos, funil (Custo por lead) e tooltips. Investimento e saldo seguem sem centavos.
- Tabela de saldo: "Runway" → "Fôlego (dias)", "Orç. Planejado" → "Orç. planejado/dia", "Orç. Real (Meta)" → "Orç. real/dia (Meta)"; FAQ do assistente atualizado.
- Status do Meta em português (Ativo, Pausado, Em revisão…), com o código original no título.
- Selo "fixo: últimos 30 dias" nos quadros que não seguem o período do filtro (palavras-chave e mapa do Google, mapa por estado do Meta). Emoji 🗺️ dos títulos trocado por ícone.

---

## 0.64 — 2026-12-03

### Navegação em abas
- O menu suspenso "Meta Ads" virou uma barra de abas visível embaixo do cabeçalho (Meta Ads · Google Ads · Funil de Leads · Informações Gerais · Redes Sociais · Concorrência), respeitando `permissoes.verFunil` e `SOMENTE_META`. No celular a barra rola na horizontal.

### Filtro único de marca e período
- Marca, período, comparativo e datas personalizadas moram no `RavieraDashboard` e chegam às abas pelo `FiltroGlobalContext` — trocar de aba não zera mais a escolha. Meta, Google, Informações Gerais e Funil de Leads usam o mesmo componente `BarraPeriodoMarca`; Redes Sociais usa a marca global.
- Marca escolhida que não existe na aba atual continua selecionada, marcada "(sem dados nesta aba)".
- Funil de Leads não tem "Comparativo" (os cards já comparam com o mês anterior): nele vira Mês Atual.
- Aba + filtro ficam no endereço (`#aba=funilLeads&marca=Ram%20Acre&p=mesAnterior`, `cmp`, `de`, `ate`), gravados com `history.replaceState`; F5 mantém a tela e o link pode ser compartilhado. Colar outro link na mesma aba aplica na hora (`hashchange`).

### Cores com significado fixo
- `COR_INVESTIMENTO` (azul) e `COR_LEADS` (âmbar) em todos os gráficos: o ranking de marcas estava invertido (barras azuis = leads); agora barras âmbar = leads, linha azul = investimento. Card Leads Gerados e barras do funil de conversão em âmbar; etapa Test drive passou a ciano.
- Plataformas (Facebook, Instagram, Google, WhatsApp, Site) usam a mesma cor da pizza de origem também nos selos da ficha do lead (bolinha colorida + texto neutro).
- Vermelho só com alerta real: "Contas em Alerta de Saldo" fica cinza com 0; "Saldo Total" do Google fica cinza sem dado (vermelho só com conta sem saldo); "Sem Resposta" das Redes cinza com 0. Mapa de cidades do Google passou de vermelho para escala azul.

---

## 0.63 — 2026-12-02

### Origem dos leads (Meta Ads)
- O "lead" do Meta soma formulário + cadastro no site (pixel `offsite_conversion.fb_pixel_lead`); o Funil de Leads só tem formulário (nov/2026: 1.102 leads de site, Seminovos 375, BYD CG 149; Acrediesel só site).
- Nova coluna `daily_metrics.leads_site` (parte de `leads_formulario` que veio do site — o total não muda). Sync, `manha.py` e API (`leadsSite`) carregam o campo; histórico desde 24/06 recarregado.
- Tela: "Formulário · Site · WhatsApp" embaixo de Leads Gerados e no título (mouse) do número de leads de cada marca na tabela de saldo.

### Funil de Leads
- Cards de cima (investimento, custo por lead, custo por venda, valor das vendas) mostram a variação contra o mesmo período do mês anterior, com seta e cor (verde = melhorou, vermelho = piorou; investimento fica neutro). Antes de 01/11/2026 o funil não tem base completa: aparece "sem dados do mês anterior".

### Filtros de campanha
- `campaign_filter` aceita alternativas com ";" ("A;B" = contém A ou B; "!A;B" = nenhum dos dois). Regra única em `meta_client._campaign_matches_filter` (sync usa a mesma).
- Ram Acre = "ACRE;RIO BRANCO", Ram Rondônia = "!ACRE;RIO BRANCO": "RAM | RIO BRANCO" não batia com nenhum filtro (leads iam pra Ram Rondônia pela página) e "RAM | PORTO VELHO/VILHENA" não batia com "RAM | RO" (Ram Rondônia zerada no Meta Ads). 135 leads reatribuídos à Ram Acre.
- Novembro recarregado para Ram, Denza e Land Rover Vitória (marcas cadastradas em 30/11 só tinham a janela de 7 dias).

---

## 0.62 — 2026-12-02

Etapa 1 da varredura de 02/12 (ver `Varredura FEFO 2026-12-02.md`).

### Números
- Período **Customizado** perdia o último dia (data do campo lida como meia-noite UTC = 20h do dia anterior em Cuiabá). Agora lida como data local; início > fim é invertido.
- **CPL sem lead** = "—" (antes R$ 0 e "−100%" em verde): KPI, tabela de saldo (vai pro fim ao ordenar), top criativos e CPA do Google.
- **Gráfico de evolução**: dia sem registro (conta sem saldo) entra como zero até o último dia sincronizado — antes a linha pulava o dia e a queda não aparecia.
- **Meta Ads lê todas as páginas** (`meta_client._get` segue `paging.next`, trava de 50 páginas). Hyundai Rio Branco tem 1.159 anúncios e só os 200 primeiros eram lidos. Também: nova tentativa em queda de rede/timeout (antes derrubava a conta inteira) e espera maior (20s/40s) nos erros de limite de chamadas.
- `_upsert_daily_metric` não sobrescreve mais linha `fonte="manual"`.
- `manha.py` passava sem `destinos` e gravava leads de WhatsApp = 0.

### Funil de Leads / Letalk
- Etiqueta da Letalk posta **antes** da entrada do lead (com 1 dia de folga) não vira etapa — a etiqueta é do contato, não do lead (em 02/12: 33 simulações e 17 test drives assim).
- Duas etiquetas da mesma etapa no mesmo lead derrubavam a rodada (chave única) e o lead voltava ao topo da fila pra sempre. Agora uma etapa por lead e erro de banco por lead não para a rodada.
- Sessão da Letalk vencida que volta como redirecionamento ou página HTML = "sem acesso" (aviso na hora), não "erro de rede" (aviso só depois de 18h).

### Agendador e operação
- `misfire_grace_time` 6h + `coalesce`: PC dormindo na hora marcada roda ao acordar em vez de pular.
- Vigia a cada 30 min: sincroniza se o último dado tem mais de 20h (no máximo uma tentativa a cada 2h).
- Trava da sincronização não é mais "roubada" depois de 15 min (rodavam duas ou três juntas).
- **Backup diário** (`app/backup.py`): cópia online do SQLite em `backups/` ao lado do banco (ou `FEFO_BACKUP_DIR`), guarda 14 dias.
- `FEFO_AGENDADOR=0` desliga todos os agendamentos; `FEFO_LER_LETALK=0` desliga só a Letalk — pra cópias que não podem bater nas APIs em dobro.

### Tela
- Login vencido (401) volta pra tela de entrada com "Sua sessão expirou"; erro do servidor no login não aparece mais como "senha incorreta".
- Informações Gerais: saíram o funil (propostas/vendas) e o SAC de demonstração; aponta pro Funil de Leads.
- Arrastar quadros: agora move uma posição pra baixo e até o fim; arrastar texto selecionado não grava lixo na ordem.
- Classe quebrada `-tranneutral-y-1/2` (seta do seletor de marca).

---

## 0.61 — 2026-12-02

### Funil de Leads
- Visual minimalista (aprovado pelo Felipe): 4 colunas com número grande, barra fina da % dos leads (escala linear) e conversão da etapa anterior; uma cor. Substitui a forma em degradê.
- Cartões de cima só com valores em R$ (investimento, custo por lead, custo por venda, valor das vendas) — as quantidades ficam no funil.
- "Não respondeu" removido do funil e do sistema (etapa, etiqueta e o endpoint `/api/funil-leads/pixel`). Só quem respondeu interessa.
- Aviso de anúncios sem "| ID" removido da aba (alerta já estava desligado); texto da pizza de origem corrigido.

### Novo: alerta "Leitura da Letalk parada"
- `notificacoes.gerar_alerta_letalk`, chamado pela rodada agendada: sessão recusada/vazia avisa na hora; erro de rede só depois de 18h sem rodada OK (a pausa da noite já dá 12h). Um por dia.

### Vendas
- Status "Faturamento" do Followize não é venda (só "Venda finalizada"): removidas 8 vendas e 3 leads criados só por elas.
- Venda do relatório só é ligada pelo telefone a um lead do formulário do Meta quando a Origem no Followize é "lead ads" (venda Nissan via Google do Alex Souza estava num formulário da Seminovos).

---

## 0.60 — 2026-12-01

### Novo: aba Funil de Leads (`app/funil_leads.py`, `routers/funil_leads_router.py`)
- Funil por safra (leads que entraram no período e até onde chegaram): Lead → Não respondeu → Simulação → Test drive → Venda. Tabelas `leads` e `lead_eventos` (uma linha por etapa, a primeira vez vale, com fonte e data).
- Quebra por marca › campanha › conjunto › anúncio com investimento, custo por lead e por venda. Seletor Mês fechado (01–fim) × Mês fiscal (26→26, os dois dias inclusos).
- Clique numa barra ou num número abre a lista de leads; cada lead abre uma ficha com cliente, plataforma (Instagram/Facebook/Google/…), anúncio com miniatura e link pro Gerenciador, respostas do formulário (CPF/RG/CNH mascarados), etiquetas da Letalk e linha do tempo.
- Pizza de origem por etapa (vendas, test drives, simulações, leads), clicável.
- "Não respondeu" mostra só o total de eventos "Não Responderam" do pixel do Meta (`/api/funil-leads/pixel`, cache 1h): o Meta não informa lead nem marca, então não tem detalhe nem coluna na tabela.
- Permissão `verFunil` (visão "funilLeads") no menu.

### Novo: leads dos formulários do Meta (`app/meta_leads.py`)
- Lê Lead Ads de todas as páginas (26 páginas, 655 formulários) com `META_LEADS_TOKEN` (token de usuário com leads_retrieval; acesso a dados até 28/02/2027 — renovar antes). Só relê formulário cujo `leads_count` mudou (tabela `meta_lead_forms`).
- Cada lead vem com o ad_id exato (vínculo "certeza"), rede (fb/ig) e respostas; marca pelo anúncio/campanha, senão pela marca predominante da página (≥80%). Deduplica pelo telefone com leads de outras fontes (7 dias).
- Agendado de hora em hora (07h–23h, minuto 10) e também no "Atualizar dados". Carga inicial: 6.584 leads desde meados de setembro (4.184 em novembro).

### Novo: etiquetas da Letalk por lead (`app/letalk_client.py`)
- Só leitura (GET) na API interna da Letalk com o cookie de sessão (`LETALK_SESSION_TOKEN`, provisório com a sessão da Karol). Acha o contato pelo telefone e registra SIMULAÇÃO / AGENDAMENTO TEST DRIVE / VENDA na data em que a etiqueta foi aplicada.
- Rodada às 08h30, 11h30, 14h30, 17h30 e 20h30, até 300 consultas com 1 s de pausa; relê lead novo a cada 6h (≤3 dias), 24h (≤14) e 72h (≤30); lead com venda não é relido. Erro de rede encerra a rodada sem derrubar o agendador.
- Etiqueta de venda aceita "venda", "vendas" e "venda ganha".
- Conferência inicial de novembro: 4.114 leads, 176 simulações e 62 test drives.

### Vendas de outubro/novembro pelo relatório do Followize
- 31 vendas ("Venda finalizada" + "Faturamento") gravadas com fonte `followize_relatorio` (16 em leads já existentes, 15 leads criados pela unidade do Followize). Daqui pra frente a venda vem da etiqueta VENDA da Letalk (decisão do Felipe); o relatório mensal serve pra conferir quanto os vendedores etiquetam (out–nov: 3 de 31).

### Novo: marcas Land Rover Vitória e Denza Campo Grande
- Land Rover Vitória (conta Raviera JLR - Vitória, analista Felipe) e Denza Campo Grande (analista Renã). A conta da Denza estava com o ID errado (`act_1467622262037858`, sem acesso); corrigida para `act_1356424569467914`, lida com o token pessoal (`CONTAS_TOKEN_PESSOAL`).

### Novo: alerta "Anúncio sem ID"
- Anúncio com gasto nos últimos 3 dias sem "| ID <id>" no nome (o vínculo do lead do Followize cai pra comparação por nome). No máximo um alerta por marca a cada 7 dias.
- **Desligado na sincronização** (01/12): os leads do funil vêm dos formulários do Meta, com ad_id exato; o ID no nome não é mais necessário. A função continua em `notificacoes.py` pra religar se o FEFO passar a receber o Followize ou campanhas de WhatsApp.

### Outros
- `get_ads_daily` traz conjunto e IDs de campanha/conjunto pro cadastro de anúncios (`AnuncioMeta`).
- FEFO empacotado/atalho do Master: `app/paths.py`, `desktop_app.py` e scripts em `deploy/` (media e banco ao lado do .exe).

---

## 0.59 — 2026-09-25

### Correção: fôlego de saldo por CONTA (não por marca)
- O saldo pré-pago é da conta de anúncio, mas o runway dividia o saldo da conta só pelo orçamento planejado de UMA marca. Em conta compartilhada isso inflava os dias: BMW Auto + Motorrad + MINI mostravam 12,4 dias pra Motorrad e MINI numa conta que durava ~4; Ram mostrava 19,7 dias em cada marca (real ~9). O alerta de saldo crítico da BMW só saiu com R$ 0,74 na conta, e saía triplicado (uma por marca).
- Novo `app/runway.py`: saldo da conta ÷ gasto real recente da conta INTEIRA (maior entre a média de 7 e a de 3 dias fechados — subir orçamento ontem quase não move uma média de 7 dias). Sem gasto recente cai no orçamento planejado; sem nenhum dos dois, "—".
- O rodapé "Saldo Atual" somava a mesma conta duas ou três vezes (R$ 13.794 contra R$ 10.645 reais) — agora cada conta entra uma vez. "Contas em alerta de saldo" passa a contar contas, não marcas.
- Tooltip do runway mostra o ritmo usado, quem divide a conta e quanto falta pra cobrir até o fim do mês.
- Alerta de saldo crítico agora é um por conta, com o ritmo real e o valor que falta, preso à primeira marca da conta.

### Novo: histórico persistente (consulta sem chamar o Meta)
- Tabelas `snapshot_diario` e `relatorios_diarios`: relatório consolidado do dia anterior (tabela por marca com gasto, leads, CPL e saldo), gravado uma vez e nunca reescrito. Só congela depois das 06h e logo após uma sincronização de verdade — sem isso congelaria dado parcial (aconteceu num teste: R$ 1.388 contra R$ 2.372 reais). Dias anteriores foram reconstruídos do `daily_metrics` e marcados como `reconstruido`.
- `campanha_daily_metrics` (gasto/leads por campanha e dia, gravado a cada sincronização a partir dos insights que já eram buscados) e `saldo_historico` (saldo por conta por dia; só existe de 25/09/2026 em diante — o Meta não devolve saldo do passado).
- Carga retroativa por campanha (`backfill_campanhas.py`, 24/06 a 25/09): não recupera campanha apagada depois no Meta e classifica o canal WhatsApp pelo destino atual do conjunto; pra total por marca de período passado `daily_metrics` segue sendo a fonte de verdade (ressalva no docstring do modelo).
- API `/api/historico/{relatorios,snapshots,campanhas}` com o mesmo controle de acesso por marca; o texto consolidado (todas as marcas) é só admin.

### Novo: tabela "Comparativo por Marca"
- Aparece só quando o período "Comparativo" está selecionado, e só nesse momento busca no histórico. Compara dias FECHADOS (até ontem) com o mesmo número de dias do período anterior, com gasto/leads/CPL, variação (verde/vermelho conforme melhor ou pior; gasto neutro), total, ordenação por coluna e filtro de marca.

### Novo: edição de marca em Configuração
- Só dava pra criar e excluir marca (excluir apaga o histórico dela), então orçamento planejado, filtro de campanha e analista ficavam congelados. Agora tem edição inline; o servidor recusa nome duplicado.
- Texto de ajuda do filtro corrigido ("contém o trecho", não "prefixo"; "!" exclui).

### Novo: alerta "Gasto sem marca"
- Campanha que nenhuma marca da conta reivindica sumia do painel sem erro (R$ 308,98 em setembro). A sincronização agora avisa (uma vez por conta por dia, mínimo R$ 30) listando as maiores.
- Dado, não código: o filtro da Motorrad Dourados passou de "BMW MOTORRAD DOURADOS" pra "MOTORRAD" (as campanhas dela se chamam "LEAD | MOTORRAD | ...", sem "DOURADOS"). É configuração no banco, feita pela tela nova — em outra instalação precisa ser repetida.

### Desempenho
- Compressão gzip só em `/api` e na página (JSON e HTML): `/api/dashboard` de 3,1 MB pra ~370 KB, `index.html` de 272 KB pra ~63 KB. Vídeo e imagem ficam de fora.

### Tela de login
- Vídeo do menino ao lado do card (WebM com transparência real, recortado de fundo verde com despill; toca uma vez e para no gesto final, some em tela estreita). Safari não suporta WebM com alpha — lá o vídeo simplesmente não aparece.
- `deploy/iniciar-fefo-windows.bat` pra subir o FEFO localmente no Windows.

### Outros
- Coluna "Analista" na tabela de Saldo (ordenável), botão de seta com link direto pra Nota Fiscal do Meta (3 IDs por conta em Configuração, copiados da URL — não existe na API), cabeçalhos do comparativo renomeados ("Gasto ant.", "Leads ant.", "CPL ant.") e ano exibido quando o período comparado é de outro ano.
- Não corrigido (ver revisão): paginação da API do Meta (18 de 19 contas passam de 200 anúncios; nada ativo se perde hoje), aspa no nome de campanha quebra o diagnóstico, rótulos sobrepostos no gráfico de ranking em tela estreita, orçamento vitalício lido como R$ 0 (Consórcio).

---

## 0.58 — 2026-09-15

### Diagnóstico de campanha (Meta Ads)
- Novo botão de lupa ao lado de cada marca na tabela de Saldo abre um diagnóstico sob demanda, buscado ao vivo no Meta (sem cache): estrutura dos conjuntos (orçamento, público, destino, fase de aprendizado), desempenho diário (gasto/leads/CPL/CTR/CPM/frequência/alcance) e ranking de anúncios da campanha escolhida.
- Decisão: ao vivo e sob demanda, não sincronizado todo dia — é ferramenta de investigação pontual, não relatório de acompanhamento diário.

### Correção crítica: filtro de campanha quebrado (BMW Auto Dourados / Motorrad Dourados)
- `_brand_matches_campaign` comparava o nome da campanha como PREFIXO exato do "Filtro de campanha" — quando a convenção de nome das campanhas da Dourados mudou (deixou de começar com "BMW AUTO DDS"/"MOTORRAD DDS"), o filtro parou de bater com qualquer campanha ativa.
- Efeito real: 46 dias (01/08 a 15/09) com investimento, leads, orçamento real, mapa de calor e criativos ZERADOS pras duas marcas, sem erro nenhum aparecer.
- Corrigido: a regra agora é "contém o texto", não "começa com" (mesmo padrão já usado na exclusão com "!"). Filtro das duas marcas atualizado para acompanhar a nomenclatura padrão adotada ("BMW AUTO DOURADOS" / "BMW MOTORRAD DOURADOS"). Dados históricos re-sincronizados manualmente para recuperar os 46 dias.

### Notificações novas
- **Alta performance**: espelho "do bem" de queda de leads — avisa quando o CPL de ontem cai 50%+ em relação à média recente (mais lead por menos dinheiro), com piso de volume pra não disparar por sorte.
- **Aprendizado travado**: conjunto ativo preso em fase de aprendizado do Meta (LEARNING/LEARNING_LIMITED) por mais de 7 dias sem sair — sinal de público/orçamento/criativo mal ajustado.
- **Públicos sobrepostos**: dois ou mais conjuntos ativos da mesma marca com público e otimização idênticos, competindo pelo mesmo leilão — achou dois casos reais no primeiro teste (BMW Auto Campo Grande e BMW Motorrad). Reforçado também como aviso inline na tabela de Conjuntos do diagnóstico de campanha.
- **Orçamento subutilizado**: orçamento configurado bem maior que o gasto real médio dos últimos 5 dias fechados — dinheiro configurado mas não sendo usado. Reforçado também como ícone na tabela de Saldo.
- Todas com dedup por ciclo/dia pra não repetir a notificação enquanto a mesma condição persistir.

### Layout do diagnóstico de campanha corrigido
- Conflito de classes CSS (`whitespace-nowrap` e `whitespace-normal` na mesma célula) fazia nome de conjunto/anúncio longo vazar por cima das colunas vizinhas — pior ainda com lista grande de cidades. Corrigido nas tabelas de Conjuntos e Anúncios.

### Notas de versão no sino
- `NOTAS_VERSAO` (texto curto pro sino, separado do changelog técnico) passa a ser preenchido a cada versão — estava vazio desde sempre.

### Easter egg
- Konami code (↑ ↑ ↓ ↓ ← → ← → B A) em qualquer tela ativa o "Modo Turbo": carrinhos cruzando a tela, logo girando e mensagem, some sozinho em ~4.5s.

---

## 0.57 — 2026-09-11

### Interpretador de concorrentes: preço único e modelos da Ford
- Um concorrente novo (Recol Veículos, revenda Ford) importou 7 anúncios e nenhum reconheceu modelo, e 5 ficaram sem preço nenhum.
- Causa: a lista de modelos só cobria Toyota + o que tinha aparecido no pátio de seminovos; e o interpretador de preço só entendia o par "de X por Y" — a Recol anuncia com preço único ("Territory por apenas R$ 199.900"), formato que nunca tinha aparecido.
- Corrigido: F-150 e Territory entraram na lista (agora migrada pro banco, ver abaixo); e um novo `_preco_unico()` reconhece o preço sozinho quando não há par de desconto. Quando o texto cita dois preços, fica com o ÚLTIMO — o primeiro costuma ser só contexto ("entregava tudo que você procura por R$149.990, agora por apenas R$139.990").
- Testado contra os 9 casos históricos da Kampai antes de mudar qualquer coisa: todos continuam corretos, dois até melhoraram.
- Também limpo: rodapé da própria Biblioteca de Anúncios ("Status do sistema API...Privacidade Termos Cookies") que grudava no texto do último anúncio de uma coleta.

### Lista de modelos saiu do código, foi pro banco
- Até aqui, um concorrente de marca nova só ganhava suporte depois de já ter quebrado o parser — Toyota (Kampai), depois Jeep/Honda/Hyundai (pátio de seminovos), depois Ford inteira (Recol). Em vez de esperar o próximo furo, pesquisei o mercado brasileiro atual e populei a tabela nova `modelos_veiculo` com **139 modelos em 23 marcas** — as do grupo (Toyota, Jeep, Ram, Hyundai, Nissan, BMW, BYD) e os rivais diretos de cada uma.
- O regex de cada modelo agora é gerado sozinho a partir do nome puro (`construir_padrao()`) — não precisa mais escrever expressão regular à mão pra cada modelo novo, só cadastrar a linha.
- Bônus: vogal acentuada ou não agora casa igual ("Série" também reconhece "Serie").
- Rodando a lista nova contra os 83 anúncios já salvos da Kampai, apareceram 3 modelos que passavam batido: **Hilux SW4** (virava só "Hilux" genérico), **HB20** (a Kampai também tem Hyundai seminovo no pátio) e **Etios** (citado junto com Yaris em anúncio de pós-venda).
- Corrigido no caminho: quando dois modelos têm o mesmo tamanho de nome (Etios/Yaris, 5 letras), o desempate virava a ordem interna (não garantida) de um `set` do Python — rodar a mesma coleta duas vezes podia dar modelo diferente. Agora o desempate é fixo: vence quem aparece mais cedo no texto.
- Script `backend/seed_modelos_veiculo.py` deixa fácil adicionar mais modelos sem mexer em código — edita a lista, roda de novo, é seguro repetir.

---

## 0.56 — 2026-09-10

### Correção crítica: lead de conversa (WhatsApp/Messenger) zerando em campanha de Geração de Cadastro
- O sistema só contava "conversa iniciada" como lead quando o OBJETIVO da campanha era Engajamento (`OUTCOME_ENGAGEMENT`) — regra criada quando só campanha de engajamento gerava conversa de verdade; em campanha de Geração de Cadastro (`OUTCOME_LEADS`), conversa era tratada como efeito colateral (comentário no post) e descartada.
- Isso quebrou quando o grupo passou a rodar **Click-to-WhatsApp dentro de campanhas com objetivo Geração de Cadastro** — configuração hoje comum no Meta. A campanha continua rotulada "Leads", mas manda a pessoa pra uma conversa de verdade.
- Efeito real, medido: em 09/09/2026, **9 das 13 marcas do Felipe apareceram com ZERO lead no dia**, incluindo contas que convertem bem historicamente — Nissan Campo Grande gastou R$ 163 sem "gerar nenhum lead". A conversa estava acontecendo (6 a 27 conversas/dia por campanha), só não estava sendo contada.
- **Correção:** o sinal usado agora é `destination_type` do CONJUNTO de anúncios (WHATSAPP/MESSENGER), não o objetivo da campanha — é a propriedade que o Meta usa pra saber pra onde o anúncio manda a pessoa de verdade, e não muda com o rótulo da campanha.
- Impacto depois de corrigir: 09/09 saltou de 11 leads (CPL R$ 89,82) para **98 leads (CPL R$ 10,09)**. A tendência da semana, que vinha caindo suavemente até quase zero conforme se aproximava do dia atual, passou a ficar estável — confirmando que era bug de contagem, não atraso normal de atribuição do Meta.
- Custo de sincronização: praticamente nenhum (+1 chamada leve por conta, ~1 a 3s mesmo numa conta com quase 400 conjuntos — sincronização completa foi de 113s pra 110s).
- Afeta três lugares que dependiam dessa contagem: os KPIs do dashboard, o ranking de melhor anúncio por marca, e qualquer projeção de saldo que use CPL — todos corrigidos com esta sincronização.

### Conteúdo orgânico mostrava post de outro mês
- O card "Alcance Orgânico" escolhia o melhor post entre os últimos 50 publicados, SEM olhar a data — post antigo com muita curtida vencia pra sempre. Uma conta chegou a mostrar, em setembro, o post de 28 de maio.
- O ganho de seguidores também ignorava o filtro de período: guardava só o total dos últimos 30 dias corridos no momento da sincronização, que não mudava ao trocar o filtro na tela.
- Correção: agora guardamos cada post com sua data e o ganho de seguidores dia a dia (`InstagramPostMetric`, `InstagramFollowerDaily`) — o "melhor post" e o "ganho no período" são calculados na tela, pro período selecionado, igual já era feito pro top 3 de criativos do Meta.

### Post do Alcance Orgânico agora abre no Instagram
- Clicar em qualquer parte do post em destaque (miniatura, legenda ou curtidas) abre o post de verdade no Instagram, em nova aba — sem precisar procurar ele à mão.

---

## 0.55 — 2026-09-01

### Monitor de tokens do Meta
- A sincronização agora confere o prazo de todos os tokens do Meta e o painel avisa **30 dias antes** de algum vencer. Antes, o jeito de descobrir que um token morreu era o painel zerar.
- Custa 2,8s e uma requisição: os 25 tokens vão num lote só do `debug_token`.
- O aviso só aparece quando há o que avisar. Com tudo em usuário do sistema, some da tela.

### O que o monitor revelou no primeiro uso
- **Os 23 tokens do Instagram vencem todos no mesmo dia: 22/11/2026.** Não é coincidência — 18 deles foram derivados do token pessoal do Felipe, e token de página herda o prazo de quem o gerou.
- O comentário no `config.py` dizia que o token pessoal expira em 60 dias e que os de página nunca expiram. Os dois estavam errados: o que vence não é o `expires_at` (vem 0 em todos), é o `data_access_expires_at` — o prazo de 90 dias que o Meta impõe a token de usuário. Token de usuário do sistema não tem esse prazo.
- Os 5 tokens que já vêm do usuário do sistema (@ravieramotors, @ravieramotorsdourados, @raviera_bmwmotorrad, @ravieramini, @consorciogruporaviera) não vencem nunca. São a prova de que a correção funciona.

### Falso alarme corrigido antes de entrar
- Na primeira versão o monitor acusou o @acrediesel de token inválido. Era erro meu: o `debug_token` só inspeciona token do mesmo app, e falha de inspeção não é token morto — a conta funcionava normalmente.
- Agora, quando a inspeção falha, o sistema pergunta direto ao token se ele responde. Só acusa problema se ele de fato não responder.

### Script pra regerar os tokens do Instagram
- `backend/regerar_tokens_instagram.py` rederiva os tokens de página a partir de um token de usuário, em vez de colar 23 à mão como foi feito da primeira vez.
- Roda em simulação por padrão; só grava com `--gravar`. Avisa se o token de origem não é de usuário do sistema ou se está sem algum escopo — porque os tokens gerados herdam as duas coisas.
- Serve também de medidor: hoje ele reporta "5 a atualizar · 18 fora do alcance". Quando as páginas forem atribuídas ao usuário do sistema, esse 18 vira 0.

---

## 0.54 — 2026-09-01

### Nova área: Redes Sociais
- Aba nova no menu. Mostra os comentários que chegaram nos posts do Instagram de cada marca e, principalmente, **o que ainda não foi respondido** — com o analista responsável ao lado.
- Quatro indicadores no topo: comentários recebidos, sem resposta, taxa de resposta e tempo médio de resposta.
- Tabela por marca ordenada por pendência (a marca mais abandonada aparece primeiro). Clicar numa marca filtra a lista.
- Lista de comentários com o texto, há quanto tempo está esperando e link direto pro post. Vem filtrada em "só sem resposta", que é o uso do dia a dia.
- A tela fala em **comentário**, não em "mensagem": mensagem é o que vem de Direct e Messenger, e isso ainda não entra aqui.
- Começa nas 13 marcas do Felipe (`ANALISTAS_REDES_SOCIAIS` em config.py). Coletar as 23 custaria tempo de sincronização sem retorno hoje.

### O primeiro número que a aba deu
- 219 comentários em 30 dias, **209 sem resposta**: taxa de resposta de 4,6%. Nissan Campo Grande sozinha tem 86 pendentes.
- Entre os pendentes havia reclamação formal de cliente sobre devolução de dinheiro, parada num post público. Era exatamente esse tipo de coisa que ninguém via.

### Comentário de anúncio (dark post) ficou de fora
- Chegou a funcionar e foi removido a pedido: só trazia 16 comentários em 30 dias e custava uma chamada a mais por conta de anúncio.
- Sem ele, a coleta caiu de ~8s para **4s**, e a etapa passou a ser 1 requisição por marca em vez de 2.

### Mensagem direta ainda não entra
- Instagram Direct e Messenger **não** estão aqui, e a tela diz isso em vez de fingir que é a caixa de entrada inteira.
- Não é problema de token: o token do sistema já tem o escopo `instagram_manage_messages`, e a Graph API mesmo assim responde `(#3) Application does not have the capability`. É capacidade do app, liberada só por App Review (Advanced Access) do Meta.
- No Messenger falta ainda o escopo `pages_messaging`, e o token do sistema só enxerga 5 páginas do Facebook.
- O campo `canal` do modelo já existe pra receber "instagram_direct" e "messenger" sem migração, quando/se a aprovação sair.

### Autor do comentário
- Aparece "perfil não identificado" na maioria: `username` só volta quando o token tem `instagram_manage_comments`, e os tokens de página guardados hoje foram gerados antes desta aba existir.
- Medido: 0 de 126 comentários com autor pelo token de página; 18 de 18 pelo token do sistema, que tem o escopo. Regerar os tokens de página com `instagram_manage_comments` resolve — **não** depende de App Review, o app já tem essa permissão concedida.
- Sem o autor, "respondido" cai pra "existe resposta no fio" em vez de "existe resposta nossa". Em post de loja é quase sempre a loja, mas é aproximação.

### Sem custo relevante de sincronização
- A coleta soma **4s** a uma sincronização de ~95s, e não faz uma requisição por post: usa requisição **em lote** da Graph API. Medido: 28 posts levavam ~30s um a um e levam 1,8s num lote só.
- A listagem de posts não custa requisição nenhuma — reaproveita o `/media` que a sincronização do Instagram já fazia (contagem, permalink e legenda já vinham nela). Sobra 1 requisição por marca.
- Só relê os comentários de um post quando a contagem mudou, ou quando ele ainda tem pendência de até 21 dias — responder um comentário nem sempre mexe na contagem do post, e sem essa segunda regra o item ficaria pendente pra sempre na tela.
- Comentário coletado é guardado por 90 dias.

---

## 0.53 — 2026-08-27

### Números dos KPIs contam até o valor
- Investimento, Leads Gerados, CPL Médio e Contas em Alerta de Saldo agora sobem contando, ao abrir a página e ao trocar o período.
- Na primeira aparição sobe do zero; ao trocar o filtro parte do valor anterior, o que deixa visível se subiu ou desceu em vez de sempre encher de novo.
- A contagem desacelera no fim (curva cúbica) e termina exatamente no valor real — o número "assenta" no lugar em vez de travar como cronômetro.
- Respeita a configuração de "reduzir animações" do sistema operacional: nesse caso o valor entra direto.
- Em aba de segundo plano o valor também entra direto. O navegador não executa animação em aba oculta, e sem essa proteção os cards ficariam mostrando "R$ 0,00" no lugar do investimento real até alguém olhar para a aba.

---

## 0.52 — 2026-08-27

### Nova área: Insights da Concorrência
- Aba nova no menu, ao lado de Meta Ads, Google Ads e Informações Gerais.
- Acompanha os criativos que os concorrentes estão rodando na Biblioteca de Anúncios do Meta: por modelo, por **tipo de campanha** (PcD, taxista, produtor rural/CNPJ, consórcio, seminovos, pós-venda, bônus na troca, taxa 0%), com preço "de/por", bônus na troca e destino do clique.
- Guarda **desde quando cada criativo está no ar** e marca os que saíram. Criativo que sobrevive semanas é criativo que converte pro concorrente — é a informação mais útil daqui, e a única que só existe acumulando coletas.
- Os públicos com isenção (PcD, taxista, produtor rural) ganham destaque de cor porque são venda de margem garantida: dá pra ver rápido se o concorrente explora um nicho que a gente não.

### Como os dados entram
- Por **colagem**: alguém abre a Biblioteca de Anúncios (pública, sem login), copia a página e cola na tela de importação. O sistema lê e organiza.
- Não é raspagem automática de propósito: robô coletando do Facebook viola os termos de uso deles, e o risco recairia sobre o grupo.
- A API oficial da Biblioteca **não resolve** este caso: fora da União Europeia ela só devolve anúncios políticos e de causas sociais — anúncio de concessionária não existe lá. Por isso a colagem.
- A importação tem prévia: mostra quais anunciantes vieram no texto e deixa escolher. Busca por palavra-chave na Biblioteca traz gente sem relação (buscando "kampai" apareceram restaurante e floricultura), e sem esse filtro isso entraria como concorrente.

---

## 0.51 — 2026-08-24

### Linhas neon nos cards
- Traço fino na borda de cima dos cards, no estilo minimalista/futurista: aparece nos KPIs, no Top 3 Melhores Anúncios, no Alcance Orgânico e nas Notícias do Setor.
- Cada linha usa a **cor de acento que o card já tinha** (a mesma do ícone) — nenhuma paleta nova foi criada, então o visual continua coeso.
- A linha é curta e centralizada, com o degradê apagando nas pontas: de ponta a ponta num card largo ela viraria um borrão em vez de um detalhe.
- O brilho existe só no tema escuro. No claro ele sumiria no fundo branco e deixaria a linha com aspecto sujo, então lá fica só o traço, um pouco mais opaco pra não desaparecer.
- O botão de período selecionado também ganhou brilho no tema escuro.
- Incluídos também os cards **Desempenho por Marca** (azul, a mesma cor das barras do gráfico) e **Saldo das Contas de Anúncios** (verde, a mesma do KPI "Saldo Total").
- No card de Saldo, a rolagem horizontal saiu do card e passou a valer só para a tabela: como está no topo da borda, a linha era recortada pelo `overflow` — e, de quebra, o título e a descrição não rolam mais junto com a tabela.

---

## 0.50 — 2026-08-24

### Velocímetro dos KPIs virou gráfico de evolução
- Os cards de Investimento, Leads Gerados e CPL Médio trocaram o velocímetro por um **sparkline** com a evolução dia a dia da métrica no período selecionado.
- Motivo: o velocímetro desenhava a variação percentual num arco de −100% a +100%, uma escala sem sentido real (variação não tem teto) — crescer 150% e crescer 2000% deixavam o ponteiro no mesmo lugar, e +5% quase não mexia nele. Além disso ele repetia em desenho o número que já aparecia escrito logo abaixo, e no card de CPL o ponteiro era invertido de propósito, então a mesma posição significava coisas opostas em cards diferentes.
- O sparkline usa o mesmo espaço para mostrar o que o número sozinho não conta: se o resultado veio de uma evolução constante ou de um pico isolado.
- Sem custo de backend — reaproveita a série diária que o dashboard já recebia, e acompanha o filtro de período automaticamente.
- Dias sem lead não entram na linha do CPL (seriam divisão por zero); períodos com menos de dois dias mostram "sem dados no período"; e quando todos os dias têm o mesmo valor a linha fica no meio do quadro, lendo como "estável".

---

## 0.49 — 2026-08-24

### Instagram: 24 contas no lugar de 6, todas no alcance orgânico
- Cadastradas as 18 contas de Instagram que faltavam, cobrindo todos os portfólios do grupo (BYD, Hyundai, Jeep/Ram, Nissan, Toyota, Multimarcas, JLR, Denza) — antes só existiam as 5 do BMW/Consórcio mais a Acrediesel.
- Cada conta usa um **token de página**, que não expira — diferente do token pessoal das contas Jeep, isso não vira manutenção a cada 60 dias.
- A descoberta foi feita percorrendo os 13 portfólios empresariais; todas as 24 foram testadas lendo dados reais antes de serem gravadas.
- As 17 marcas que ainda não tinham conta vinculada foram ligadas às suas contas — o card de Alcance Orgânico passou de 7 para 23 cards, cobrindo todas as 24 marcas. O vínculo de cada uma foi conferido pelo nome do próprio perfil no Instagram (ex.: @ravieraram é "Raviera Ram Acre", não a de Rondônia).
- O card de Alcance Orgânico ficou recolhível, igual ao "Top 3 Melhores Anúncios": mostra 6 contas (duas linhas) e um botão "Ver todas (N)" / "Ver menos" — com mais de 20 contas, a lista inteira aberta empurrava o resto do dashboard para baixo demais.

### Sincronização segue rápida mesmo com 4x mais contas de Instagram
- Mesma separação de busca (paralela) e gravação (sequencial) que o Meta já usava, agora aplicada ao Instagram: a fase do Instagram ficou em ~30s em vez dos ~90s que seriam sequenciais.
- Tempo total da sincronização completa: ~97s, com 20 contas de anúncio e 24 de Instagram.
- Nova tentativa automática (3x, com espera crescente) para erros de sobrecarga momentânea do Meta — o "Please reduce the amount of data you're asking for", que passou a aparecer de vez em quando nas contas maiores depois que a busca voltou a ser paralela, e some sozinho ao repetir.

---

## 0.48 — 2026-08-24

### Desempenho: "Atualizar dados" ~4x mais rápido
- Sincronização completa caiu de mais de 5 minutos para cerca de 1 minuto e meio.
- Miniaturas de anúncios não são mais rebaixadas a cada sincronização: eram ~700 imagens (100 MB) baixadas de novo toda vez, mesmo já estando salvas no servidor — sozinho, isso respondia por cerca de 60% da demora. Como a chave usada (ID do anúncio, do post ou do link da notícia) identifica conteúdo que não muda, o arquivo já salvo é reaproveitado.
- Busca na API do Meta voltou a rodar em paralelo (5 contas por vez) mesmo no SQLite: agora a busca na rede (que não toca no banco) é separada da gravação, então só a gravação é feita uma conta de cada vez. Antes as duas andavam juntas, e no SQLite cada conta esperava a anterior inteira, tempo de rede incluído.

### Contas Jeep (Acrediesel) voltaram a sincronizar
- As 4 contas Jeep (Vilhena, Porto Velho, Ji-Paraná e Rio Branco) pertencem ao portfólio externo "DDM Stellantis", que concede acesso individual ao Felipe mas nunca ao usuário do sistema FEFO Integração — por isso ficaram de fora quando migramos para o token de sistema.
- Passam a usar um token pessoal separado (`META_ACCESS_TOKEN_PESSOAL`), aplicado só a essas 4 contas; as outras 16 continuam no token de sistema, que não expira.
- Atenção: esse token pessoal expira a cada ~60 dias e precisa ser gerado de novo pelo Explorador da API Graph. As demais contas não são afetadas quando isso acontece.

---

## 0.47 — 2026-08-04

### Novo nome: FEFO
- Renomeado de "Raviera Cockpit" para **FEFO — Fast Executive Follow-up & Overview**, em tudo que é visível pro usuário: tela de login, cabeçalho, rodapés, título da aba, documentação e guia de instalação.
- A expansão do nome ("Fast Executive Follow-up & Overview") passou a aparecer como subtítulo abaixo do nome, tanto na tela de login quanto no cabeçalho do dashboard.
- Nomes técnicos internos (pasta do projeto, repositório no GitHub, serviço no servidor) continuam usando "raviera"/"dashboard-raviera" — não foram alterados, pra não exigir reconfiguração do que o TI já vai instalar.

---

## 0.46 — 2026-08-04

### Suporte a PostgreSQL
- Aplicação agora suporta PostgreSQL além de SQLite — troca só a variável `DATABASE_URL` no `.env`, sem mudança de código (já usava SQLAlchemy, que abstrai isso).
- Driver `psycopg2-binary` adicionado às dependências.
- `pool_pre_ping` ativado na conexão do banco (evita erros de "conexão perdida" comuns em bancos gerenciados).
- Novo script `backend/migrate_to_postgres.py`: migra a estrutura e todos os dados do `raviera.db` atual pra um banco Postgres novo (preserva marcas, usuários e histórico já sincronizado).
- Guia de instalação atualizado com o passo a passo e a lista do que pedir pro time de desenvolvimento (host, banco, usuário/senha, SSL, acesso de rede).
- Pendente: rodar a migração de verdade assim que o time de dev passar os dados de acesso ao Postgres.

---

## 0.45 — 2026-08-03

### Deploy
- Toast de sucesso ao atualizar dados no Meta Ads, mostrando quantas contas foram sincronizadas.
- Script de atualização automática pro servidor (`deploy/auto-update.sh`): verifica a cada 5 minutos se tem versão nova no GitHub e, se tiver, atualiza e reinicia sozinho — o TI não precisa aplicar cada atualização manualmente depois da instalação inicial.
- Guia de instalação atualizado com o passo a passo desse recurso.

---

## 0.44 — 2026-08-03

Primeira versão numerada do projeto. Reúne a integração real com as APIs (Meta Ads, Google Ads, Instagram), o sistema de permissões por usuário e diversas correções de dados e performance.

### Integração de dados
- Sincronização real com Meta Ads (saldo, gasto, leads, criativos), Google Ads (orçamento, palavras-chave, localidades) e Instagram (seguidores, post em destaque).
- Corrigido saldo das contas do Meta aparecendo 100x maior que o real (a API devolve valores em centavos).
- Corrigida contagem duplicada de leads (o Meta reporta o mesmo evento em duas classificações diferentes).
- WhatsApp só conta como lead quando a campanha é de fato de Mensagens (antes contava como efeito colateral de campanhas de Cadastro).
- Corrigido filtro de campanha da conta "Jeep Ji-Paraná", que estava somando por engano uma campanha de "Porto Velho" hospedada na mesma conta.
- "Top 3 Melhores Anúncios por Marca" agora recalcula dinamicamente pelo período selecionado no dashboard (Mês Atual, Mês Anterior etc.), em vez de um valor fixo pré-calculado.
- Sincronização paralela (várias contas ao mesmo tempo) — tempo total caiu de vários minutos para cerca de 3 minutos. Trava de segurança contra sincronização "presa" por mais de 15 minutos.
- Sincronização automática diária às 06h, além do botão manual "Atualizar dados".
- Cache local de imagens (criativos, posts do Instagram, capas de notícias) — as miniaturas não quebram mais quando o link assinado do Meta expira.

### Funcionalidades novas
- Página "Informações Gerais" (funil de vendas, estatísticas de SAC, notícias do setor).
- Card "Notícias do Setor" (Quatro Rodas, Motor1, AutoPapo) — coleta automática 2x/dia e filtra por marca.
- Popup de detalhe do criativo ao clicar no ranking de anúncios.
- Velocímetro visual nos cards de Investimento, Leads Gerados e CPL Médio.

### Permissões e administração
- Sistema de permissões por usuário: Saldo, Investimento, Informações Gerais, Notícias do Setor — cada uma pode ser liberada ou escondida individualmente por usuário (admin sempre vê tudo).
- Painel de administração consolidado dentro do ícone de engrenagem.

### Identidade visual
- Renomeado de "Dashboard Raviera" para "Raviera Cockpit", com slogan "No controle de cada decisão."
- Logo oficial fixa (removida a opção de logo customizada).
- Clique na logo volta para a tela principal.
- Horário de "última atualização" corrigido (estava aparecendo nas horas UTC em vez do horário local) e passou a mostrar data + hora.

### Conhecido / pendente
- Google Ads: token de acesso expirado — as 14 contas não sincronizam até uma nova autorização ser gerada (não afeta Meta Ads, Instagram, funil ou notícias).
- SAC (Instagram/Facebook) ainda em modo demonstração, aguardando permissão do Meta para mensagens.
- Followize/Dealer Space: webhooks implementados, aguardando o domínio público para serem cadastrados no painel deles.
