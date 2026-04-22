# Personal Health Analytics Agent

**A reference architecture for building AI agents with semantic layers, knowledge graphs, and tool-use patterns -- demonstrated through a real weight-loss and cardiometabolic health case study.**

This project is a working health AI agent built on top of one person's real health data. It is not a toy demo or a tutorial with fake data. It is a system that has been used in practice for clinical decision support, and it is open-sourced as an educational resource for data scientists and AI engineers who want to understand how to build agents that reason over structured data.

The agent queries a SQLite database of body composition, activity, sleep, and lab data; traverses a physiological knowledge graph to build causal chains; checks the patient's own empirical correlations; searches PubMed for current evidence; and synthesizes everything into actionable recommendations. Every tool call, every reasoning step, and every data query is visible in the interface.

**Patient:** Eduardo Crivelli, Male, DOB: 31/08/1974 (age 51)
**Data range:** January 2024 -- Present
**Physician:** Dra. Mariza Matheus Crivelli, CRM 182370SP
**Active diagnoses:** Moderate obstructive sleep apnea (AHI 18.1, diagnosed March 2026)

> **Design Decision:** The project uses real personal health data rather than synthetic data. This is deliberate. Synthetic datasets often miss the messy, incomplete, and correlated patterns that make real-world agent development challenging. By keeping the authentic data, you see how the agent handles missing weeks of scale measurements, lab tests that arrive quarterly while activity data is daily, and the kind of noisy correlations that exist in actual human physiology. If you build your own agent on this architecture, you would replace this data with your own domain data.

---

## Who Is This For?

This project is for data scientists and AI engineers who know Python and the basics of machine learning but are new to one or more of the following: building AI agents that use tools, designing semantic layers for LLMs, constructing knowledge graphs for causal reasoning, working with MCP (Model Context Protocol), or structuring clinical or domain-expert reasoning workflows.

If you have ever wondered how to move beyond simple RAG (retrieval-augmented generation) and build an agent that genuinely reasons about structured data rather than just summarizing documents, this project shows one complete, working approach. It is not the only way to do it, but every design choice is documented and explained.

You do not need any medical or health background. The health domain is the vehicle for teaching the architecture patterns, and everything medical is explained in context.

---

## What You Will Learn

By studying this project, you will learn how to:

Build a **semantic layer** that gives an LLM structured context about a domain without fine-tuning or training. The OSI (Open Semantic Interchange) specification in this project acts as a machine-readable briefing document that tells the agent what data exists, what it means, how to query it, and what reasoning patterns to apply.

Design a **knowledge graph** that encodes causal relationships and annotates them with empirical evidence. The graph in this project has 127 physiological nodes and 129 edges, each annotated with whether the patient's own data supports the relationship and how many weeks of lag to expect before an intervention shows up in lab work.

Implement the **tool-use loop** pattern where an LLM controls its own reasoning strategy by deciding which tools to call, in what order, and with what arguments. This is the core of what makes an agent "agentic" rather than a fixed pipeline.

Use **MCP (Model Context Protocol)** to define tools once and expose them to multiple clients -- a Streamlit app, a CLI agent, Claude Code, or any MCP-compatible host.

Structure a **clinical reasoning workflow** as a system prompt that guides the LLM through a repeatable, auditable chain of steps: orient, gather, reason, compare, correlate, search, synthesize, and caveat.

Apply the **read-only agent** pattern for domains where trust and safety matter. The agent can query any data it needs but never mutates it, with writes handled through a separate, human-controlled pipeline.

Use **few-shot prompting** with domain-specific examples that teach the LLM how to interpret lab results, analyze body composition trends, and search for evidence in the style expected by a clinical audience.

---

## Key Concepts

If any of these terms are unfamiliar, here is a brief orientation. Each one is explored in depth within the project.

**Semantic Layer** -- A structured description of a data domain that sits between raw data and the consumer (in this case, an LLM). It defines what tables exist, what columns mean, how to query them, and what domain rules apply. In this project, the semantic layer is a YAML file following the OSI v2.0 specification. Think of it as a data dictionary that an AI agent can read and act on.

**Knowledge Graph** -- A network of nodes (concepts) and edges (relationships) that encodes domain knowledge. In this project, nodes are physiological concepts like "visceral fat" or "insulin resistance," and edges encode causal relationships like "visceral fat increases insulin resistance." Each edge carries metadata: the Pearson correlation from the patient's own data, whether the relationship is statistically confirmed, and the estimated lag in weeks.

**MCP (Model Context Protocol)** -- An open standard from Anthropic for connecting AI models to external tools and data sources. It defines how tools advertise their capabilities (name, description, input schema) and how results are returned. In this project, MCP is used so the same 13 tools work with the Streamlit app, the CLI agent, and Claude Code.

**Tool-Use Loop** -- The pattern where an LLM receives a user question along with tool definitions, decides to call one or more tools, receives the results, and then either calls more tools or produces a final answer. The host application (Streamlit, CLI) manages the loop; the LLM controls the reasoning strategy within it.

**OSI (Open Semantic Interchange)** -- A vendor-neutral YAML specification for describing data domains in a way that AI agents can consume. Version 2.0 (used in this project) includes an `ai_context` block with `tool_mapping`, `reasoning_patterns`, and domain-specific guidance. It is designed to be portable across different LLM providers and agent frameworks.

