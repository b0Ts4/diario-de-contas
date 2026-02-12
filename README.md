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

## Endpoints do dashboard

- `GET /dashboard/overview?days=30&user_id=1`
- `GET /dashboard/by-category?days=30&user_id=1`
- `GET /dashboard/daily-series?days=30&user_id=1`
- `GET /dashboard/recent?limit=12&user_id=1`
- `GET /dashboard/users`
