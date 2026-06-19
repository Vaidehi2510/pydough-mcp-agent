"""
Minimal pydantic-ai agent connected to PyDough's MCP server.

Architecture:
  You (question)
      ↓
  [Python setup] open_session via MCP   ← no LLM needed for this
      ↓
  pydantic-ai Agent  [LLM #1: OpenRouter / Nemotron]
      ↓  calls ask_impl via MCP
  PyDough MCP Server (subprocess)
      ↓  LLM call
  PyDough LLM client  [LLM #2: Gemini 2.5 Flash]
      ↓
  SQLite (TPCH database)
      ↓
  DataFrame result back up the chain
"""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.mcp import MCPServerStdio

# ── LLM #1: the orchestrator ──────────────────────────────────────────────────
model = OpenAIChatModel(
    model_name=os.environ["OPENROUTER_MODEL"],
    provider=OpenAIProvider(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    ),
)

# ── Paths ─────────────────────────────────────────────────────────────────────
REPO = Path(__file__).parent / "pydough-ce" / "pydough-analytics"
DB_URL = f"sqlite:///{REPO / 'data' / 'databases' / 'TPCH.db'}"
METADATA_PATH = str(REPO / "data" / "metadata" / "TPCH_graph.json")

# ── MCP server ────────────────────────────────────────────────────────────────
pydough_mcp = MCPServerStdio(
    command=sys.executable,
    args=["-c", "from pydough_analytics.mcp.server import main; main()"],
    env={
        **os.environ,
        "GOOGLE_API_KEY": os.environ["GOOGLE_API_KEY"],
        "GOOGLE_GENAI_USE_VERTEXAI": "false",
    },
)

# ── Agent ─────────────────────────────────────────────────────────────────────
# The session is pre-opened by Python (below), so the agent only needs to:
#   1. call ask_impl with the session_id and the question
#   2. call close_session_impl with the session_id
# This avoids the model having to pass a correct file path.
agent = Agent(
    model=model,
    mcp_servers=[pydough_mcp],
    system_prompt="""You are a data analytics assistant.
A database session is already open. You will be given a session_id and a question.

Your job — two steps only:
1. Call ask_impl with the session_id and the question exactly as given.
2. Call close_session_impl with the session_id.

Then report the result. Show the rows returned and the SQL generated.
If the response has an exception field that is not null, report that clearly instead.
Do not call any other tools.
""",
)


async def run(question: str) -> None:
    async with agent.run_mcp_servers():
        # ── Pre-setup: open session directly via MCP (no LLM involved) ───────
        # We call open_session ourselves so the model never has to pass file paths.
        print("Opening PyDough session...")
        session_result = await pydough_mcp.direct_call_tool(
            "open_session_impl",
            {
                "database_url": DB_URL,
                "db_name": "TPCH",
                "graph_name": "TPCH",
                "metadata_path": METADATA_PATH,
                "provider": "google",
                "model": os.environ.get("PYDOUGH_GEMINI_MODEL", "gemini-2.5-flash"),
            },
        )
        session_id = session_result["session_id"]
        print(f"Session opened: {session_id}")

        # ── Agent run: just ask + close ───────────────────────────────────────
        print(f"\nQuestion: {question}")
        print("=" * 60)

        result = await agent.run(
            f"session_id: {session_id}\nquestion: {question}"
        )

    print("\nAgent answer:")
    print(result.output)


if __name__ == "__main__":
    question = "Which nation has the most customers? Show the top 5 nations by customer count."
    asyncio.run(run(question))
