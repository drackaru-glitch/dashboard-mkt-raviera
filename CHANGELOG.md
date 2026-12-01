# Changelog — FEFO

Registro de versões do projeto. Uma versão nova é criada a cada conjunto de alterações relevantes, ou ao final de cada dia de trabalho.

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
