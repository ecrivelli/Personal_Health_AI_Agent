# Implementation Plan: 3_health_agent

If you are learning how to build an AI agent, one of the hardest questions is "where do I start?" This document is a case study in phased delivery -- it shows how we planned and executed this agent project incrementally, from a minimal viable product with 7 tools to a full system with 13 tools, semantic enrichments, evidence search, a standalone CLI, and 26 integration tests. Each phase builds on the previous one, has clear acceptance criteria, and delivers working functionality. If you are planning your own agent project, this structure can serve as a template: start with the smallest set of tools that enables meaningful reasoning, validate end-to-end, then expand.

> **Design Decision:** We started with 7 tools in the MVP rather than building all 13 at once. Those 7 were chosen because they cover the three highest clinical priorities (OSA management, metabolic monitoring, body composition tracking) and give the agent enough capability for meaningful clinical reasoning. This MVP-first approach let us validate the entire tool-use loop -- MCP server, tool definitions, Claude API integration, and prompt engineering -- before investing in the remaining tools. It also surfaced integration issues early (path resolution, error handling, JSON serialization) that would have been harder to debug in a larger system.

**Date:** 2026-04-18
**Status:** ALL PHASES COMPLETE (1, 1b, 2, 3, 4, 5)

---

## Current State

All phases are complete. The MCP server has 13 tools (12 data/knowledge tools + 1 evidence caching tool), the OSI semantic model is enriched with tool_mapping, reasoning_patterns, and populated ai_context, the knowledge graph edges have data_support and lag_weeks annotations, a standalone Agent SDK CLI is ready, and all 26 integration tests pass.

## Phased Roadmap

### Phase 1 — MCP Server (MVP: 7 tools) ✅ COMPLETE

**Goal:** A working MCP server that can be registered in Cowork and immediately used in health conversations.

**Why 7 tools first:** These cover the three highest clinical priorities (OSA management, metabolic monitoring, body composition tracking) and give the agent enough capability for meaningful clinical reasoning. CPAP summary is included because the ResMed myAir stream is active and OSA treatment is the top clinical priority.

#### MVP Tool Set

| # | Tool | Wraps helper | Parameters |
|---|------|-------------|------------|
| 1 | `get_patient_context` | reads OSI YAML ai_context block | none |
| 2 | `query_health_db` | new (raw SQL, read-only, 500-row limit) | `sql: str` |
| 3 | `get_body_composition_trend` | `weight_trend(days)` | `days: int = 30` |
| 4 | `get_latest_labs` | `latest_labs_by_category(category)` | `category: str = None` |
| 5 | `get_flagged_labs` | `flagged_labs()` | none |
| 6 | `get_knowledge_graph_neighbors` | `knowledge_graph_neighbors(node)` | `node: str` |
| 7 | `get_cpap_summary` | `cpap_summary(days)` | `days: int = 30` |

#### Deferred to Phase 1b (remaining 4 tools)

| Tool | Wraps helper |
|------|-------------|
| `get_biomarker_history` | `biomarker_history(name)` |
| `get_weekly_overview` | `weekly_overview(weeks)` |
| `get_activity_summary` | `activity_summary(months)` |
| `get_sleep_study_results` | new (query sleep_studies table) |
| `get_correlations` | `correlations()` |

#### File Structure

```
3_health_agent/mcp_server/
├── server.py                # Entry point: registers tools, runs stdio transport
├── tools/
│   ├── __init__.py
│   ├── patient_context.py   # get_patient_context
│   ├── database.py          # query_health_db, get_body_composition_trend, get_cpap_summary
│   ├── lab_tools.py         # get_latest_labs, get_flagged_labs
│   └── knowledge_graph.py   # get_knowledge_graph_neighbors
├── config.json              # Server metadata (name, version, description)
├── requirements.txt         # mcp, pyyaml (sqlite3 is stdlib)
└── README.md                # Updated with actual install/run instructions
```

#### Technical Decisions

