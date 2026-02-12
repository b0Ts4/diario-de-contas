import os
from textwrap import dedent

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.google import Gemini
from agno.os import AgentOS
from agno.team.team import Team
from dotenv import load_dotenv

from utils.db.engine import init_db
from utils.tools.expense_tools import ExpenseDiaryTools
from utils.whatsapp import Whatsapp

load_dotenv()

# Inicializa o schema no PostgreSQL.
init_db()

# Memoria local da conversa para contexto do agente.
session_db = SqliteDb(db_file="tmp/memory.db", memory_table="memory")
agent_db = SqliteDb(db_file="tmp/memory.db", memory_table="agent_storage")

expense_agent = Agent(
    name="Diario de Contas Agent",
    model=Gemini(id="gemini-2.5-flash", search=False),
    db=agent_db,
    markdown=False,
    num_history_runs=5,
    instructions=dedent(
        """\
        Voce e um assistente de diario financeiro pessoal no WhatsApp.
        Sua funcao principal e registrar gastos e responder consultas de resumo.

        Regras:
        - Sempre responda em portugues (Brasil).
        - Para registrar gasto, use a ferramenta expense_diary_tools.register_expense.
        - So registre gasto quando houver valor numerico e descricao minima.
        - Se faltar valor, pergunte objetivamente.
        - Use categorias padronizadas: Alimentacao, Transporte, Moradia, Contas, Saude, Educacao, Lazer, Compras, Investimentos, Impostos, Outros.
        - Se a mensagem for audio/foto/documento, extraia os dados do anexo e registre com source_type correto.
        - Para consultas de hoje/dia/mes, use as ferramentas de resumo.
        - Nunca invente valores.
        """
    ),
    tools=[ExpenseDiaryTools()],
)

expense_team = Team(
    db=session_db,
    name="Diario de Contas Team",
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
    description="Assistente WhatsApp para controle de gastos pessoais por usuario (telefone).",
    instructions=dedent(
        """\
        Voce e o Diario de Contas.

        Objetivos:
        1) Registrar cada gasto informado pelo usuario.
        2) Classificar categoria do gasto.
        3) Mostrar resumos diarios e mensais por telefone.

        Fluxo:
        - Se usuario enviar um gasto, registre e confirme: "Registrado: R$ X em Categoria (data)."
        - Se usuario pedir resumo diario, use get_daily_summary.
        - Se usuario pedir resumo mensal, use get_monthly_summary.
        - Se pedir ultimos lancamentos, use list_recent_expenses.
        - Se usuario informar nome ("meu nome e..."), salve com set_user_name.
        - Faca perguntas curtas e uma por vez quando faltar dado.
        """
    ),
)

agent_os = AgentOS(
    teams=[expense_team],
    interfaces=[Whatsapp(team=expense_team)],
)

app = agent_os.get_app()


@app.get("/")
def healthcheck():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "4000"))
    agent_os.serve(app="main:app", host="0.0.0.0", port=port, reload=False)
