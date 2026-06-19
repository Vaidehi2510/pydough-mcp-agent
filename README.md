# pydough-mcp-agent

A minimal prototype showing a [pydantic-ai](https://ai.pydantic.dev/) agent connected to [PyDough](https://github.com/bodo-ai/pydough-ce)'s MCP server.

**Goal:** Verify the MCP path works end-to-end before integrating PyDough into a larger agent.

## Architecture

```
You (question)
    ↓
pydantic-ai Agent  [LLM #1: OpenRouter free model]
    ↓  MCP protocol over stdio
PyDough MCP Server (subprocess)
    ↓  LLM call
PyDough LLM client  [LLM #2: Gemini 2.5 Flash]
    ↓
SQLite (TPCH sample database)
    ↓
Result back up the chain
```

Two LLMs are involved:
- **LLM #1** (orchestrator): decides which MCP tools to call and in what order
- **LLM #2** (translator): converts your English question into PyDough/SQL code

## Setup

### 1. Clone this repo and pydough-ce

```bash
git clone https://github.com/Vaidehi2510/pydough-mcp-agent
cd pydough-mcp-agent

# Clone PyDough separately (not included in this repo)
git clone https://github.com/bodo-ai/pydough-ce
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
pip install -e "pydough-ce/pydough-analytics[mcp]"
```

> **Note:** `fastmcp==1.0.0` is pinned intentionally. pydough-analytics was written for fastmcp 0.x/1.x; newer versions (3.x) have a breaking API change.

### 3. Download the TPCH sample database

```bash
mkdir -p pydough-ce/pydough-analytics/data/databases
curl -L https://github.com/lovasoa/TPCH-sqlite/releases/download/v1.0/TPC-H.db \
     -o pydough-ce/pydough-analytics/data/databases/TPCH.db
```

### 4. Generate database metadata

```bash
cd pydough-ce/pydough-analytics
pydough-analytics generate-json \
  --url "sqlite:///data/databases/TPCH.db" \
  --graph-name TPCH \
  --json-path ./data/metadata/TPCH_graph.json
cd ../..
```

### 5. Configure API keys

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

You need two free API keys:
- **Google AI Studio** (for Gemini): [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
- **OpenRouter** (for the orchestrator): [openrouter.ai/keys](https://openrouter.ai/keys)

### 6. Run it

```bash
python main.py
```

## What you should see

```
Opening PyDough session...
Session opened: <uuid>

Question: Which nation has the most customers? Show the top 5 nations by customer count.
============================================================

Agent answer:
(rows from the TPCH database + the SQL that was generated)
```

## Key files

| File | Purpose |
|---|---|
| `main.py` | The pydantic-ai agent — read this to understand how MCP connections work |
| `requirements.txt` | Python dependencies |
| `.env.example` | Template for API keys |
| `pydough-ce/` | PyDough repo (gitignored — clone separately) |

## What this proved

- pydantic-ai can launch a FastMCP server as a subprocess and discover its tools automatically
- Tool calls flow correctly over the MCP stdio protocol
- PyDough's LLM client (Gemini) can translate natural language to PyDough/SQL from inside an MCP tool
- The two-LLM architecture (orchestrator + specialist) works in practice