**Few-Shot Prompting** -- Providing an LLM with a small number of worked examples (typically 2-5) that demonstrate the expected reasoning style and output format. In this project, three few-shot examples teach Claude how to interpret lab results, analyze body composition, and search for evidence.

---

## Prerequisites

To run this project, you need:

- **Python 3.10 or later** -- the project uses modern Python features including type hints and match statements
- **An Anthropic API key** -- the agent calls Claude via the Anthropic Python SDK (model: `claude-sonnet-4-6`)
- **Basic familiarity with Python, SQL, and the command line** -- you should be comfortable reading Python code and running scripts from a terminal

To study the architecture without running it, you need nothing beyond a text editor. The semantic model, knowledge graph, system prompt, and few-shot examples are all readable text files (YAML, JSON, and Markdown).

---

## Learning Path

The project has three numbered modules that follow the logical data flow. The recommended learning path follows the same order: start with the data, build understanding of the knowledge layer, and finish with the agent that ties everything together.

**Module 1 — Start with the data layer.** Begin in `1_health_data/` to understand where the raw facts come from. Read `1_health_data/README.md` for the three-stage pipeline design (raw → cleaned → database), then browse the data dictionary at `1_health_data/docs/data_dictionary.md` to see every table and column. Open `1_health_data/docs/how_to_access.md` and run a few SQL queries against `health.db` to get a feel for the data. This module is a standard ETL pipeline, but the design decisions around idempotent loading and read-only access set the stage for everything that follows.