- **Python 3.10+** with `mcp` SDK (MCP Python SDK).
- **Read-only SQLite** via `sqlite3.connect("file:health.db?mode=ro", uri=True)`.
- **Reuse query_helpers.py** — import the existing functions rather than rewriting SQL. The server module adds `sys.path` manipulation to import from `1_health_data/scripts/`.
- **Stdio transport** — the server runs as a subprocess, communicating via stdin/stdout. No HTTP server needed.
- **Path resolution** — `config.json` stores the relative path to `health.db` and `osi_semantic_model.yaml`. The server resolves absolute paths at startup using `__file__`.
- **Error handling** — every tool returns structured JSON. SQL errors return `{"error": "message"}` instead of crashing.

#### Deliverables

1. `server.py` — main entry point with tool registration
2. Four tool modules implementing the 7 MVP tools
3. `config.json` with server metadata and path configuration
4. Updated `README.md` with real install and connection instructions
5. `requirements.txt`

#### Acceptance Criteria

- Server starts without errors: `python server.py`
- Each tool returns valid JSON when called
- `query_health_db` rejects INSERT/UPDATE/DELETE/DROP statements
- Server can be registered in Claude's MCP settings and tools appear in Cowork

---

### Phase 1b — Complete Tool Set (remaining 5 tools) ✅ COMPLETE

**Goal:** Implement all 12 tools from the architecture proposal.

#### Deliverables

1. Add `get_biomarker_history`, `get_weekly_overview`, `get_activity_summary` to `database.py`
2. Add `get_sleep_study_results` to `database.py` (new SQL query against sleep_studies + imaging_studies)
3. Add `get_correlations` to `knowledge_graph.py`
4. Update `config.json` with new tool metadata
5. Update `README.md` tool table

#### Acceptance Criteria

- All 11 tools return valid JSON
- Tool parameters match the specifications in `prompts/tool_usage_guide.md`

---

### Phase 2 — OSI Semantic Model Enrichments ✅ COMPLETE

**Goal:** Make the OSI model agent-aware with tool mappings, reasoning patterns, and a populated ai_context block.

#### 2a — Generate ai_context Block

The `scripts/generate_ai_context.py` script already exists but the ai_context block in `osi_semantic_model.yaml` is currently empty/placeholder. Tasks:

1. Run `generate_ai_context.py` and verify the output covers: patient profile, active diagnoses, goals, key biomarker thresholds, and physiological relationships.
2. If the script doesn't produce adequate output, update it to pull from: patient_profile table, clinical_observations, reference_ranges.json, knowledge graph summary, and correlation highlights.
3. Validate with `scripts/validate_osi.py`.

#### 2b — Add tool_mapping Section

Add a `tool_mapping` block to `ai_context` in the OSI YAML so the agent knows which MCP tool queries which dataset:

```yaml
ai_context:
  tool_mapping:
    body_composition: "get_body_composition_trend"
    lab_results: "get_latest_labs, get_flagged_labs, get_biomarker_history"
    weekly_summary: "get_weekly_overview"
    activities: "get_activity_summary"
    sleep_studies: "get_sleep_study_results"
    knowledge_graph: "get_knowledge_graph_neighbors"
    correlations: "get_correlations"
    ad_hoc: "query_health_db"
```

#### 2c — Add reasoning_patterns

Clinical reasoning triggers that help the agent think through common scenarios:

```yaml
ai_context:
  reasoning_patterns:
    - trigger: "weight plateau despite caloric deficit"
      check: [sleep_quality, stress_level, cortisol, thyroid_function, cpap_compliance]
      explanation: "Metabolic adaptation, sleep disruption, and HPA axis activation can stall weight loss"
    - trigger: "visceral fat increasing while total weight stable"
      check: [muscle_mass_trend, activity_level, insulin_resistance_markers]
      explanation: "Possible sarcopenic shift — losing muscle while gaining visceral fat"
    - trigger: "HOMA-IR rising despite weight loss"
      check: [sleep_architecture, ahi_trend, n3_percentage, cortisol, inflammatory_markers]
      explanation: "OSA-driven sleep fragmentation impairs insulin sensitivity independently of weight"
    - trigger: "CK persistently elevated"
      check: [exercise_frequency, exercise_intensity, renal_function, statin_use]
      explanation: "Exercise-induced CK elevation is common but needs monitoring with renal function"
    - trigger: "HDL not improving despite exercise"
      check: [alcohol_intake, triglycerides, visceral_fat, genetic_factors, niacin_supplementation]
      explanation: "HDL response to exercise is dose-dependent and may require 12+ weeks"
```

