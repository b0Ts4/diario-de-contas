# FinanZap Monorepo

Este repositorio agora esta separado em duas partes:

- `server/`: backend atual (FastAPI + WhatsApp + Agno + PostgreSQL)
- `client/`: dashboard web para visualizar gastos, estatisticas e graficos

## Estrutura

- `server`: API do bot FinanZap, webhooks WhatsApp e endpoints de dashboard
- `client`: aplicacao React (Vite) com interface em tonalidade rosa

## Como rodar (desenvolvimento)

1. Backend:

```bash
cd server
pip install -r requirements.txt
python main.py
```

2. Frontend:

```bash
cd client
npm install
npm run dev
```

Por padrao:
- API: `http://localhost:4000`
- Dashboard: `http://localhost:5173`

Se precisar mudar a URL da API no frontend, crie `client/.env` baseado em `client/.env.example`.

## Isolamento por usuario

O dashboard usa o `phone_number` da query na URL para filtrar os dados.

1. Configure no `server/.env`:

```env
DASHBOARD_PUBLIC_URL=https://seu-client.up.railway.app
```

2. O bot envia o link de dashboard no WhatsApp a cada registro:

`https://seu-client.up.railway.app?phone_number=5511999999999`

## Labels por operacao

Depois de cada registro, o bot:

1. envia mensagem motivacional;
2. compartilha o link do dashboard;
3. pergunta se o usuario quer atribuir label na venda;
4. se nao houver labels, cria a label informada e ja vincula;
5. se houver labels, mostra numeradas e atribui pela opcao escolhida.

## Endpoints do dashboard

- `GET /dashboard/overview?days=30&phone_number=5511999999999`
- `GET /dashboard/by-category?days=30&phone_number=5511999999999`
- `GET /dashboard/daily-series?days=30&phone_number=5511999999999`
- `GET /dashboard/recent?limit=12&phone_number=5511999999999`
- `GET /dashboard/users?phone_number=5511999999999`
