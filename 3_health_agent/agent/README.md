# Health Agent — Standalone CLI

One of the most valuable architectural patterns in agent development is separating your tools from your interface. This project demonstrates this by providing two completely different front-ends -- a browser-based Streamlit chat and this terminal-based CLI -- that share the same 13 tools, the same system prompt, and the same underlying data. The Streamlit app is better for visual exploration (it renders charts, tables, and expandable reasoning panels), while the CLI is better for scripting, piping output to other programs, or quick one-off questions from the terminal. Because the tools are defined once in `mcp_server/tools/`, adding a new tool automatically makes it available in both interfaces. If you ever build your own agent, think about this separation early: your tool layer should not know or care which UI is calling it.

Interactive CLI agent that consumes the Health MCP Server independently of the Streamlit interface. Built on the Claude Agent SDK.

**Note:** The Claude Agent SDK is relatively new and may have API changes between versions. If you encounter issues, use the Streamlit chat interface (`app/health_chat.py`) instead — it uses the stable Anthropic Python SDK and provides the same tools with a richer UI.

## How It Differs from the Streamlit App

Both interfaces use the same 13 tools, the same system prompt, and the same underlying data. The difference is in how they communicate with Claude:

- **Streamlit app** → calls the Claude API directly via the `anthropic` Python package, executes tools as Python function calls, renders results in the browser with charts and tables.
- **Standalone CLI** → uses the Claude Agent SDK, which starts the MCP server (`server.py`) as a subprocess and communicates via stdio. Output is plain text in the terminal.

The Streamlit app is recommended for most users because it shows the full reasoning chain visually. The CLI is useful for scripting, piping output, or quick terminal queries.

## Setup

### 1. Install dependencies

```bash
pip install claude-agent-sdk python-dotenv anyio

# Also install MCP server dependencies
pip install -r ../mcp_server/requirements.txt
```

### 2. Set your API key

Create a `.env` file in this directory:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Run

```bash
# Interactive mode
python standalone_agent.py

# Single question
python standalone_agent.py "How is my weight trending?"

# Physician mode (for Dra. Mariza's review sessions)
python standalone_agent.py --physician "What are my current lab flags?"
```

### Diagnostic

If the agent doesn't return anything, run the diagnostic script first:

```bash
python test_sdk.py
```

This checks: API key loaded → SDK imports work → basic Claude query succeeds.

## Physician Mode

The `--physician` flag appends instructions to the system prompt that adjust output for clinical review:

- Technical medical language, no lay explanations
- Raw values with SI units and reference ranges
- Inline PMID citations
- Knowledge graph reasoning paths shown
- Structured as: Assessment → Data → Mechanism → Evidence → Recommendation

## Architecture

The standalone agent starts the MCP server as a subprocess and communicates via stdio. It loads the system prompt from `prompts/system_prompt.md` and has access to all 13 MCP tools.

```
standalone_agent.py
    │
    ├── Loads: ../prompts/system_prompt.md
    ├── Starts: ../mcp_server/server.py (subprocess via Claude Agent SDK)
    │       └── Queries: health.db, graph.json, correlations.json, osi_semantic_model.yaml
    └── Uses: Claude API via Agent SDK (claude-sonnet-4-6)
```

The Agent SDK manages the tool-use loop internally — it sends the prompt to Claude, intercepts tool_use responses, routes them to the MCP server subprocess, collects results, and feeds them back to Claude until the model produces a final text answer. This is the same loop that `health_chat.py` implements explicitly in its `chat_with_claude()` function, but abstracted away by the SDK.
