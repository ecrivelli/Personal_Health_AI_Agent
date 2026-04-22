This folder is Eduardo Crivelli's personal health analytics project for evidence-based weight loss and cardiometabolic risk reduction, designed as a reference architecture for building a personal health AI agent on top of structured data, a semantic layer, and a knowledge graph.

## Educational purpose

This project doubles as an educational resource for data scientists and AI engineers learning to build knowledge-grounded AI agents. The markdown files throughout the project include "What You'll Learn" sections, "Design Decision" callouts, and concept explanations aimed at beginners who know Python and ML basics but are new to semantic layers, knowledge graphs, MCP, and agent tool-use patterns. When editing documentation, preserve these educational elements.

## Three-module architecture

The project is split into three numbered modules that follow the logical data flow. Each module depends only on the ones before it: `3_health_agent/` -> `2_health_knowledge/` -> `1_health_data/`.

- `1_health_data/` — **Module 1: "What happened."** Raw and cleaned data, medical test PDFs, SQLite database (17 tables, 6 views), schema, loader script, and query helpers. Changes when a new data source is added.
- `2_health_knowledge/` — **Module 2: "What does it mean."** OSI v2.0 semantic model with populated ai_context (tool_mapping, reasoning_patterns), physiological knowledge graph (127 nodes, 129 edges with data_support and lag_weeks), 29 empirical correlations, reference ranges, and PubMed evidence cache (40+ citations). Changes when medical understanding evolves.
- `3_health_agent/` — **Module 3: "What should we do."** Streamlit chat interface with reasoning transparency (`app/health_chat.py`), MCP server (13 tools exposing data + knowledge), system prompt, clinical reasoning workflow, few-shot examples, standalone CLI agent with physician mode, and 26 integration tests. The Streamlit app implements a tool-use loop: it sends questions to the Claude API with tool definitions, Claude requests tool calls, the app executes them as local Python functions, and sends results back until Claude has enough data to answer. Changes when the interaction model evolves.

Supporting folders:

- `reports/` — Generated analysis reports (.docx) and charts (.png)

## Runtime architecture

The primary interface is the Streamlit chat (`3_health_agent/app/health_chat.py`). It uses the Anthropic Python SDK to communicate with the Claude API (`claude-sonnet-4-6`). Tools are executed locally as Python function calls against `health.db`, `graph.json`, `osi_semantic_model.yaml`, and `correlations.json`. No health data leaves the machine for tool execution. The MCP server (`3_health_agent/mcp_server/server.py`) wraps the same functions for use with Claude Code or Cowork via stdio transport.

## Data sources

Raw data lives in `1_health_data/raw/` organized by source: `cpap/` (ResMed myAir), `garmin/` (Garmin Connect), `scale/` (FitDays), `supplementation/`, and `surgeries/`. Cleaned CSVs in `1_health_data/cleaned/` feed the database via `scripts/load_csv.py`.

## Guidelines

- Always check `2_health_knowledge/osi_semantic_model.yaml` for the AI context block before clinical reasoning
- Follow the clinical reasoning workflow in `3_health_agent/prompts/system_prompt.md`
- New reports go in `reports/`, new medical source PDFs go in `1_health_data/medical_tests/`
- New raw data exports go in `1_health_data/raw/{source}/`
- Use snake_case for all new file and folder names
- The agent is read-only — never modify the database directly
- To reload data: run `python 1_health_data/scripts/load_csv.py` (incremental) or `--full` (rebuild)
- When editing markdown files, preserve educational elements: "What You'll Learn" sections, `> **Design Decision:**` callouts, concept explanations, and "About This Example" introductions in few-shot prompt files
