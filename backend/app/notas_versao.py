"""Texto curto pra notificação do sino quando uma versão nova sobe — separado do
CHANGELOG.md de propósito: o changelog é técnico e detalhado (pra quem mexe no código), a
notificação é uma ou duas frases pra quem só usa o painel. Escrito à mão ao fechar cada
versão; versão sem entrada aqui usa o texto genérico (ver `app.main._checar_nova_versao`).
"""

NOTAS_VERSAO: dict[str, str] = {
    "0.79": (
        "Venda agora conta no mês em que fechou, e não no mês em que o lead entrou: vale no Funil, "
        "na Jornada, na Árvore e em Redes Sociais. As vendas de dezembro do Followize já aparecem."
    ),
    "0.78": (
        "As 4 Jeep agora mandam as etapas dos leads para um conjunto de dados próprio, \"FEFO – CRM "
        "Jeep\", ligado às contas delas. Assim ele aparece no Rastreamento dos anúncios da Jeep."
    ),
    "0.77": (
        "O FEFO já sabe devolver ao Meta as etapas dos leads de formulário (lead, simulação, test "
        "drive e venda), no conjunto de dados \"FEFO – CRM\". Ainda desligado: liga quando o Felipe aprovar."
    ),
    "0.76": (
        "A sincronização parou de buscar os comentários do Instagram (a tela deles saiu na 0.75), "
        "o que deixa a atualização um pouco mais leve."
    ),
    "0.75": (
        "Aba Redes Sociais nova: investimento em Visitas ao perfil, visitas, leads da bio, simulação, "
        "test drive, vendas, custo por lead e por venda, e os seguidores dia a dia (novos, perdas, "
        "saldo, custo por seguidor e total)."
    ),
    "0.74": (
        "A leitura das etiquetas da Letalk agora começa pelos leads mais novos: simulação e test drive "
        "do mês corrente aparecem mais rápido, sem esperar a fila dos leads antigos."
    ),
    "0.73": (
        "Árvore de Leads de cara nova, no estilo do painel: resumo do período em cartões, quadrados "
        "com barrinhas de simulação, test drive e venda, ligações curvas e trilha pra voltar a qualquer nível."
    ),
    "0.72": (
        "Nova aba Árvore de Leads: clique em Leads e vá abrindo marca, origem, por onde entrou e "
        "atendente, com quantidade e conversão em cada passo. A aba Informações Gerais saiu (as "
        "notícias seguem na aba Meta Ads). Botão \"Nota fiscal\" na frente do saldo de cada conta "
        "do Meta, e a Jornada passa a saber quem atendeu bem mais clientes."
    ),
    "0.71": (
        "O funil e a Jornada agora contam também quem chamou no WhatsApp pelos links da Letalk "
        "(bio do Instagram, anúncios de WhatsApp, Google Meu Negócio), e não só quem preencheu "
        "formulário. Novo filtro de canal no topo das duas telas."
    ),
    "0.70": (
        "Nova aba Jornada do Cliente: o caminho Lead → Simulação → Test drive → Venda com quantos "
        "chegaram em cada etapa, quanto custou, quanto tempo levou e onde os clientes ficaram parados. "
        "Mostra também quem atendeu cada cliente (pela Letalk) e a ficha de cada um, com a jornada dele "
        "passo a passo."
    ),
    "0.69": (
        "Funil de Leads agora exporta: botão PDF (gráficos e tabela da tela, em A4 deitado, já no "
        "tema claro) e botão Excel (todos os leads do período e da marca escolhida, com contato, "
        "campanha, anúncio e as etapas de cada um)."
    ),
    "0.68": (
        "Tabela de saldo das contas alinhada: números à direita, espaço entre as colunas, "
        "fôlego em dias com vírgula (16,9 dias) e títulos de coluna mais curtos."
    ),
    "0.67": (
        "Desempenho por Marca mais claro: as barras deixaram de parecer progresso até um limite "
        "e ganharam a coluna de custo por lead (CPL) de cada marca."
    ),
    "0.66": (
        "Nova meta de leads no topo do Meta Ads: quantos leads já vieram no mês, quanto falta para "
        "os 4.500, onde deveríamos estar hoje e para onde o ritmo leva no fim do mês. A meta pode "
        "ser alterada em Configurações → Metas."
    ),
    "0.65": (
        "Gráficos mais fáceis de ler: investimento e leads em dois painéis, com os valores do dia "
        "ao passar o mouse ou o dedo; ranking de marcas em barras com o número escrito. Clicar num "
        "aviso do sino abre a aba certa já filtrada na marca. Telas de carregamento e de erro com "
        "\"Tentar de novo\". CPL com centavos, \"Fôlego (dias)\" no lugar de Runway e selo nos "
        "quadros fixos em 30 dias."
    ),
    "0.64": (
        "Visual novo de navegação: as abas agora ficam visíveis no topo. A marca e o período "
        "escolhidos valem para todas as abas e ficam no link — dá para dar F5 ou mandar o link para "
        "alguém abrir na mesma tela. Cores fixas: azul é sempre investimento, âmbar é sempre lead e "
        "vermelho só aparece quando há alerta de verdade."
    ),
    "0.63": (
        "Meta Ads mostra de onde veio cada lead: formulário, site ou WhatsApp (embaixo de Leads "
        "Gerados e passando o mouse no número de leads de cada marca). Funil de Leads: cards com a "
        "variação contra o mês anterior. Corrigido: Ram Acre e Ram "
        "Rondônia estavam com campanhas trocadas; Land Rover Vitória e Denza ganharam o histórico "
        "de novembro."
    ),
    "0.62": (
        "Correções de números: período personalizado incluía um dia a menos; CPL sem lead agora "
        "aparece \"—\" (antes R$ 0 em verde); dias sem gasto aparecem como zero no gráfico; Meta "
        "passou a ler todos os anúncios das contas grandes. Funil: etiqueta antiga da Letalk não "
        "conta mais pra lead novo. Saiu o funil de demonstração de Informações Gerais. Backup "
        "diário automático do banco."
    ),
    "0.61": (
        "Funil de Leads com visual novo, mais limpo: Lead → Simulação → Test drive → Venda, com a "
        "conversão entre etapas. Saiu o \"Não respondeu\". Novo aviso no sino quando a leitura da "
        "Letalk parar. Corrigido: venda em \"Faturamento\" não conta mais como venda."
    ),
    "0.60": (
        "Novo: aba Funil de Leads — Lead → Simulação → Test drive → Venda por marca, campanha e "
        "anúncio, com mês fechado ou fiscal (26 a 26), pizza de origem e a ficha de cada lead com a "
        "prova de onde ele veio. Leads dos formulários do Meta entram de hora em hora; simulação e "
        "test drive vêm das etiquetas da Letalk. Land Rover Vitória e Denza viraram marcas."
    ),
    "0.59": (
        "Novo: tabela Comparativo por Marca (aparece ao escolher Comparativo), relatório do dia "
        "anterior guardado no histórico, edição de marcas em Configuração e alerta de saldo por conta. "
        "Corrigido: os dias de saldo das contas que várias marcas dividem (BMW, Ram) estavam maiores "
        "que o real, e o total de saldo somava a mesma conta mais de uma vez."
    ),
    "0.58": (
        "Novo: diagnóstico de campanha (lupa ao lado de cada marca) e 4 notificações novas — "
        "alta performance, aprendizado travado, públicos sobrepostos e orçamento subutilizado. "
        "Corrigido: BMW Auto Dourados e Motorrad Dourados estavam com dados zerados há semanas "
        "por um filtro desatualizado."
    ),
}
