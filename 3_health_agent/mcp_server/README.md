# Health MCP Server

MCP (Model Context Protocol) server that exposes Eduardo's health data warehouse and knowledge layer as structured tools for any Claude-based agent.

## Understanding MCP

If you have ever built a REST API so that a front-end application can fetch data from a back-end, MCP fills a similar role -- but for AI models instead of browsers. The Model Context Protocol is an open standard that lets an LLM discover and call external tools through a structured interface. The model receives a list of tool definitions (name, description, parameter schema), decides which tools to call based on the user's question, and sends back a structured request that the host application executes. The results are returned to the model, which can call more tools or produce a final answer. This is the "tool-use loop" that makes an AI agent more than a text generator.

Why does MCP matter when you could just build a REST API? The key advantage is write-once, use-anywhere. Once you wrap your functions as MCP tools, any MCP-compatible client -- Claude Code, Claude Desktop, Cowork, or a custom application -- can discover and use them without any client-side integration code. Compare this to REST APIs, where each client needs to know your endpoint URLs, authentication scheme, and response format. With the Anthropic SDK's native function calling, you get tool-use but your definitions are tightly coupled to that one SDK. MCP sits in between: it is a protocol, not an SDK feature, so it decouples your tools from any specific client.

In this project, you will also see a third approach: the Streamlit app bypasses MCP entirely and imports the tool functions as regular Python calls. This is simpler and faster for a single-application setup. The MCP server exists for interoperability -- so the same tools work from Claude Code, Cowork, or any future MCP client without rewriting anything.

> **Design Decision:** We chose MCP over a REST API because the tools are consumed exclusively by LLM-based clients, not by browsers or mobile apps. MCP's stdio transport means no HTTP server to manage, no authentication layer to build, and no port conflicts. The server runs as a subprocess of whatever client needs it. We also enforce a strict read-only design: every SQLite connection uses `?mode=ro`, and no tool can modify health data. The single exception -- the evidence caching tool -- writes only to an append-only citations file, never to the health database. This makes the entire tool layer safe to expose to an autonomous agent.

## Status

**All phases complete.** 13 tools implemented and registered (12 read-only data/knowledge tools + 1 evidence caching tool). 26 integration tests passing.

## Two Consumption Modes

The tool functions in `tools/` are consumed in two ways:

**1. Direct Python import (Streamlit app)** — The Streamlit chat at `app/health_chat.py` imports the tool functions directly (e.g., `from tools.database import get_body_composition_trend`) and calls them as regular Python functions. This is the primary runtime path. No MCP protocol is involved — the app manages the tool-use loop with the Claude API itself.

**2. MCP stdio transport (Claude Code / Cowork)** — The `server.py` entry point wraps the same functions behind the MCP protocol using stdio transport. Any MCP-compatible client can connect by spawning `python server.py` as a subprocess. This is the standard way to use the tools from Claude Code or Cowork.

Both modes execute the same underlying functions, which query `health.db` (read-only), parse `graph.json`, read `osi_semantic_model.yaml`, and access `correlations.json`.

## How a Tool Call Works (Runtime Detail)

When the Streamlit app or Claude Code calls a tool, here is what happens at the code level:

1. **Tool receives arguments** — e.g., `get_body_composition_trend(days=30)` receives a single integer.
2. **Tool opens the SQLite database in read-only mode** — using `sqlite3.connect("file:health.db?mode=ro", uri=True)`. This ensures the agent can never modify health data.
3. **Tool executes a SQL query** — each named tool has a specific query optimized for its purpose. For example, `get_body_composition_trend` queries `SELECT date, weight_kg, body_fat_pct, visceral_fat, muscle_mass_kg, bmr FROM body_composition WHERE date >= ? ORDER BY date`.
4. **Tool returns a Python dict or list** — the result is JSON-serializable. The Streamlit app renders it as a table, chart, or structured panel. The MCP server serializes it and sends it back via stdio.

For knowledge graph tools, the path is different: `get_knowledge_graph_neighbors(node)` loads `graph.json`, finds all edges connected to the requested node, and enriches each edge with `data_support` (Pearson r, sample size, confirmation status) and `lag_weeks` if available.

## Setup