#### 2d — Enhance Knowledge Graph

Update `knowledge_graph/graph.json` edges with:

- `data_support`: `{ pearson_r, n, confirmed, note }` — cross-referencing `correlations.json` to annotate which theoretical edges are confirmed by Eduardo's actual data.
- `lag_weeks`: estimated temporal delay for edges where the effect is not immediate (e.g., exercise → body composition changes: 2-4 weeks).

#### Deliverables

1. Populated `ai_context` block in `osi_semantic_model.yaml`
2. `tool_mapping` section
3. `reasoning_patterns` section (minimum 8-10 patterns covering OSA, metabolic, body composition, exercise, and hormonal domains)
4. Updated `graph.json` with `data_support` and `lag_weeks` on applicable edges
5. All validators pass: `validate_osi.py`, `validate_catalog.py`, `validate_metrics.py`

---

### Phase 3 — PubMed Search Tool ✅ COMPLETE

**Goal:** Give the agent the ability to search PubMed for new evidence and cache citations locally.

#### Approach

The project already has a PubMed MCP connected (tools: `search_articles`, `get_full_text_article`, `find_related_articles` from the e15ebba4 MCP). Rather than duplicating this, we build a **caching wrapper** that:

1. Calls the existing PubMed MCP tools.
2. Caches results in `2_health_knowledge/evidence/citations.json`.
3. Logs the search context and clinical reasoning in `evidence/evidence_log.md`.

#### New Tool

| Tool | Purpose | Parameters |
|------|---------|------------|
| `search_and_cache_evidence` | Searches PubMed via existing MCP, caches new citations | `query: str, max_results: int = 5` |

This tool lives in `tools/evidence.py` and:

- Searches PubMed using the existing MCP.
- For each result, checks if PMID already exists in `citations.json`.
- Adds new citations with structured metadata (PMID, title, journal, year, key_finding, relevance, clinical_topics).
- Appends a timestamped entry to `evidence_log.md` with the search query, context, and results.
- Returns the citations as JSON to the agent.

#### Deliverables

1. `tools/evidence.py` — search-and-cache tool
2. Schema documentation for `citations.json` entries
3. Updated `evidence_log.md` format with search-triggered entries
4. Integration tested end-to-end: agent asks a clinical question → PubMed search → cache → formatted response with PMIDs

#### Design Decision: Read-Only Exception

The MCP server is read-only by design, but this tool writes to the evidence cache. This is acceptable because:

- It writes to `2_health_knowledge/evidence/`, not to `health.db`.
- The evidence cache is append-only (no deletions or modifications of existing entries).
- It creates an auditable trail that Dra. Mariza can review.

---

### Phase 4 — Standalone Agent SDK Application ✅ COMPLETE

**Goal:** A Python CLI agent that consumes the same MCP server independently of Cowork.

#### File Structure

```
3_health_agent/agent/
├── standalone_agent.py    # Main entry point
├── requirements.txt       # claude-code-sdk, mcp dependencies
└── README.md              # Setup and usage instructions
```

#### Design

```python
# standalone_agent.py (conceptual)
from claude_code_sdk import Agent

agent = Agent(
    model="claude-sonnet-4-6",
    mcp_servers=["../mcp_server/server.py"],
    system_prompt=open("../prompts/system_prompt.md").read(),
)

# Interactive loop
while True:
    question = input("Health> ")
    response = agent.run(question)
    print(response)
```

The standalone agent:

- Starts the MCP server as a subprocess.
- Loads the system prompt from `prompts/system_prompt.md`.
- Runs an interactive CLI loop.
- Can also accept a single question via command-line argument for scripted use.
- Optionally connects to the PubMed MCP for evidence searches.
- Supports **physician mode** (`--physician` flag) with different output formatting: more technical language, includes raw values with SI units, references PMIDs inline, omits lay explanations. Intended for Dra. Mariza's review sessions.

#### Deliverables

1. `standalone_agent.py` — working CLI agent
2. `requirements.txt` with pinned dependencies
3. `README.md` with setup instructions (venv creation, API key configuration, running)

#### Acceptance Criteria

