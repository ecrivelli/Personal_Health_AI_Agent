# Architecture Proposal: Health Agent with Semantic Data Access

This is the original design proposal that preceded the implementation of the health agent. It is preserved here because design documents like this one reveal something that finished code cannot: the reasoning behind every architectural choice, the alternatives that were considered, and the constraints that shaped the final design. If you are planning your own AI agent project, reading a proposal like this before looking at the implementation will help you understand not just what was built, but why it was built that way. Pay particular attention to how each layer of the existing data stack is evaluated for agent readiness and how the gap analysis leads directly to the implementation roadmap.

> **Design Decision:** MCP (Model Context Protocol) was chosen as the tool-serving layer because it decouples the tool definitions from any specific agent runtime. The same MCP server works with Claude Code, Cowork, and a standalone Agent SDK application -- write the tools once, consume them from anywhere. This is a critical architectural choice: if the tools had been hard-coded into a single interface, every new consumption pattern would require rewriting them. MCP also enforces a clean contract between the agent and the data layer, making it straightforward to test tools independently, swap out the underlying database, or add new tools without modifying existing ones.

## The Vision

Transform the Health Data Warehouse from a passive data store that produces reports into an interactive, agent-accessible platform. An AI agent should be able to query Eduardo's health database, traverse the knowledge graph, read the semantic model, search for new medical evidence, and carry on an informed clinical conversation — all autonomously.

The project should serve as a polished reference architecture showing how a personal analytics agent can be built on top of structured data, a semantic layer, and a knowledge graph.

---

## What Exists Today

The project already has strong foundations:

| Layer | What's there | How the agent will use it |
|-------|-------------|--------------------------|
| **SQLite database** | 17 tables, 6 analytical views | Agent queries directly via SQL |
| **OSI semantic model** | Datasets, measures, dimensions, relationships, ai_context | Agent reads this first to understand the domain |
| **Knowledge graph** | 127 nodes, 129 edges with mechanisms and evidence levels | Agent traverses to reason about physiological chains |
| **Correlations** | 29 Pearson r values from actual patient data | Agent cites empirical evidence, not just theory |
| **Reference ranges** | 60+ biomarkers with optimal and standard ranges | Agent flags out-of-range values and explains clinical significance |
| **Query helpers** | 10 Python functions wrapping common analytical queries | Agent calls these as structured tools |
| **PubMed MCP** | Already connected — search_articles, get_full_text_article, find_related_articles | Agent searches for new evidence on demand |

What's **missing** is the glue: a way for the agent to call into these resources as tools, and a system prompt that teaches it how to reason clinically.

---

## Proposed Architecture

### C4 Level 1 — System Context (Target State)

```
                    ┌──────────────┐
                    │   Eduardo    │
                    │   (Patient)  │
                    └──────┬───────┘
                           │ converses with
                           ▼
                    ┌──────────────┐
                    │ Health Agent │◄──── Dra. Mariza reviews
                    │  (Claude)   │      reports & trends
                    └──────┬───────┘
                           │ uses tools
              ┌────────────┼────────────┐
              ▼            ▼            ▼
     ┌────────────┐ ┌───────────┐ ┌──────────┐
     │ Health MCP │ │ PubMed    │ │ Cowork / │
     │ Server     │ │ MCP       │ │ Agent SDK│
     │ (local)    │ │ (remote)  │ │ runtime  │
     └────────────┘ └───────────┘ └──────────┘
           │
    ┌──────┴──────┐
    ▼             ▼
┌────────┐  ┌──────────┐
│health.db│  │OSI model │
│+ graph  │  │+ ranges  │
└────────┘  └──────────┘
```

### What Changes — Layer by Layer

---

### 1. New: MCP Server (`3_health_agent/mcp_server/`)

This is the central new component. An MCP (Model Context Protocol) server exposes the health database as structured tools that any Claude-based agent can call.

**Why MCP?** Because it works with both Cowork (today) and a standalone Agent SDK application (tomorrow), without changing the tool definitions. One server, two consumers.

#### Proposed Tools

| Tool | Purpose | Returns |
|------|---------|---------|
| `get_patient_context` | Reads the OSI ai_context block — the clinical briefing | Structured YAML text with goals, diagnoses, relationships, correlations, reference ranges |
| `query_health_db` | Executes a read-only SQL query against health.db | JSON rows (with a 500-row safety limit) |
| `get_body_composition_trend` | Weight, body fat, visceral fat, muscle mass over a date range | JSON time series |
| `get_latest_labs` | Latest value for each biomarker, with previous value and delta | JSON with flags |
| `get_flagged_labs` | All out-of-range lab results | JSON with clinical significance |
| `get_biomarker_history` | Full history for a named biomarker | JSON time series |
| `get_weekly_overview` | Combined steps, stress, sleep, body comp for recent weeks | JSON from v_weekly_summary |
| `get_activity_summary` | Activity counts and durations by type over recent months | JSON |
| `get_knowledge_graph_neighbors` | All physiological connections for a given node | JSON with mechanism, evidence level, direction of effect |
| `get_correlations` | Empirical Pearson correlations from actual patient data | JSON with r values and sample sizes |
| `get_sleep_study_results` | Polysomnography data including AHI, SpO2, sleep architecture | JSON |

