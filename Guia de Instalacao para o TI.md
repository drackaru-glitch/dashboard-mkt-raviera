# Guia de Instalação — FEFO (para o TI)

> Material pra equipe de TI hospedar o FEFO num subdomínio da empresa. Os nomes técnicos (pasta do projeto, repositório, serviço systemd, etc.) continuam usando "raviera"/"dashboard-raviera" internamente (nome do projeto quando começou) — só o nome exibido pro usuário é "FEFO".
> Dúvidas técnicas sobre este guia: fale com Felipe (responsável pelo projeto).
>
> **Versão deste guia: 0.59** (o número da versão instalada aparece no rodapé do próprio sistema, e o histórico de mudanças de cada versão fica em `CHANGELOG.md` na raiz do repositório).

---

## 0. Antes de começar: conhecido/pendente nesta versão

- **Google Ads** agora sincroniza com dados reais, inclusive o saldo de cada conta. Pra isso o `.env` precisa trazer as 5 variáveis `GOOGLE_ADS_*` (o Felipe já envia preenchidas). Se um dia o Google recusar o token (erro `invalid_grant`, que aparece como alerta no sino do painel), o token novo é gerado **no computador do Felipe** (`backend/gerar_token_google.py`, que abre o navegador) e só o valor de `GOOGLE_ADS_REFRESH_TOKEN` é trocado no `.env` do servidor — não é preciso gerar nada no servidor.
- **SAC (Instagram/Facebook)** ainda em modo demonstração — depende de uma permissão extra do Meta que ainda não foi liberada.
- Isso não impede a instalação nem afeta Meta Ads, Instagram orgânico, Funil/Informações Gerais ou Notícias do Setor, que já funcionam com dados reais.

---

## 1. O que é esta aplicação

- **Backend**: API em Python (FastAPI), banco de dados SQLite (arquivo único), sem dependências externas de infraestrutura (não usa Redis, filas, etc.).
- **Frontend**: um único arquivo HTML (`frontend/index.html`) com React carregado via CDN — não tem build (webpack/vite/npm), o próprio backend serve esse arquivo direto.
- **Porta interna**: a aplicação roda na porta `8000` (via Uvicorn). Em produção, essa porta **não deve ficar exposta direto pra internet** — um proxy reverso (Nginx) na frente cuida do HTTPS e repassa pra ela.
- **Importante — rodar com um único processo**: a aplicação tem um agendador interno (sincroniza sozinha às 06h todo dia). Se o Uvicorn for configurado com `--workers 2` (ou mais) achando que isso melhora performance, o agendador roda em dobro/triplo e sincroniza a mesma coisa várias vezes ao mesmo tempo. Os arquivos prontos deste guia (`deploy/dashboard-raviera.service`, `deploy/Dockerfile`) já rodam com um processo só — não adicione `--workers` a eles.
- O código também está num repositório Git **privado**: `https://github.com/drackaru-glitch/dashboard-mkt-raviera`. Por ser privado, o servidor só consegue clonar com uma credencial (deploy key somente leitura). Se isso não for conveniente, use o **pacote offline (pen drive)** descrito na seção 3-B — ele traz tudo e não depende do GitHub.

---

## 2. Requisitos do servidor

| Item | Requisito |
|---|---|
| Sistema operacional | Linux (Ubuntu/Debian recomendado) — evitar Windows, tivemos instabilidade rodando lá durante o desenvolvimento |
| Python | 3.12 ou superior |
| Memória/CPU | Bem leve — 1 vCPU / 1 GB RAM já é suficiente |
| Acesso | SSH com um usuário que possa instalar pacotes (sudo) |
| Rede | Porta 443 (HTTPS) liberada de entrada; a porta 8000 fica só interna (`127.0.0.1`) |
| Subdomínio | Ex: `dashboard.gruporaviera.com.br`, com DNS (registro A) apontando pro IP do servidor |
| Certificado HTTPS | Let's Encrypt via Certbot (grátis) resolve bem, a não ser que a empresa já tenha um certificado wildcard próprio |

---

## 3. Quais arquivos sobem, e como

### Opção A: `git clone` direto no servidor (exige acesso ao repositório privado)

O repositório é privado, então o servidor precisa de uma credencial de **somente leitura**. O jeito mais seguro é uma *deploy key*: gerar uma chave SSH no servidor (`ssh-keygen -t ed25519`), e o Felipe cadastrá-la em GitHub → repositório → Settings → Deploy keys (sem marcar "Allow write access"). Depois:

```bash
cd /opt
git clone git@github.com:drackaru-glitch/dashboard-mkt-raviera.git
```

Isso já traz a estrutura certa. **Só que dois arquivos importantes não vêm pelo Git (de propósito, por segurança)** e precisam ser transferidos separadamente, por um canal seguro (não por e-mail/chat aberto):