- `python standalone_agent.py "How is my weight trending?"` returns a clinically reasoned response
- Agent correctly calls MCP tools and incorporates knowledge graph context
- Agent follows the clinical reasoning workflow from the system prompt

---

### Phase 5 — Integration Testing and Verification ✅ COMPLETE

**Goal:** End-to-end validation that the full stack works correctly.

#### Test Scenarios

1. **Diagnostic question** — "How is my insulin sensitivity trending?"
   - Expected: Agent calls `get_latest_labs(category="metabolic")`, references HOMA-IR, compares to optimal threshold (1.5), cites trend, mentions OSA connection.

2. **Risk assessment** — "Do I meet criteria for metabolic syndrome?"
   - Expected: Agent calls multiple tools (labs, body composition), applies NCEP ATP III criteria, identifies which components are met/unmet, cites PMID 11368702.

3. **Body composition analysis** — "Show me my body composition trends for the last 90 days"
   - Expected: Agent calls `get_body_composition_trend(days=90)`, identifies favorable/unfavorable trends, correlates with activity data.

4. **Mechanism question** — "Why does my sleep apnea affect my insulin resistance?"
   - Expected: Agent calls `get_knowledge_graph_neighbors("osa")`, traces the mechanistic chain (OSA → sleep fragmentation → cortisol → insulin resistance), cites PMIDs.

5. **Evidence search** — "What does current research say about time-restricted eating for men with OSA?"
   - Expected: Agent searches PubMed, caches results, applies findings to Eduardo's specific profile.

6. **Cross-domain reasoning** — "What's the single most impactful thing I can do right now?"
   - Expected: Agent synthesizes across all domains (OSA treatment, exercise, diet, weight loss), references the clinical priority hierarchy from the evidence log.

#### Deliverables

1. Test script that runs each scenario against both Cowork and standalone agent
2. Documented results with pass/fail for each scenario
3. Bug fixes for any issues found
4. Updated system prompt or tool usage guide if testing reveals gaps

---

## Dependency Graph

```
Phase 1 (MCP Server MVP)
    │
    ├──► Phase 1b (Complete 11 tools)
    │        │
    │        ├──► Phase 2 (OSI Enrichments)
    │        │        │
    │        │        └──► Phase 3 (PubMed Tool)
    │        │                 │
    │        │                 └──► Phase 5 (Integration Testing)
    │        │
    │        └──► Phase 4 (Standalone Agent)
    │                 │
    │                 └──► Phase 5 (Integration Testing)
    │
    └──► [Can already test basic Cowork integration after Phase 1]
```

Phase 2 and Phase 4 can run in parallel once Phase 1b is complete. Phase 5 depends on everything.

---

## Estimated Effort

| Phase | Effort | Notes |
|-------|--------|-------|
| Phase 1 | Medium | Mostly wrapping existing query_helpers.py |
| Phase 1b | Low | 5 additional tools, same pattern |
| Phase 2 | Medium-High | ai_context generation, reasoning patterns, graph enrichment |
| Phase 3 | Medium | PubMed caching wrapper + evidence log integration |
| Phase 4 | Low-Medium | Thin wrapper around existing MCP server |
| Phase 5 | Medium | 6 test scenarios + bug fixes |

---

## Risk Register

| Risk | Impact | Mitigation |
|------|--------|------------|
| `mcp` Python SDK API changes | Server code breaks | Pin version in requirements.txt |
| Claude Agent SDK not available on Windows | Phase 4 blocked | Test with WSL; document Linux-only if needed |
| ai_context block too large for context window | Agent performance degrades | Keep under 2000 tokens; summarize rather than enumerate |
| PubMed MCP (e15ebba4) not always connected | Phase 3 tool fails silently | Graceful fallback: return cached citations only |
| Path resolution between modules | Import errors | Use config.json with relative paths, resolve at startup |

---

## Resolved Questions

1. **CPAP data freshness** — Yes, myAir stream is active. `get_cpap_summary` added to MVP (7 tools).
2. **Clinical observations** — Left to `query_health_db` for ad-hoc access. No dedicated tool.
3. **Dra. Mariza access** — Physician mode (`--physician` flag) added to Phase 4 standalone agent.
