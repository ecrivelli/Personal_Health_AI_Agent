# Module 3: health_agent — "What should we do"

## What You'll Learn

This module is where data and knowledge become a conversation. By studying it, you will learn how to build an AI agent that uses tools to gather information and reason about it, rather than just generating text. Specifically, you will see how to implement a tool-use loop (the cycle of sending a question to an LLM, receiving tool call requests, executing them, and returning results until the model has enough information to answer), how to design and expose tools via the Model Context Protocol (MCP), how to write a system prompt that shapes clinical reasoning behavior, how to use few-shot examples so the LLM follows complex multi-step workflows, and how to surface the agent's reasoning process transparently to the user.

Most people think of AI as a chatbot that generates text. An AI agent is something more: it is an LLM that can decide to use tools -- query a database, traverse a knowledge graph, search the literature -- and then incorporate the results into its reasoning before responding. The agent does not just predict the next token; it plans which information it needs, gathers it through structured tool calls, and synthesizes an answer grounded in real data. This module implements exactly that pattern: a health analytics agent that reasons across multiple data domains by orchestrating 13 tools through a clinical reasoning workflow.

The conversational layer. Last in the logical sequence: use the data and knowledge to interact with Eduardo. Owns the tool layer (13 tools querying both lower modules), the Streamlit chat interface, the standalone CLI agent, the clinical reasoning system prompt, and few-shot examples.

## Status

All implementation phases complete. 13 tools operational, 26 integration tests passing, Streamlit chat with reasoning transparency live.

## Two Interfaces

The agent can be used through two interfaces. Both use the same 13 tools and the same system prompt — they differ in how they communicate with Claude.

### Streamlit Chat (primary — recommended)

A browser-based chat at `http://localhost:8501` that shows the agent's full reasoning process. When you ask a question, Claude calls tools to gather data, and each tool call appears inline as an expandable panel with inputs, outputs, timing, and structured data tables (charts for body composition, highlighted rows for flagged labs, network diagrams for knowledge graph traversals).

The Streamlit app calls the Claude API directly using the Anthropic Python SDK and executes tools as local Python function calls. This is simpler and more reliable than the MCP subprocess approach.

```bash
cd app/
streamlit run health_chat.py
```

**How the tool-use loop works in the Streamlit app:**

1. Your question is sent to the Claude API along with 12 tool definitions (JSON schemas describing each tool's name, purpose, and parameters).
2. Claude decides which tools to call and returns `stop_reason: "tool_use"` with one or more tool call blocks.
3. The app executes each tool as a Python function (querying SQLite, parsing the knowledge graph, reading the OSI model) and sends the results back to Claude.
4. Claude may call more tools or return a final text answer. The loop repeats until Claude has enough information.
5. Each tool call is rendered inline in the chat with an expandable panel showing the structured data.

The function `chat_with_claude()` in `health_chat.py` implements this loop. The `TOOL_DISPATCH` dictionary maps tool names to their Python functions. The `TOOL_DEFINITIONS` list provides the JSON schemas that Claude reads to decide what to call.

### Standalone CLI (alternative)

An interactive terminal agent built on the Claude Agent SDK. It starts the MCP server as a subprocess and communicates via stdio. Supports `--physician` mode for technical clinical output formatted for Dra. Mariza's review.

```bash
cd agent/
python standalone_agent.py                           # Interactive mode
python standalone_agent.py "How is my weight?"       # Single question
python standalone_agent.py --physician "Lab flags"   # Physician mode
```

Note: The Claude Agent SDK may have API instability. If the CLI agent doesn't work, use the Streamlit interface instead.

## Contents

```
3_health_agent/
├── app/                               # Streamlit chat interface (primary UI)
│   ├── health_chat.py                 #   Chat app with reasoning transparency
│   └── run.bat                        #   Windows launch script
│
├── mcp_server/                        # Tool layer: 13 tools for health data access
│   ├── server.py                      #   MCP server entry point (stdio transport)
│   ├── config.json                    #   Server metadata and relative paths
│   ├── requirements.txt               #   Python dependencies (mcp, pyyaml)
│   └── tools/                         #   Tool modules
│       ├── patient_context.py         #     get_patient_context (OSI ai_context)
│       ├── database.py                #     query_health_db + 5 named query tools
│       ├── lab_tools.py               #     get_latest_labs, get_flagged_labs, get_biomarker_history
│       ├── knowledge_graph.py         #     get_knowledge_graph_neighbors, get_correlations
│       └── evidence.py                #     search_and_cache_evidence (PubMed caching)
│
├── agent/                             # Standalone CLI agent (alternative UI)
│   ├── standalone_agent.py            #   Interactive + single-question + physician mode
│   ├── test_sdk.py                    #   SDK connection diagnostic
│   └── .env                           #   API key (git-ignored)
│
├── prompts/                           # Prompt engineering
│   ├── system_prompt.md               #   8-step clinical reasoning workflow
│   ├── tool_usage_guide.md            #   Decision tree for tool selection
│   └── examples/                      #   Few-shot reasoning examples
│       ├── lab_interpretation.md      #     Orient → gather → reason → synthesize
│       ├── body_comp_analysis.md      #     90-day trend analysis with correlations
│       └── evidence_search.md         #     Literature search with PMID citations
│
├── tests/
│   └── test_integration.py            #   26 tests: 13 tools + 4 write-rejection + 6 scenarios
│
└── implementation_plan.md             #   Phased roadmap (all phases complete)
```

## Key Files Explained

**`app/health_chat.py`** — The main application. Contains the tool-use loop (`chat_with_claude`), the tool dispatcher (`TOOL_DISPATCH`), the tool definitions for the Claude API (`TOOL_DEFINITIONS`), and the Streamlit UI with rendering functions for each tool type (knowledge graph, labs, body composition, CPAP, etc.). At ~550 lines, this is the largest single file in the module.

**`mcp_server/server.py`** — The MCP protocol wrapper. Registers the same 13 tools for consumption by MCP-compatible clients (Claude Code, Cowork). Uses stdio transport. The Streamlit app does NOT use this file — it imports the tool functions directly from the `tools/` modules.

**`prompts/system_prompt.md`** — The clinical reasoning instructions that shape Claude's behavior. Defines the 8-step workflow (orient, gather, reason, compare, correlate, search, synthesize, caveat), interaction style, active clinical goals, and safety boundaries. This is sent as the `system` parameter in every API call.

## Physician Mode

Both interfaces support a physician toggle that appends instructions to the system prompt:

- Technical medical language, no lay explanations
- Raw values with SI units and reference ranges
- Inline PMID citations (e.g., "consistent with PMID:38908268")
- Knowledge graph reasoning paths shown explicitly
- Structured as: Assessment → Data → Mechanism → Evidence → Recommendation
- Output formatted for Dra. Mariza Matheus Crivelli's review

## Dependencies

Reads from both Module 1 (`1_health_data/` via SQL queries against `health.db`) and Module 2 (`2_health_knowledge/` via YAML/JSON file reads of `osi_semantic_model.yaml`, `graph.json`, `correlations.json`, `citations.json`).

Python packages: `streamlit`, `anthropic`, `pandas`, `pyyaml`, `mcp` (for the MCP server only), `claude-agent-sdk` (for the CLI agent only), `python-dotenv`.

## When This Module Changes

New interaction patterns, new tools, new reasoning workflows, UI improvements, or switching interfaces. The data and knowledge layers are unaffected — this module is a consumer of Modules 1 and 2.