The `query_health_db` tool gives the agent flexibility for ad-hoc questions, while the named tools provide guardrails and optimized responses for common queries.

**Read-only by design.** The MCP server opens SQLite in read-only mode (`?mode=ro`). No tool can insert, update, or delete data. Data ingestion remains a separate, controlled pipeline.

#### Implementation

The server is a Python script using the MCP Python SDK (`mcp` package). It runs locally, communicates over stdio, and requires no network access — the database is a local file.

```
3_health_agent/mcp_server/
├── server.py              # MCP server entry point
├── tools/
│   ├── patient_context.py # Reads OSI YAML ai_context
│   ├── database.py        # SQL query tools (read-only)
│   ├── knowledge_graph.py # Graph traversal tools
│   └── lab_tools.py       # Lab-specific query tools
├── config.json            # Server metadata and tool descriptions
└── README.md              # How to install and connect the server
```

#### Connecting to Cowork

After building the server, it gets registered as a local MCP in Claude's settings. Eduardo then has all tools available in any Cowork conversation about health.

#### Connecting to Agent SDK (future)

The same MCP server can be consumed by a standalone Python agent built with the Claude Agent SDK:

```python
from claude_code_sdk import Agent
agent = Agent(
    model="claude-sonnet-4-6",
    mcp_servers=["./3_health_agent/mcp_server/server.py"],
    system_prompt=open("agent/system_prompt.md").read()
)
```

---

### 2. New: Agent Configuration (`agent/`)

The agent needs clinical reasoning instructions that go beyond the raw OSI ai_context. This is a system prompt engineered specifically for a health analytics agent.

```
agent/
├── system_prompt.md       # Clinical reasoning instructions
├── tool_usage_guide.md    # When and how to use each tool
└── examples/              # Few-shot examples for the agent
    ├── lab_interpretation.md
    ├── body_comp_analysis.md
    └── evidence_search.md
```

#### System Prompt Design

The system prompt should teach the agent a clinical reasoning workflow:

1. **Orient** — read patient context (`get_patient_context`) to understand goals, active diagnoses, and key relationships
2. **Gather** — query relevant data using the appropriate tools
3. **Reason** — interpret results using the knowledge graph (physiological chains) and empirical correlations (what the data actually shows)
4. **Compare** — check values against reference ranges (standard AND integrative-medicine optimal)
5. **Search** — when reasoning leads to a question the data can't answer, search PubMed for current evidence
6. **Synthesize** — combine data findings with external evidence into an actionable clinical insight
7. **Caveat** — always state confidence level and recommend discussing significant findings with the physician

This workflow makes the agent's reasoning transparent and auditable — a key requirement for a health application.

---

### 3. Enhanced: OSI Semantic Model

The OSI model is already strong. Two additions make it agent-ready:

**a) Tool mapping annotations.** Add a `tools` section to the YAML that maps each dataset/measure to the MCP tool that queries it. This lets the agent auto-discover which tool to call for a given question.

```yaml
ai_context:
  tool_mapping:
    body_composition: "get_body_composition_trend"
    lab_results: "get_latest_labs, get_biomarker_history"
    weekly_summary: "get_weekly_overview"
    knowledge_graph: "get_knowledge_graph_neighbors"
    correlations: "get_correlations"
    sleep_studies: "get_sleep_study_results"
    ad_hoc: "query_health_db"
```

**b) Reasoning hints.** Expand the ai_context instructions with explicit reasoning patterns:

```yaml
ai_context:
  reasoning_patterns:
    - trigger: "weight plateau despite caloric deficit"
      check: ["sleep quality", "stress level", "cortisol", "thyroid function", "OSA treatment compliance"]
      explanation: "Metabolic adaptation, sleep disruption, and HPA axis activation can stall weight loss"
    - trigger: "visceral fat increasing while total weight stable"
      check: ["muscle mass trend", "activity level", "insulin resistance markers"]
      explanation: "Possible sarcopenic shift — losing muscle while gaining visceral fat"
```

---

### 4. Enhanced: Knowledge Graph

The current graph.json is effective but static. Two improvements:

**a) Confidence scoring per edge.** Add a `data_support` field that indicates whether the patient's own data confirms the theoretical relationship:

```json
{
  "source": "weekly_steps",
  "target": "visceral_fat",
  "relationship": "decreases",
  "evidence_level": "moderate",
  "prior_strength": 0.7,
  "data_support": {
    "pearson_r": -0.24,
    "n": 43,
    "confirmed": false,
    "note": "Weak correlation in patient data — may need more observations"
  }
}
```