| Arquivo | O que é | Como obter |
|---|---|---|
| `backend/.env` | Credenciais reais (tokens do Meta, Google Ads, chave do webhook do Followize, segredo do login) | Peça pro Felipe te enviar o conteúdo desse arquivo diretamente (ele já existe configurado) |
| `backend/raviera.db` | Banco de dados com as marcas, contas, usuários e histórico já cadastrados | Peça pro Felipe te enviar esse arquivo também — **evita ter que recadastrar as 24 marcas do zero** |

Se preferir começar do zero (banco vazio, sem as marcas já cadastradas), pule o `raviera.db` — a aplicação cria um banco novo sozinha na primeira vez que rodar, e um usuário admin inicial é criado pelo script `seed.py` (passo 4.4).

### Opção B: pacote offline (pen drive), sem GitHub

O Felipe entrega uma pasta `FEFO-para-o-TI` com: `fefo-codigo-v0.59.bundle` (o código com o histórico de versões), `fefo-codigo-v0.59.zip` (o mesmo código, sem histórico), este guia e o arquivo `LEIA-ME`. O `.env` e o `raviera.db` vão separados, por outro canal seguro.

```bash
cd /opt
git clone /caminho/do/pendrive/fefo-codigo-v0.59.bundle dashboard-mkt-raviera
cd dashboard-mkt-raviera
git branch --show-current   # deve mostrar "main"
```

Se preferir sem Git, descompacte o `.zip` em `/opt/dashboard-mkt-raviera`. Daí em diante o servidor segue igual (passos 4.3 em diante). Sem GitHub, **a atualização automática (`auto-update.sh`) não funciona** — as versões novas chegam por um novo `.bundle` (seção 7, "Atualizar sem GitHub").

### Se não for usar Git (upload manual via SFTP/zip)

Suba exatamente esta estrutura:

```
dashboard-mkt-raviera/
├── backend/
│   ├── app/                  ← pasta inteira (código-fonte)
│   ├── requirements.txt
│   ├── seed.py
│   ├── .env                  ← enviado separadamente (não fica no zip do código)
│   └── raviera.db             ← enviado separadamente, se for migrar os dados existentes
└── frontend/
    └── index.html
```

**NÃO suba**: `backend/.venv/` (ambiente virtual — é recriado no servidor), `backend/__pycache__/`, `backend/*.log`, nem a pasta `.git/` (desnecessária fora do fluxo de clone).

---

## 4. Passo a passo (Ubuntu/Debian)