### Prerequisites

- Python 3.10+
- The health database must exist at `1_health_data/database/health.db`
- The OSI semantic model must exist at `2_health_knowledge/osi_semantic_model.yaml`
- The knowledge graph must exist at `2_health_knowledge/knowledge_graph/graph.json`

### Install dependencies

```bash
cd 3_health_agent/mcp_server
pip install -r requirements.txt
```

### Run standalone (for testing)

```bash
python server.py
```

The server communicates via stdio (stdin/stdout). It will wait for MCP protocol messages on stdin.

### Connect to Claude (Cowork / Claude Code)

Add to your Claude MCP settings (`claude_desktop_config.json` or project `.mcp.json`):

```json
{
  "mcpServers": {
    "health": {
      "command": "python",
      "args": ["/full/path/to/3_health_agent/mcp_server/server.py"]
    }
  }
}
```

## Design Principles

- **Read-only.** SQLite opened in read-only mode (`?mode=ro`). No tool can modify data. The only exception is the evidence caching tool, which appends to the evidence directory (never touches health data).
- **Named tools for common queries, SQL for ad-hoc.** Named tools provide guardrails and optimized responses. `query_health_db` gives flexibility for edge cases but is limited to `SELECT` statements and 500 rows.
- **Knowledge-graph-aware.** Tools traverse the physiological knowledge graph for context, returning not just data but also the mechanistic relationships and empirical correlations from the patient's own measurements.
- **Structured JSON output.** Every tool returns a JSON-serializable dict with consistent error handling (`{"error": "..."}` on failure).

## Tools (13 total)

| # | Tool | Module | Purpose |
|---|------|--------|---------|
| 1 | `get_patient_context` | patient_context.py | Reads the OSI ai_context clinical briefing (goals, diagnoses, relationships, reference ranges) |
| 2 | `query_health_db` | database.py | Executes read-only SQL (500-row limit) |
| 3 | `get_body_composition_trend` | database.py | Weight, body fat %, visceral fat, muscle mass, BMR time series |
| 4 | `get_cpap_summary` | database.py | CPAP therapy compliance, AHI, sleep score |
| 5 | `get_latest_labs` | lab_tools.py | Latest biomarker values with previous value and delta |
| 6 | `get_flagged_labs` | lab_tools.py | All out-of-range results (high, low, below_detection) |
| 7 | `get_biomarker_history` | lab_tools.py | Full history for one biomarker (with fuzzy name matching) |
| 8 | `get_weekly_overview` | database.py | Cross-domain weekly summary (steps, stress, sleep, floors, body comp) |
| 9 | `get_activity_summary` | database.py | Monthly activity counts by type |
| 10 | `get_sleep_study_results` | database.py | Polysomnography data: AHI, SpO2, sleep architecture, microarousals |
| 11 | `get_knowledge_graph_neighbors` | knowledge_graph.py | Physiological connections for a node (with data_support and lag_weeks) |
| 12 | `get_correlations` | knowledge_graph.py | All 29 empirical Pearson correlations from Eduardo's data |
| 13 | `search_and_cache_evidence` | evidence.py | Cache PubMed results and log searches (append-only) |

## File Structure

```
mcp_server/
├── server.py              # Entry point — registers all 13 tools, runs stdio transport
├── config.json            # Server metadata and relative paths
├── requirements.txt       # Python dependencies (mcp, pyyaml)
├── README.md              # This file
└── tools/
    ├── __init__.py
    ├── patient_context.py # get_patient_context — reads osi_semantic_model.yaml ai_context block
    ├── database.py        # query_health_db + 5 named tools — all query health.db read-only
    ├── lab_tools.py       # 3 lab tools — query lab_results table with reference range comparison
    ├── knowledge_graph.py # 2 tools — load graph.json and correlations.json, traverse edges
    └── evidence.py        # 1 tool — read/write to evidence/citations.json (append-only)
```

## Dependencies

- `mcp` (MCP Python SDK) — server framework and stdio transport (only needed for MCP mode)
- `pyyaml` — for reading the OSI semantic model YAML
- `sqlite3` (stdlib) — database access in read-only mode
- `json` (stdlib) — knowledge graph, correlations, evidence cache