**b) Temporal edges.** Some relationships have a lag (e.g., exercise affects body composition weeks later). Adding a `lag_weeks` field lets the agent reason about timing.

---

### 5. New: Evidence Layer (`2_health_knowledge/evidence/`)

The agent should be able to cite its sources. When it searches PubMed and finds a relevant article, the citation and key finding should be cached locally so it can reference it in future conversations without re-searching.

```
2_health_knowledge/evidence/
├── citations.json         # Cache of PubMed articles cited in recommendations
└── evidence_log.md        # Chronological log of evidence-based decisions
```

This also creates an auditable trail: Eduardo (or Dra. Mariza) can review which evidence informed a specific recommendation.

---

## Proposed Directory Structure (Target State)

```
Diet/
├── 1_health_data/                     # Module 1: "What happened"
│   ├── data/                          # Raw and cleaned data
│   ├── database/                      # health.db (SQLite)
│   ├── medical_tests/                 # Source medical documents (PDFs)
│   ├── scripts/                       # query_helpers.py
│   ├── config/                        # schema.sql
│   └── docs/                          # data_dictionary.md, how_to_access.md
│
├── 2_health_knowledge/                # Module 2: "What does it mean"
│   ├── osi_semantic_model.yaml        # OSI v1.0 semantic layer
│   ├── reference_ranges.json          # 60+ biomarkers
│   ├── knowledge_graph/               # graph.json, correlations.json
│   ├── evidence/                      # citations.json, evidence_log.md
│   ├── scripts/                       # sync_osi_graph.py
│   └── docs/                          # This document, osi_migration_analysis.md
│
├── 3_health_agent/                    # Module 3: "What should we do"
│   ├── mcp_server/                    # MCP server for agent access
│   │   ├── server.py
│   │   ├── tools/
│   │   │   ├── patient_context.py
│   │   │   ├── database.py
│   │   │   ├── knowledge_graph.py
│   │   │   └── lab_tools.py
│   │   ├── config.json
│   │   └── README.md
│   └── prompts/                       # Agent configuration
│       ├── system_prompt.md           # Clinical reasoning instructions
│       ├── tool_usage_guide.md        # When to use each tool
│       └── examples/                  # Few-shot reasoning examples
│
├── reports/                           # Generated outputs
└── CLAUDE.md                          # Project instructions
```

---

## Implementation Roadmap

### Phase 1 — MCP Server (Foundation)

Build the MCP server with the core tools. This is the single most impactful change — it turns the database into something an agent can query.

Deliverables: `mcp_server/server.py`, all tool modules, `config.json`, connection tested in Cowork.

### Phase 2 — Agent Configuration

Write the system prompt and tool usage guide. Create few-shot examples showing the agent reasoning through a lab result interpretation, a body composition trend analysis, and an evidence search.

Deliverables: `agent/system_prompt.md`, `agent/tool_usage_guide.md`, three example files.

### Phase 3 — Semantic Model Enhancement

Add tool_mapping and reasoning_patterns to the OSI YAML. Update the knowledge graph with data_support fields.

Deliverables: Updated `osi_semantic_model.yaml`, updated `graph.json`.

### Phase 4 — Evidence Layer

Build the citation cache and evidence log. Integrate PubMed search into the agent's reasoning workflow.

Deliverables: `evidence/citations.json` schema, `evidence_log.md` format, PubMed integration tested.

### Phase 5 — Standalone Agent (Optional)

Build a standalone Python agent using the Claude Agent SDK that consumes the same MCP server. This demonstrates the portability of the architecture.

Deliverables: `agent/standalone_agent.py`, documented setup instructions.

---

## Why This Architecture Works as a Reference Case

This project demonstrates several patterns that are transferable to other analytics agent use cases:

1. **Semantic layer as agent briefing.** The OSI model's ai_context block is a reusable pattern: a structured, natural-language briefing that any AI agent can read to understand a domain without training.

2. **MCP as the universal tool layer.** One MCP server works with Cowork, Claude Code, and the Agent SDK. The tools are defined once and consumed by multiple interfaces.

3. **Knowledge graph for causal reasoning.** The agent doesn't just report numbers — it reasons about physiological chains (e.g., "OSA → elevated cortisol → insulin resistance → visceral fat accumulation"). This pattern applies to any domain with causal relationships.

4. **Empirical correlations ground the theory.** The knowledge graph says what should happen; the correlations say what actually happened in this patient's data. The agent uses both.

5. **Evidence search closes the loop.** When the agent's reasoning leads to a question the local data can't answer, it searches PubMed. This pattern (local data + external evidence) is broadly applicable.

6. **Read-only access with separate write pipeline.** The agent reads freely but never mutates data. This separation is critical for trust in a health application and is a good pattern for any agent that touches sensitive data.

---

*Proposed: April 2026*
*Status: Draft for review*