**Module 2 — Build the knowledge layer.** Move to `2_health_knowledge/` where raw data becomes clinical knowledge. Start with `2_health_knowledge/osi_semantic_model.yaml` and read the `ai_context` block — this is the single most important file in the project, the structured briefing the agent reads before every question. Pay attention to `tool_mapping` (which tells the agent what tool to use for what question) and `reasoning_patterns` (which encode clinical heuristics). Then explore the knowledge graph at `2_health_knowledge/knowledge_graph/graph.json` — look at how nodes represent physiological concepts and edges encode causal relationships with `data_support` (empirical Pearson r from the patient's data) and `lag_weeks` (how long before an intervention shows results). The ontology, catalog, and metrics sub-folders show how to layer formal knowledge structures on top of data.

**Module 3 — Understand the agent.** Finish in `3_health_agent/` where data and knowledge become a conversation. Read the system prompt at `3_health_agent/prompts/system_prompt.md` — the eight-step clinical reasoning workflow that structures how Claude approaches every question. Notice how it references the semantic layer and knowledge graph by name. Then look at a few-shot example like `3_health_agent/prompts/examples/lab_interpretation.md` to see how worked examples teach Claude the expected reasoning depth. Browse the five tool modules in `3_health_agent/mcp_server/tools/` — each is a self-contained set of Python functions, simple, focused, and read-only.

**Run the Streamlit app.** Once you have read through the key files, launch the chat interface and ask a question. Watch the reasoning transparency panels to see the tool-use loop in action. Try questions like "How is my weight trending?" or "What do my latest lab results show?" to see multi-step tool orchestration.

> **Design Decision:** The modules are numbered 1, 2, 3 rather than given descriptive names because the numbering makes the dependency direction obvious at a glance. Module 3 depends on 2, which depends on 1. In a file explorer, they sort in dependency order. This small naming choice eliminates an entire class of confusion about which module can reference which.

---

## Three-Module Architecture

The project is split into three numbered modules that follow the logical data flow: first you gather data, then you build knowledge on top of it, then the agent uses both to interact with you. Each module depends only on the ones before it.

```
Module 1:  1_health_data/        -> "What happened"      (facts)
                ^  reads from
Module 2:  2_health_knowledge/   -> "What does it mean"  (interpretation)
                ^  queries via MCP tools
Module 3:  3_health_agent/       -> "What should we do"  (conversation)
```

> **Design Decision:** Each module has a different rate of change. Module 1 changes when you add a new data source or get new device exports. Module 2 changes when medical understanding evolves or when you recompute correlations. Module 3 changes when the interaction model evolves (new UI, new tools, new prompts). Separating them means a change to the agent's prompt does not risk breaking the data pipeline, and a new data source does not require touching the knowledge graph. This "separation by rate of change" is a transferable pattern for any agent project.

---

## Architecture Diagrams

### Level 1 -- System Context

This diagram shows the system from the outside: who interacts with it and what external services it uses.

```mermaid
flowchart TB
    eduardo(Eduardo Crivelli\nPatient 51y male)
    physician(Dra. Mariza Crivelli\nIntegrative medicine physician)

    agent[Health Agent\nStreamlit chat + CLI\nClaude-powered reasoning]

    fitdays[FitDays Smart Scale\nBIA scale - XLS 44 metrics]
    garmin[Garmin Connect\nCSV: steps sleep stress\nfloors activities]
    fleury[Fleury Labs\nBlood work PDFs\nPolysomnography]
    pubmed[PubMed\nMedical literature\nsearch]

    eduardo -- Converses with --> agent
    physician -- Reviews reports\nvia physician mode --> agent
    fitdays -- Body comp XLS --> agent
    garmin -- Activity CSV --> agent
    fleury -- Labs and sleep PDF --> agent
    agent -- Searches evidence --> pubmed
    agent -- Reports and\nrecommendations --> eduardo

    classDef person fill:#08427b,stroke:#052e56,color:#fff,stroke-width:2px
    classDef system fill:#1168bd,stroke:#0b4884,color:#fff,stroke-width:2px
    classDef external fill:#999,stroke:#666,color:#fff,stroke-width:2px

    class eduardo,physician person
    class agent system
    class fitdays,garmin,fleury,pubmed external
```

### Level 2 -- Container (Three Modules)

This diagram zooms into the agent and shows the three modules and how data flows between them. Notice how the tool layer sits between the Claude API and all the knowledge and data assets.

```mermaid
flowchart TB
    eduardo(Eduardo Crivelli)
    pubmed[PubMed MCP]

    subgraph agent_mod [Module 3: health_agent — What should we do]
        streamlit[Streamlit Chat App\nhealth_chat.py\nReasoning transparency UI]
        mcp[Tool Layer\n13 tools - 12 read-only\n+ 1 evidence caching]
        prompt[System Prompt\nClinical reasoning\nworkflow]
        examples[Few-Shot Examples\nLab interpretation\nBody comp analysis\nEvidence search]
        cli[Standalone CLI Agent\nClaude Agent SDK\nInteractive + physician mode]
    end

    subgraph knowledge_mod [Module 2: health_knowledge — What does it mean]
        osi[OSI Semantic Model\nYAML v2.0\nai_context tool_mapping\nreasoning_patterns]
        kg[Knowledge Graph\n127 nodes 129 edges\ndata_support lag_weeks]
        corr[Empirical Correlations\n29 Pearson r values\nfrom patient data]
        ranges[Reference Ranges\n60+ biomarkers\nStandard + optimal]
        evidence[Evidence Cache\n40+ PubMed citations\nand evidence log]
    end

    subgraph data_mod [Module 1: health_data — What happened]
        raw[Raw Data\n5 source dirs\nCSV XLS]
        cleaned[Cleaned Data\n14 normalized CSVs]
        db[(SQLite Database\nhealth.db\n17 tables 6 views)]
        schema[Schema + Config\nschema.sql]
        helpers[query_helpers.py\nAnalytical queries]
    end

    eduardo -- Chats via browser --> streamlit
    eduardo -- Or via terminal --> cli
    streamlit -- Sends messages\nwith tool definitions --> Claude_API[Claude API\nclaude-sonnet-4-6]
    Claude_API -- Returns tool_use\nrequests --> streamlit
    streamlit -- Executes tools\nas Python calls --> mcp
    cli -- Uses Agent SDK --> mcp
    prompt -- Configures --> Claude_API
    examples -- Guides --> Claude_API
    mcp -- Reads ai_context --> osi
    mcp -- Traverses --> kg
    mcp -- Checks --> corr
    mcp -- Compares --> ranges
    mcp -- Queries SQL --> db
    mcp -- Calls --> helpers
    mcp -- Caches findings --> evidence
    mcp -- Searches --> pubmed

    raw -- Parsed --> cleaned
    cleaned -- Loaded --> db
    schema -- Defines --> db

    kg -- Informs --> osi
    corr -- Informs --> osi

    classDef person fill:#08427b,stroke:#052e56,color:#fff,stroke-width:2px
    classDef agentStyle fill:#2d6a4f,stroke:#1b4332,color:#fff,stroke-width:2px
    classDef knowledgeStyle fill:#7b2cbf,stroke:#5a189a,color:#fff,stroke-width:2px
    classDef dataStyle fill:#e85d04,stroke:#c43e00,color:#fff,stroke-width:2px
    classDef external fill:#999,stroke:#666,color:#fff,stroke-width:2px
    classDef apiStyle fill:#1168bd,stroke:#0b4884,color:#fff,stroke-width:2px

    class eduardo person
    class pubmed external
    class streamlit,mcp,prompt,examples,cli agentStyle
    class osi,kg,corr,ranges,evidence knowledgeStyle
    class raw,cleaned,db,schema,helpers dataStyle
    class Claude_API apiStyle
```

### Level 3 -- Component (SQLite Database)

This diagram shows the internal structure of the database: how cleaned CSVs feed into tables, how tables feed into analytical views, and how views are consumed by the query helpers that the tools call.

```mermaid
flowchart TB
    cleaned[Cleaned CSVs\n10 normalized files]
    helpers[query_helpers.py]
    mcp[MCP Server]

    subgraph db [health.db]
        subgraph tables [Tables]
            profile[patient_profile]
            bodycomp[body_composition\n109 rows 44 metrics]
            steps[garmin_steps\n52 weekly rows]
            slp[garmin_sleep\n52 weekly rows]
            stress[garmin_stress\n52 weekly rows]
            floors[garmin_floors\n52 weekly rows]
            activities[garmin_activities\ngarmin_activity_time\n45 monthly rows]
            pilates[garmin_pilates\n10 monthly rows]
            labs[lab_results\n258 rows 60 biomarkers]
            sleepstudy[sleep_studies\nPolysomnography AHI SpO2]
            refranges[reference_ranges\n60+ biomarker ranges]
            clinical[clinical_observations\ndata_sources]
        end

        subgraph views [Analytical Views]
            vweekly[v_weekly_summary\nBody comp + steps +\nsleep + stress by week]
            vmonthly[v_monthly_activity_summary\nActivity + body comp\nby month]
            vlatest[v_latest_labs\nLatest vs previous\nper biomarker]
            vflagged[v_flagged_labs\nAll out-of-range results]
        end
    end

    cleaned --> bodycomp
    cleaned --> steps
    cleaned --> slp
    cleaned --> stress
    cleaned --> floors
    cleaned --> activities
    cleaned --> pilates
    cleaned --> labs
    cleaned --> sleepstudy

    bodycomp --> vweekly
    steps --> vweekly
    slp --> vweekly
    stress --> vweekly
    bodycomp --> vmonthly
    activities --> vmonthly
    labs --> vlatest
    labs --> vflagged

    vweekly --> helpers
    vmonthly --> helpers
    vlatest --> helpers
    vflagged --> helpers
    helpers --> mcp

    classDef external fill:#999,stroke:#666,color:#fff,stroke-width:2px
    classDef table fill:#e85d04,stroke:#c43e00,color:#fff,stroke-width:2px
    classDef view fill:#f4a261,stroke:#e76f51,color:#000,stroke-width:2px

    class cleaned,helpers,mcp external
    class profile,bodycomp,steps,slp,stress,floors,activities,pilates,labs,sleepstudy,refranges,clinical table
    class vweekly,vmonthly,vlatest,vflagged view
```

> **Design Decision:** The database uses analytical views (v_weekly_summary, v_latest_labs, etc.) rather than having the agent write complex SQL joins. This is a trust and reliability pattern. Views are tested once and reused, which means the agent gets consistent, correct joins every time. It also means the tool layer can expose simple "get latest labs" functions instead of requiring the LLM to generate SQL, which reduces hallucination risk in query construction.

---

## Directory Structure

```
Diet/
├── 1_health_data/                           # Module 1 — "What happened" (facts)
│   ├── raw/                               #   Original source data by device/source
│   │   ├── cpap/                          #     ResMed myAir export (19 CSVs)
│   │   ├── garmin/                        #     Garmin Connect exports (7 CSVs)
│   │   ├── scale/                         #     FitDays smart scale export
│   │   ├── supplementation/               #     Supplement regimen tracking
│   │   └── surgeries/                     #     Surgical history
│   ├── cleaned/                           #   Normalized CSVs (14 files)
│   ├── medical_tests/                     #   Source medical documents (PDFs)
│   ├── database/
│   │   └── health.db                      #   SQLite: 17 tables, 6 views
│   ├── config/
│   │   └── schema.sql                     #   Database schema definition
│   ├── scripts/
│   │   ├── load_csv.py                    #   Data loader (CSV → SQLite)
│   │   └── query_helpers.py               #   Analytical query functions
│   ├── ingestion_manifest.csv             #   PDF processing tracker
│   └── docs/
│       ├── data_dictionary.md             #   Every table, column, and unit
│       └── how_to_access.md               #   Guide to querying the DB
│
├── 2_health_knowledge/                      # Module 2 — "What does it mean" (interpretation)
│   ├── osi_semantic_model.yaml            #   OSI v2.0 semantic layer (single source of truth)
│   ├── reference_ranges.json              #   60+ biomarker ranges (standard + optimal)
│   ├── knowledge_graph/
│   │   ├── graph.json                     #   127 nodes, 129 edges, data_support, lag_weeks
│   │   ├── graph.graphml                  #   Same graph for visualization tools
│   │   └── correlations.json              #   29 empirical Pearson correlations
│   ├── evidence/
│   │   ├── citations.json                 #   40+ PubMed citation cache
│   │   └── evidence_log.md                #   Chronological evidence decisions
│   ├── scripts/                           #   Validators, generators, sync, health check
│   └── docs/
│       ├── osi_migration_analysis.md      #   Why OSI, what changed
│       ├── architecture_v2.md             #   Four-layer stack rationale
│       └── agent_integration_guide.md     #   How agents consume the knowledge stack
│
├── 3_health_agent/                          # Module 3 — "What should we do" (conversation)
│   ├── app/                               #   Streamlit chat interface (primary UI)
│   │   ├── health_chat.py                 #     Chat app with reasoning transparency
│   │   └── run.bat                        #     Windows launch script
│   ├── mcp_server/                        #   Tool layer: 13 tools for health data access
│   │   ├── server.py                      #     MCP server entry point (stdio transport)
│   │   ├── config.json                    #     Server metadata and relative paths
│   │   ├── requirements.txt               #     Python dependencies (mcp, pyyaml)
│   │   └── tools/                         #     Tool modules (5 files)
│   │       ├── patient_context.py         #       OSI ai_context reader
│   │       ├── database.py                #       SQL + named query tools (6 tools)
│   │       ├── lab_tools.py               #       Lab results tools (3 tools)
│   │       ├── knowledge_graph.py         #       Graph traversal + correlations (2 tools)
│   │       └── evidence.py                #       PubMed evidence caching (1 tool)
│   ├── agent/                             #   Standalone CLI agent (alternative UI)
│   │   ├── standalone_agent.py            #     Interactive + single-question + physician mode
│   │   ├── test_sdk.py                    #     SDK diagnostic script
│   │   └── .env                           #     API key (git-ignored)
│   ├── prompts/
│   │   ├── system_prompt.md               #   Clinical reasoning workflow (8 steps)
│   │   ├── tool_usage_guide.md            #   Decision tree for choosing the right tool
│   │   └── examples/                      #   Few-shot reasoning examples
│   │       ├── lab_interpretation.md
│   │       ├── body_comp_analysis.md
│   │       └── evidence_search.md
│   ├── tests/
│   │   └── test_integration.py            #   26 integration tests (all passing)
│   └── implementation_plan.md             #   Phased roadmap (all phases complete)
│
├── reports/                               # Generated analysis outputs
│   ├── fitdays_analysis_report.docx
│   ├── garmin_fitdays_complete_analysis.docx
│   ├── integrated_health_analysis.docx
│   └── *.png                              #   Analysis charts and visualizations
│
├── requirements.txt                       # All Python dependencies (consolidated)
├── setup.bat                              # Windows setup script
├── .gitignore                             # Excludes .env, __pycache__, IDE folders
├── CLAUDE.md                              # Project instructions for Claude
└── README.md                              # This file
```

---

## Data Sources

| Source | Device | What it captures | Granularity | Cleaned file |
|--------|--------|------------------|-------------|-------------|
| FitDays smart scale | BIA scale | 44 body composition metrics | Every 2-3 days | body_composition.csv |
| Garmin Connect | Garmin watch | Steps, sleep, stress, floors, activities | Weekly + monthly | 7 garmin_*.csv files |
| Fleury Labs | Blood draws | 60 biomarkers, 12 categories | Quarterly (7 dates) | lab_results.csv |
| Fleury Labs | Polysomnography | Sleep architecture, AHI, SpO2 | One-off (Mar 2026) | sleep_studies.csv |

> **Design Decision:** Data arrives at different granularities -- body composition every few days, activity weekly, labs quarterly. Rather than forcing everything into a single time grain, the database keeps each source at its natural granularity and uses views to align them when needed (e.g., v_weekly_summary joins body composition with weekly activity data). This avoids the information loss that comes from aggressive aggregation and lets the agent access the most detailed data available for each question.

---

## How It Works

There are two levels to understand: the **runtime mechanism** (how the software executes) and the **clinical reasoning workflow** (how Claude thinks about health questions).

### Runtime: The Tool-Use Loop

The Streamlit app (`3_health_agent/app/health_chat.py`) implements a loop between the user's browser and the Claude API. This is the core engine that makes the agent "agentic" -- Claude controls the reasoning strategy, not hardcoded logic.

```
  User types a question
       |
       v
  +------------------------------------------------------+
  |  App sends message to Claude API with:               |
  |  * The conversation history                          |
  |  * The system prompt (clinical reasoning workflow)   |
  |  * 12 tool definitions (JSON schemas)                |
  +------------------------+-----------------------------+
                           |
                           v
  +------------------------------------------------------+
  |  Claude responds with either:                        |
  |  A) stop_reason: "tool_use"  -> tool call request(s) |
  |  B) stop_reason: "end_turn"  -> final text answer    |
  +----------+----------------------------+--------------+
             | (A)                        | (B)
             v                            v
  +-------------------------+   +------------------------+
  |  App executes tool(s)   |   |  App renders the       |
  |  locally as Python      |   |  response in the chat  |
  |  functions, then sends  |   |  (loop ends)           |
  |  results back to Claude |   +------------------------+
  +---------+---------------+
            |
            +---> back to top of loop (Claude may call more tools)
```

This pattern is the heart of the project and worth understanding deeply.

**Tools run locally.** The 13 tools are plain Python functions that query the SQLite database, parse JSON/YAML files, and return dicts. No health data leaves the machine for tool execution -- only the question and Claude's reasoning go to the API.

**Claude chooses the tools.** The app sends tool schemas (name, description, input parameters) to the API. Claude decides which to call, with what arguments, and in what order. This is the "agentic" part -- the reasoning strategy emerges from the model, not from `if/else` chains.

**Multiple loops are common.** A typical question triggers 2-5 tool calls across 2-3 loop iterations. For example: "How is my weight trending?" leads Claude to call `get_patient_context` (loop 1), then read the goals and call `get_body_composition_trend` and `get_weekly_overview` (loop 2), then write the answer with enough data (loop 3).

**The Streamlit app renders each tool call inline** with expandable panels showing inputs, outputs, timing, and structured data tables -- so you can see exactly how Claude built its answer.

> **Design Decision:** The Streamlit app calls tools as direct Python function imports rather than going through the MCP stdio transport. This was a deliberate simplification. MCP adds serialization overhead and process management complexity that is unnecessary when the tools and the app run in the same process. The MCP server (`server.py`) exists for use with Claude Code, Cowork, or other external MCP clients where the tools need to run in a separate process. By keeping both paths, the project demonstrates that MCP is a communication protocol, not a required runtime dependency -- you choose the transport that fits your deployment.

### Clinical Reasoning Workflow

Claude follows a structured clinical reasoning workflow (defined in `3_health_agent/prompts/system_prompt.md`) that guides which tools it calls and in what order:

1. **Orient** -- call `get_patient_context` to read the OSI semantic model's ai_context for patient goals, active diagnoses, and key physiological relationships
2. **Gather** -- call database tools (`get_body_composition_trend`, `get_cpap_summary`, `get_weekly_overview`, etc.) to pull the relevant health data
3. **Reason** -- call `get_knowledge_graph_neighbors` to traverse the physiological knowledge graph and build causal chains (e.g., visceral fat -> insulin resistance -> elevated HbA1c)
4. **Compare** -- check values against standard and integrative-medicine reference ranges (embedded in lab tools)
5. **Correlate** -- call `get_correlations` to see what Eduardo's own data shows (29 empirical Pearson r values computed from his measurements)
6. **Search** -- when needed, use PubMed for current evidence and `search_and_cache_evidence` to cache citations
7. **Synthesize** -- combine data + knowledge graph paths + correlations + literature evidence into an actionable recommendation
8. **Caveat** -- state confidence level and recommend discussing with the physician

The knowledge graph adds a layer most health chatbots lack. When Claude traverses it, it gets not just "visceral fat relates to insulin resistance" but also the Pearson r from Eduardo's actual data, whether the correlation is statistically confirmed, and the estimated lag in weeks before effects appear in lab work. This grounds the reasoning in the patient's own measurements rather than generic medical knowledge.

> **Design Decision:** The eight-step workflow is encoded as a system prompt, not as application logic. This means the workflow is a suggestion to the LLM, not a hard constraint. Claude can skip steps that are not relevant (a simple "what is my latest weight?" does not need PubMed search) or revisit steps when new information changes the picture. Encoding it in the prompt rather than in code preserves the flexibility that makes agents useful while still providing enough structure to keep reasoning consistent and auditable.

---

## Query Complexity: Five Levels of Clinical Reasoning

Not all questions are equally hard to answer. A simple "What is my glucose?" requires one tool call and one number. "Is my health improving?" requires the agent to traverse multiple data domains, trace knowledge graph chains, check empirical correlations, weigh competing signals, and synthesize a holistic assessment. Understanding this gradient is important both for evaluating the agent's capabilities and for designing systems that allocate the right amount of reasoning to each question.

This project's query complexity taxonomy was informed by recent research in retrieval-augmented generation and knowledge-grounded reasoning. The frameworks most relevant to this work include **Adaptive-RAG** ([Jeong et al., NAACL 2024](https://arxiv.org/abs/2403.14403)), which classifies queries into simple, moderate, and complex tiers and routes each to a different retrieval strategy; **GRADE** ([Lee et al., EMNLP 2025](https://arxiv.org/abs/2508.16994)), which proposes a two-dimensional difficulty matrix measuring both reasoning depth (number of hops) and semantic distance between query and evidence; and **KRAGEN** ([Matsumoto et al., Bioinformatics 2024](https://academic.oup.com/bioinformatics/article/40/6/btae353/7687047)), which combines knowledge graphs with RAG for biomedical multi-hop reasoning and measures performance across 1-hop and 2-hop complexity levels.

Our taxonomy extends these frameworks into five levels that reflect not just how many hops are needed, but how many grounding layers the agent must activate — from a single data lookup to full cross-domain synthesis. Each level adds a new dimension of reasoning on top of the previous ones.

### Level 1 — Point Lookup

**Example query:** *"What was my last fasting glucose?"*

**What the agent does:** Calls `get_patient_context` to orient, then `get_latest_labs(category='metabolic')` to retrieve the value. Returns a single number with its unit and date.

**Grounding layers activated:** OSI briefing (to pick the right tool) and read-only data (to fetch the number). No interpretation, no graph traversal, no correlation check.

**Reasoning depth:** 1 hop. The answer is a direct database lookup. This is the baseline that any RAG system can handle — analogous to Adaptive-RAG's "simple" tier or GRADE's (1-hop, low semantic distance) cell.

### Level 2 — Trend Recognition

**Example query:** *"How has my weight changed over the last 90 days?"*

**What the agent does:** Calls `get_body_composition_trend` with a 90-day window. Analyzes the returned time series to identify direction (declining, flat, oscillating), rate of change, and inflection points. Compares current values to the patient's goals from the OSI `ai_context` (target body fat 15-17%, target visceral fat 5).

**Grounding layers activated:** OSI briefing (for goal context) and read-only data (for the time series). The agent adds the time dimension — it must reason about trajectories, not just snapshots.

**Reasoning depth:** 1-2 hops. Single-domain, but requires temporal reasoning and goal comparison.

### Level 3 — Interpreted Comparison

**Example query:** *"Are my thyroid levels normal?"*

**What the agent does:** Calls `get_latest_labs(category='thyroid')` to retrieve TSH, Free T4, and Free T3. Compares each value against two sets of thresholds from `reference_ranges`: the standard medical range and the integrative-medicine optimal range. Flags values that are within the standard range but outside the tighter optimal range (e.g., "TSH 3.2 is within the standard range of 0.4-4.0 but above the optimal range of 0.5-2.5").

**Grounding layers activated:** OSI briefing, read-only data, and reference ranges. The agent now makes clinical judgments, not just data retrieval. The answer is qualitative ("normal by standard criteria, suboptimal by integrative criteria") rather than just a number.

**Reasoning depth:** 2 hops. Retrieve the data, then compare against thresholds. This is the first level where the agent's answer could differ from a naive lookup.

### Level 4 — Causal Tracing

**Example query:** *"Is my sleep apnea affecting my insulin resistance?"*

**What the agent does:** Calls `get_patient_context` (learns about moderate OSA, AHI 18.1). Calls `get_latest_labs(category='metabolic')` (retrieves HOMA-IR 3.3, elevated). Calls `get_knowledge_graph_neighbors('obstructive_sleep_apnea')` and `get_knowledge_graph_neighbors('insulin_resistance')` to trace the causal chain: OSA → sleep fragmentation → cortisol elevation (HPA axis) → insulin resistance → visceral fat accumulation. Each edge returns a mechanism and evidence level. Calls `get_correlations` to check whether the patient's own data supports the theoretical chain (stress vs. weight r=-0.40, consistent with a cortisol-mediated effect). Surfaces divergences between theory and observation.

**Grounding layers activated:** OSI briefing, read-only data, knowledge graph, and empirical correlations. Four of the six grounding layers are active. The agent must cross domain boundaries (sleep → endocrine → metabolic → body composition) and reconcile theoretical predictions with empirical evidence.

**Reasoning depth:** 3-4 hops. This is analogous to KRAGEN's multi-hop biomedical reasoning and GRADE's high reasoning depth cells. The answer requires chaining multiple knowledge graph edges and checking each against data.

### Level 5 — Holistic Synthesis

**Example query:** *"Is my health improving overall?"*

**What the agent does:** Activates nearly all 13 tools across all six grounding layers. Calls `get_body_composition_trend` (is weight going down while muscle is preserved?), `get_latest_labs` and `get_flagged_labs` (are metabolic markers improving?), `get_cpap_summary` (is OSA treatment effective?), `get_activity_summary` and `get_weekly_overview` (is exercise consistent?), `get_sleep_study_results` (what does the polysomnography show?). Calls `get_knowledge_graph_neighbors` to understand how these domains interact. Calls `get_correlations` to check if expected cross-domain effects are materializing. Must weigh competing signals — perhaps weight is stalling but HOMA-IR is improving because CPAP therapy is reducing nocturnal cortisol. Must prioritize which findings matter most for the patient's stated goals. Must synthesize everything into a coherent narrative with appropriate caveats and confidence levels.

**Grounding layers activated:** All six — OSI briefing, read-only data tools, knowledge graph reasoning, empirical correlations, reasoning patterns (to avoid incomplete analysis), and cite-or-caveat (to acknowledge data gaps and state confidence).

**Reasoning depth:** 5+ hops across multiple domains. No existing RAG benchmark captures this level well. Adaptive-RAG's "complex" tier and GRADE's highest difficulty cells approximate it, but the cross-domain synthesis and competing-signal resolution go beyond what current multi-hop QA benchmarks measure.

> **Design Decision:** The five levels are not just a descriptive taxonomy — they also serve as a design tool. When writing few-shot examples, each example should target a specific level to teach the agent the appropriate depth of reasoning. When testing, the integration test suite should include queries from each level to ensure the agent handles the full spectrum. And when evaluating agent performance, measuring accuracy at each level separately reveals whether the agent's weaknesses are in data retrieval (Level 1-2), clinical interpretation (Level 3), causal reasoning (Level 4), or holistic synthesis (Level 5).

---

## Transferable Patterns

This project demonstrates several architectural patterns that are transferable to other domains. Whether you are building an agent for finance, supply chain, engineering diagnostics, or any other domain with structured data and causal relationships, these patterns apply.

**Semantic layer as agent briefing.** The OSI model's `ai_context` block is a structured, natural-language briefing that any AI agent can read to understand a domain without training. This replaces ad-hoc prompt engineering with a portable standard. If you are building an agent for a new domain, start by writing a semantic layer that describes the data, the tools, and the reasoning patterns. The agent reads this first for every question, which means you can change the agent's understanding of the domain by editing a YAML file rather than rewriting prompts.

**Knowledge graph for causal reasoning.** The agent does not just report numbers -- it reasons about physiological chains. When a user asks about weight trends, the agent can trace the path from caloric balance through metabolic rate to body composition, checking each edge against empirical data. This pattern applies to any domain with causal relationships: in finance, you might have edges from interest rates to housing demand to construction activity; in supply chain, from raw material prices to production costs to delivery timelines.

**Empirical correlations ground the theory.** The knowledge graph encodes what *should* happen based on medical literature; the correlations show what *actually* happened in this patient's data. The agent uses both and flags discrepancies. This "theory vs. observation" pattern is powerful in any domain where you have both domain expertise and historical data.

**MCP as the universal tool layer.** One MCP server works with Cowork, Claude Code, and the Agent SDK. Tools are defined once and consumed by multiple interfaces. If you find yourself building the same data access functions for different clients, MCP gives you a single implementation with multiple transports.

**Read-only agent with separate write pipeline.** The agent reads freely but never mutates data. Data ingestion happens through a separate script (`load_csv.py`) run by a human. This is critical for trust in health applications, but the pattern applies broadly. Any agent touching sensitive data -- financial records, customer data, production systems -- benefits from a clear read/write separation where the agent can explore data freely but changes go through a controlled, auditable pipeline.

**Three numbered modules following the logical data flow.** Module 1 (data) changes when devices change. Module 2 (knowledge) changes when science evolves. Module 3 (agent) changes when interaction needs evolve. Different rates of change, different modules -- and the numbering makes the dependency direction obvious. This separation means you can swap the entire agent interface (say, from Streamlit to a mobile app) without touching the data or knowledge layers.

> **Design Decision:** The project uses SQLite rather than PostgreSQL or a cloud database. This is not because SQLite is the best database for production health analytics. It is because SQLite is a single file that requires zero configuration, runs on every platform, and can be committed to a repository. For a reference architecture meant to be cloned and studied, the reduction in setup friction is worth the tradeoff in features. The same architecture would work with any SQL database by changing the connection string in the tool layer.

---

## Technology Stack

- **Python 3.10+** -- All scripts, tools, MCP server, and Streamlit app
- **SQLite 3** -- Relational database (zero-config, single-file, portable, read-only access from agent)
- **Streamlit** -- Browser-based chat interface with reasoning transparency
- **Anthropic Python SDK** -- Claude API client for the tool-use loop (model: `claude-sonnet-4-6`)
- **OSI v2.0** -- Open Semantic Interchange specification (vendor-neutral YAML with ai_context, tool_mapping, reasoning_patterns)
- **Knowledge graph** -- 127 physiological nodes, 129 edges with `data_support` (Pearson r) and `lag_weeks` annotations
- **MCP** -- Model Context Protocol for agent-tool communication (stdio transport, used by Claude Code / Cowork)
- **Claude Agent SDK** -- Powers the standalone CLI agent (alternative to Streamlit)
- **PubMed** -- Medical literature search (via PubMed MCP or manual caching)
- **pandas** -- Data table rendering in the Streamlit reasoning transparency UI

---

## Implementation Status

| Component | Status |
|-----------|--------|
| Module 1: health_data (database, schema, cleaned data, loaders) | Complete |
| Module 2: health_knowledge (OSI v2.0, knowledge graph, correlations, evidence cache) | Complete |
| Module 3: MCP server (13 tools, 26 integration tests passing) | Complete |
| Module 3: System prompt, tool guide, 3 few-shot examples | Complete |
| Module 3: Streamlit chat interface with reasoning transparency | Complete |
| Module 3: Standalone CLI agent (interactive + physician mode) | Complete (SDK may have API instability) |

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your API key
#    Create 3_health_agent/agent/.env with:
#    ANTHROPIC_API_KEY=sk-ant-...

# 3. Launch the Streamlit chat
cd 3_health_agent/app
streamlit run health_chat.py
```

The app opens in your browser at `http://localhost:8501`. Type a health question and watch the agent reason through it -- every tool call, knowledge graph traversal, and data query is visible inline.

Try these questions to see different reasoning patterns:

- "How is my weight trending?" -- triggers body composition tools, weekly overview, and trend analysis
- "What do my latest lab results show?" -- triggers lab tools, reference range comparison, and flagging
- "How does my sleep affect my weight?" -- triggers knowledge graph traversal, correlation lookup, and causal chain reasoning
- "What does the literature say about visceral fat and insulin resistance?" -- triggers PubMed search and evidence caching

---

## Project History

This project was built iteratively over the course of several weeks in March and April 2026, growing from a simple data analysis exercise into a full agent architecture.

It started as a collection of Python scripts for analyzing body composition and Garmin data, producing static reports in Word format. The reports were useful but required manual re-generation every time new data arrived, and they could not answer follow-up questions.

The next step was structuring the data into a SQLite database with a proper schema and analytical views. This made it possible to answer ad-hoc questions with SQL, but required the user to know what to query and how to interpret the results.

The semantic layer came next. The OSI specification provided a way to encode domain knowledge -- what the data means, how to interpret it, what reference ranges to use -- in a format that an LLM could consume. This was the turning point: instead of writing analysis logic in Python, the domain knowledge lived in a YAML file that both humans and AI agents could read.

The knowledge graph was built to encode physiological relationships that the semantic layer alone could not express -- causal chains with empirical support and temporal lag. The 29 empirical correlations were computed from the patient's own data and annotated onto the graph edges.

Finally, the agent layer was built: first as an MCP server exposing 13 tools, then as a Streamlit chat interface with reasoning transparency, and then as a standalone CLI agent using the Claude Agent SDK. The system prompt and few-shot examples were refined through iterative testing with real clinical questions.

Each layer was built because the previous layer was not enough. The data needed interpretation, the interpretation needed structure, the structure needed an interface that could reason. This bottom-up, need-driven growth is typical of real-world agent projects, and the three-module architecture emerged naturally from it.

---

*Project started: March 2026*
*Architecture: April 2026*
*Agent + Streamlit UI: April 2026*
*Open-source educational rewrite: April 2026*
