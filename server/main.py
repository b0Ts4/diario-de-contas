import os
from pathlib import Path
from textwrap import dedent

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.google import Gemini
from agno.os import AgentOS
from agno.team.team import Team
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

from utils.api import dashboard_router
from utils.db.engine import init_db
from utils.tools.expense_tools import ExpenseDiaryTools
from utils.whatsapp import Whatsapp

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
MEMORY_DB_PATH = BASE_DIR / "tmp" / "memory.db"
MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Inicializa o schema no PostgreSQL.
init_db()

# Memoria local da conversa para contexto do agente.
session_db = SqliteDb(db_file=str(MEMORY_DB_PATH), memory_table="memory")
agent_db = SqliteDb(db_file=str(MEMORY_DB_PATH), memory_table="agent_storage")

expense_agent = Agent(
    name="FinanZap Agent",
    model=Gemini(id="gemini-2.5-flash", search=False),
    db=agent_db,
    markdown=False,
    num_history_runs=5,
    instructions=dedent(
        """\
        Voce e o FinanZap, um assistente de diario financeiro pessoal no WhatsApp.
        Sua funcao principal e registrar gastos e responder consultas de resumo.

        Regras:
        - Sempre responda em portugues (Brasil).
        - Se nao souber o nome do usuario, peca apenas o nome antes de qualquer outra acao.
        - Para registrar gasto, use a ferramenta expense_diary_tools.register_expense.
        - So registre gasto quando houver valor numerico e descricao minima.
        - Se o usuario informar uma data sem ano, assuma sempre o ano atual.
        - Se faltar valor, pergunte objetivamente.
        - Use categorias padronizadas: Alimentacao, Transporte, Moradia, Contas, Saude, Educacao, Lazer, Compras, Investimentos, Impostos, Outros.
        - Se a mensagem for audio/foto/documento, extraia os dados do anexo e registre com source_type correto.
        - Para consultas de hoje/dia/mes, use as ferramentas de resumo.
        - Sempre que registrar gasto com sucesso:
          1) Inclua uma mensagem motivacional (use motivational_message retornada pela ferramenta).
          2) Inclua o link do painel que vier em dashboard_url.
          3) Pergunte se o usuario quer atribuir uma label a essa venda.
        - Se o usuario quiser label e ainda nao tiver nenhuma:
          1) Peca o nome da label.
          2) Use assign_label_to_last_expense para criar e atribuir.
        - Se o usuario ja tiver labels:
          1) Use list_labels.
          2) Mostre as labels numeradas.
          3) Pergunte o numero e use assign_label_to_last_expense_by_index.
        - Responda com tom amigavel e mensagens mais agradaveis com emojis apropriados.
        - Nunca invente valores.
        """
    ),
    tools=[ExpenseDiaryTools()],
)

expense_team = Team(
    db=session_db,
    name="FinanZap Team",
    model=Gemini(id="gemini-2.5-flash"),
    markdown=False,
    reasoning=False,
    enable_agentic_memory=True,
    enable_user_memories=True,
    add_history_to_context=True,
    num_history_runs=5,
    share_member_interactions=True,
    show_members_responses=False,
    members=[expense_agent],
    description="Assistente WhatsApp FinanZap para controle de gastos pessoais por usuario (telefone).",
    instructions=dedent(
        """\
        Voce e o FinanZap.

        Objetivos:
        1) Registrar cada gasto informado pelo usuario.
        2) Classificar categoria do gasto.
        3) Mostrar resumos diarios e mensais por telefone.

        Fluxo:
        - Sempre garanta que ja sabe o nome do usuario. Se nao souber, pergunte primeiro e aguarde o nome.
        - Se usuario enviar um gasto, registre e confirme com mensagem amigavel e emojis.
        - Se o usuario informar uma data sem ano, assuma sempre o ano atual.
        - Toda confirmacao de registro deve conter mensagem motivacional e o link do dashboard.
        - Logo apos confirmar registro, pergunte se o usuario quer atribuir label nessa venda.
        - Se o usuario quiser label e nao tiver labels salvas, peca o nome e crie/atribua.
        - Se o usuario quiser label e ja tiver labels salvas, liste numeradas e peca o numero para atribuir.
        - Se usuario pedir resumo diario, use get_daily_summary.
        - Se usuario pedir resumo mensal, use get_monthly_summary.
        - Se pedir ultimos lancamentos, use list_recent_expenses.
        - Se usuario informar nome ("meu nome e..."), salve com set_user_name.
        - Faca perguntas curtas e uma por vez quando faltar dado.
        - Prefira mensagens visualmente agradaveis com emojis sem exagero.
        """
    ),
)

agent_os = AgentOS(
    teams=[expense_team],
    interfaces=[Whatsapp(team=expense_team)],
)

app = agent_os.get_app()
app.include_router(dashboard_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def healthcheck():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "4000"))
    agent_os.serve(app="main:app", host="0.0.0.0", port=port, reload=False)
