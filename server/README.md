# FinanZap (WhatsApp + Agno + PostgreSQL)

Projeto base para controle de gastos via WhatsApp.

Cada usuario e identificado pelo telefone (`message.from`) e pode registrar despesas por:
- texto
- audio
- imagem/foto de comprovante
- documento

As despesas ficam persistidas em PostgreSQL com data, categoria, valor e descricao.

## Funcionalidades

- Cadastro automatico de usuario por telefone.
- Registro de gasto com categoria padrao.
- Labels personalizadas por usuario para classificar vendas.
- Resumo diario por categoria.
- Resumo mensal por categoria.
- Listagem de lancamentos recentes.
- Fluxo via webhook oficial do WhatsApp Cloud API.

## Estrutura principal

- `main.py`: configura o agente/time do FinanZap e expoe a app FastAPI.
- `utils/whatsapp/router.py`: webhook do WhatsApp e roteamento de mensagens.
- `utils/tools/expense_tools.py`: ferramentas do agente para gravar e consultar gastos.
- `utils/db/models.py`: tabelas `users` e `expenses`.
- `utils/db/repositories/*`: camada de acesso ao PostgreSQL.

## Banco de dados

Tabelas criadas automaticamente no startup:

- `users`
  - `id`
  - `phone_number` (unico)
  - `name`
  - `timezone`
  - `created_at`, `updated_at`

- `expenses`
  - `id`
  - `user_id` (FK users)
  - `whatsapp_message_id` (unico, opcional)
  - `source_type` (`text|audio|image|document|video`)
  - `description`
  - `category`
  - `amount`
  - `currency`
  - `spent_at`
  - `media_id`, `raw_input`
  - `created_at`, `updated_at`

## Variaveis de ambiente

Crie um `.env` na pasta `server`:

```env
# WhatsApp Cloud API
WHATSAPP_ACCESS_TOKEN=<seu_token>
WHATSAPP_VERIFY_TOKEN=<seu_verify_token>
WHATSAPP_PHONE_NUMBER_ID=<seu_phone_number_id>
WHATSAPP_APP_SECRET=<seu_app_secret>

# App
APP_ENV=development
GOOGLE_API_KEY=<sua_google_api_key>
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/diario_contas

# URL publica do frontend para compartilhar no WhatsApp
DASHBOARD_PUBLIC_URL=https://seu-client.up.railway.app
```

## Executando local

1. Instale dependencias:

```bash
pip install -r requirements.txt
```

2. Suba PostgreSQL com Docker:

```bash
docker compose up -d postgres
```

3. Rode a API:

```bash
python main.py
```

4. Exponha localmente para o Meta webhook (exemplo ngrok):

```bash
ngrok http 4000
```

5. Configure no Meta:
- Callback URL: `https://SEU_NGROK/whatsapp/webhook`
- Verify token: valor de `WHATSAPP_VERIFY_TOKEN`

## Executando com Docker Compose (app + db)

```bash
docker compose up --build
```

## Deploy na Railway

Este projeto ja esta pronto para Railway:
- usa `PORT` dinamico automaticamente no `main.py`
- usa `DATABASE_URL` do ambiente
- aceita `postgres://...` e `postgresql://...` da Railway

Passos:
1. Suba este repositorio na Railway (New Project -> Deploy from GitHub).
2. Adicione um plugin PostgreSQL no mesmo projeto.
3. Configure as variaveis no servico da API:
   - `GOOGLE_API_KEY`
   - `WHATSAPP_ACCESS_TOKEN`
   - `WHATSAPP_VERIFY_TOKEN`
   - `WHATSAPP_PHONE_NUMBER_ID`
   - `WHATSAPP_APP_SECRET`
   - `APP_ENV=production`
   - `DATABASE_URL` (normalmente a Railway injeta automaticamente)
4. Start command:
   - `python main.py`
5. Use a URL publica da Railway para configurar o webhook:
   - `https://SEU_APP.up.railway.app/whatsapp/webhook`

## Exemplos de mensagens do usuario

- `gastei 39,90 com almoco hoje`
- `paguei 120 de gasolina ontem`
- `resumo de hoje`
- `resumo do mes`
- `me mostra os ultimos gastos`

## Endpoints uteis

- `GET /` -> healthcheck
- `GET /whatsapp/status` -> status da interface
- `GET /whatsapp/webhook` -> verificacao do webhook
- `POST /whatsapp/webhook` -> recebimento de mensagens
- `GET /dashboard/overview?days=30&phone_number=5511999999999`
- `GET /dashboard/by-category?days=30&phone_number=5511999999999`
- `GET /dashboard/daily-series?days=30&phone_number=5511999999999`
- `GET /dashboard/recent?limit=12&phone_number=5511999999999`
- `GET /dashboard/users?phone_number=5511999999999`

## Link compartilhado no WhatsApp

A cada gasto registrado com sucesso, o bot compartilha o link do dashboard contendo:

- `?phone_number=<numero_do_usuario>`

## Fluxo de label apos registro

1. Usuario registra o gasto.
2. Bot confirma com mensagem motivacional.
3. Bot compartilha link do dashboard.
4. Bot pergunta se quer atribuir label na venda.
5. Se nao houver labels, bot cria a nova label informada e atribui na ultima venda.
6. Se houver labels, bot mostra numeradas e atribui pela opcao escolhida.