### 4.1 Instalar dependências do sistema

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3-pip nginx certbot python3-certbot-nginx git
```

### 4.2 Obter o código

Use a Opção A ou a Opção B da seção 3 e entre na pasta do projeto:

```bash
cd /opt/dashboard-mkt-raviera
```

### 4.3 Criar ambiente virtual e instalar dependências Python

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

### 4.4 Configurar as credenciais (`.env`) e o banco de dados

- Coloque o arquivo `.env` (recebido do Felipe separadamente) dentro de `backend/.env`.
- Se recebeu o `raviera.db` já pronto, coloque em `backend/raviera.db` — os dados existentes (marcas, usuários, histórico) são carregados automaticamente.
- Se for começar do zero (banco vazio), rode:
  ```bash
  .venv/bin/python seed.py
  ```
  Isso cria o primeiro usuário administrador, usando `ADMIN_EMAIL`/`ADMIN_PASSWORD` definidos no `.env`.

### 4.4-alt Alternativa: usando PostgreSQL em vez de SQLite

Se o padrão da empresa for PostgreSQL, a aplicação já suporta isso nativamente — só muda a variável `DATABASE_URL` no `.env`:

```bash
# em vez de: DATABASE_URL=sqlite:///./raviera.db
DATABASE_URL=postgresql://usuario:senha@host:5432/nome_do_banco
```

O driver (`psycopg2-binary`) já está no `requirements.txt`. Duas situações:

- **Banco vazio**: não precisa fazer mais nada — a aplicação cria a estrutura de tabelas sozinha na primeira vez que rodar, e depois é só rodar `seed.py` (passo acima) pra criar o admin inicial.
- **Migrando os dados já existentes** (recomendado, evita recadastrar as 24 marcas): com o `.env` já apontando pro Postgres e o `raviera.db` recebido do Felipe dentro de `backend/`, rode:
  ```bash
  cd backend
  .venv/bin/python migrate_to_postgres.py
  ```
  O script cria a estrutura no Postgres e copia todos os dados do `raviera.db` pra lá. Confira a saída — ele avisa quantas linhas foram migradas por tabela. **Não rode esse comando duas vezes no mesmo banco Postgres** (duplicaria os dados); se precisar rodar de novo, esvazie o banco Postgres antes.

O que pedir pro time de desenvolvimento (dono do Postgres da empresa):
- Host/endereço e porta (padrão `5432`)
- Nome do banco de dados (pode ser um banco novo dedicado a esta aplicação, ou pedir pra criarem um)
- Usuário e senha com permissão de criar tabelas nesse banco (não precisa ser superusuário)
- Se a conexão exige SSL (`?sslmode=require` no final da `DATABASE_URL`) — comum em bancos gerenciados
- Confirmar que o servidor onde a aplicação vai rodar tem acesso de rede até o Postgres (liberação de firewall/VPC, se for banco interno da empresa)

### 4.5 Testar rodando manualmente (antes de virar serviço)

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Em outro terminal, confirme que responde:

```bash
curl -i http://127.0.0.1:8000/
```

Deve retornar `200 OK` com o HTML do painel. Depois, `Ctrl+C` pra parar — o próximo passo faz isso rodar como serviço permanente.

### 4.6 Configurar como serviço permanente (systemd)

Use o arquivo pronto em `deploy/dashboard-raviera.service` deste repositório (ajuste os caminhos se o projeto não estiver em `/opt/dashboard-mkt-raviera`, e o `User=` pro usuário do sistema que vai rodar):

```bash
sudo cp deploy/dashboard-raviera.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable dashboard-raviera
sudo systemctl start dashboard-raviera
sudo systemctl status dashboard-raviera
```

A partir daqui, a aplicação reinicia sozinha se cair ou se o servidor reiniciar.

### 4.7 Configurar o subdomínio (DNS)

No provedor de DNS da empresa, crie um registro **A** (ou CNAME) para o subdomínio escolhido (ex: `dashboard.gruporaviera.com.br`) apontando pro IP público do servidor.

### 4.8 Configurar o proxy reverso (Nginx) + HTTPS

Use o arquivo pronto em `deploy/nginx-dashboard-raviera.conf` (troque o nome do subdomínio dentro dele antes):

```bash
sudo cp deploy/nginx-dashboard-raviera.conf /etc/nginx/sites-available/dashboard-raviera
sudo ln -s /etc/nginx/sites-available/dashboard-raviera /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# gera o certificado HTTPS automaticamente e já ajusta o nginx:
sudo certbot --nginx -d dashboard.gruporaviera.com.br
```

### 4.9 Verificação final

- Acesse `https://dashboard.gruporaviera.com.br` no navegador — deve aparecer a tela de login do painel.
- Confirme que `http://` (sem "s") redireciona automaticamente pra `https://` (o Certbot configura isso).
- Teste o login com o usuário admin existente (ou o criado pelo `seed.py`).

---

## 5. Alternativa: Docker

Se a equipe de TI preferir containers em vez de systemd direto no servidor, tem um `Dockerfile` pronto em `deploy/Dockerfile`. Repare que ainda é necessário o Nginx (ou outro proxy) na frente pra cuidar do HTTPS — o container só expõe a aplicação na porta 8000.

```bash
docker build -f deploy/Dockerfile -t dashboard-raviera .
docker run -d --name dashboard-raviera -p 8000:8000 \
  --env-file backend/.env \
  -v dashboard_raviera_db:/app/backend \
  --restart always \
  dashboard-raviera
```

---

## 6. Depois de publicado: registrar os webhooks do Followize

Assim que o domínio estiver no ar com HTTPS funcionando, avise o Felipe — ele vai te passar 3 URLs (com um token de segurança já embutido) pra cadastrar no painel do Followize/Dealer Space, em Configurações → Integrações → Webhook. Formato geral:

```
https://dashboard.gruporaviera.com.br/webhooks/followize/lead-criado?token=...
https://dashboard.gruporaviera.com.br/webhooks/followize/proposta-submetida?token=...
https://dashboard.gruporaviera.com.br/webhooks/followize/finalizacao?token=...
```

---

## 7. Manutenção básica

| Ação | Comando |
|---|---|
| Ver logs em tempo real | `journalctl -u dashboard-raviera -f` |
| Reiniciar a aplicação | `sudo systemctl restart dashboard-raviera` |
| Atualizar o código (nova versão) | `cd /opt/dashboard-mkt-raviera && sudo git pull && sudo systemctl restart dashboard-raviera` |
| Ver qual versão está rodando | Olhar o rodapé do sistema no navegador (ex.: "v0.47"), ou `cat /opt/dashboard-mkt-raviera/VERSION` no servidor |
| Backup do banco (SQLite) | Copiar o arquivo `backend/raviera.db` periodicamente (é só um arquivo, backup simples) |
| Backup do banco (Postgres) | Segue a rotina de backup padrão do Postgres da empresa (`pg_dump`) — não é responsabilidade desta aplicação, é a mesma política usada pros outros bancos internos |

### Como funcionam as atualizações (versões)

Cada entrega relevante do projeto vira uma versão nova (0.44, 0.45, 0.46...), registrada em `CHANGELOG.md` na raiz do repositório e commitada/enviada ao GitHub. Pra atualizar o servidor pra última versão publicada, o comando é sempre o mesmo:

```bash
cd /opt/dashboard-mkt-raviera
sudo git pull
sudo systemctl restart dashboard-raviera
```

Duas coisas pra ficar de olho antes de rodar isso:
- **Confira o `CHANGELOG.md`** da nova versão — raramente, uma mudança de banco de dados exige um comando extra (o próprio changelog avisa quando isso acontece; se não avisar, é só `git pull` + reiniciar mesmo).
- O `backend/.env` e `backend/raviera.db` **não fazem parte do `git pull`** (ficam de fora do repositório de propósito) — uma atualização normal nunca mexe neles.

### Atualizar sem GitHub (pacote offline)

Quando o Felipe avisar que há versão nova, ele entrega um arquivo `fefo-codigo-vX.YY.bundle` (e o `CHANGELOG.md` atualizado). No servidor:

```bash
cd /opt/dashboard-mkt-raviera
sudo git pull /caminho/do/pendrive/fefo-codigo-vX.YY.bundle main
sudo systemctl restart dashboard-raviera
```

O `.env` e o `raviera.db` continuam intocados, como na atualização normal.

### Atualização automática (recomendado, só com acesso ao GitHub)

Como quem mantém o projeto (Felipe, junto com a Claude) não tem acesso ao servidor de produção, o ideal é o **servidor mesmo verificar sozinho** se tem versão nova, em vez de alguém do TI precisar rodar o `git pull` manualmente toda vez. Tem um script pronto em `deploy/auto-update.sh` que faz isso.

Configuração (uma vez só, na instalação):

```bash
cd /opt/dashboard-mkt-raviera
chmod +x deploy/auto-update.sh

# libera o restart do serviço sem pedir senha, só pra esse comando específico:
echo "raviera ALL=(ALL) NOPASSWD: /bin/systemctl restart dashboard-raviera" \
  | sudo tee /etc/sudoers.d/raviera-auto-update

# agenda no cron do usuário que roda o serviço (ex.: "raviera"), rodando a cada 5 minutos:
crontab -e
# adicione a linha:
# */5 * * * * /opt/dashboard-mkt-raviera/deploy/auto-update.sh >> /var/log/raviera-auto-update.log 2>&1
```

A partir daí, sempre que uma versão nova for publicada no GitHub, o servidor puxa e reinicia sozinho em até 5 minutos — ninguém precisa entrar no servidor pra isso. Pra acompanhar: `tail -f /var/log/raviera-auto-update.log`.

Se a equipe de TI preferir manter controle manual sobre quando cada atualização entra no ar, é só não configurar esse cron — nesse caso, seguir o comando manual da tabela acima quando o Felipe avisar que tem versão nova.

---

## 8. Checklist resumido pra copiar/colar

- [ ] Servidor Linux provisionado (SSH liberado, porta 443 aberta)
- [ ] Subdomínio criado e DNS apontando pro servidor
- [ ] Python 3.12+, Nginx e Certbot instalados
- [ ] Fuso horário do servidor em `America/Campo_Grande` (`sudo timedatectl set-timezone America/Campo_Grande`) — a sincronização automática roda às 06h pelo relógio do servidor
- [ ] Servidor com saída pra internet liberada (HTTPS 443) para: `graph.facebook.com`, `googleads.googleapis.com`, `oauth2.googleapis.com`, `nominatim.openstreetmap.org` e os sites de notícias (`quatrorodas.abril.com.br`, `motor1.uol.com.br`, `autopapo.com.br`)
- [ ] Código no servidor em `/opt/dashboard-mkt-raviera` (clone com deploy key, `.bundle` ou `.zip`)
- [ ] `.env` e `raviera.db` recebidos do Felipe por canal seguro e colocados em `backend/`
- [ ] Ambiente virtual criado e dependências instaladas
- [ ] Serviço systemd configurado e rodando (`systemctl status dashboard-raviera`)
- [ ] Nginx configurado e certificado HTTPS emitido
- [ ] Painel acessível em `https://dashboard.gruporaviera.com.br`
- [ ] Rodapé do sistema mostrando a versão esperada (ex.: "v0.47")
- [ ] Atualização automática configurada (`deploy/auto-update.sh` + cron) — opcional, mas recomendado
- [ ] Webhooks do Followize cadastrados (depois de confirmar que o domínio está no ar)
