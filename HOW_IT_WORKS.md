# How the Personal Health AI Agent Works

This document explains, in detail, how the Personal Health AI Agent software operates — from raw data ingestion through knowledge encoding to the conversational interface that delivers grounded, evidence-based clinical reasoning. A dedicated chapter covers the grounding techniques that prevent hallucination and ensure every recommendation traces back to real data, a knowledge graph edge, or a published citation.

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Module 1 — The Data Layer: "What Happened"](#2-module-1--the-data-layer-what-happened)
3. [Module 2 — The Knowledge Layer: "What Does It Mean"](#3-module-2--the-knowledge-layer-what-does-it-mean)
4. [Module 3 — The Agent Layer: "What Should We Do"](#4-module-3--the-agent-layer-what-should-we-do)
5. [The Tool-Use Loop: How a Question Becomes an Answer](#5-the-tool-use-loop-how-a-question-becomes-an-answer)
6. [Grounding Techniques: How the Agent Avoids Hallucination](#6-grounding-techniques-how-the-agent-avoids-hallucination)
7. [Data Flow Summary](#7-data-flow-summary)

---

## 1. System Overview

The Personal Health AI Agent is a three-module system designed to answer clinical health questions about a specific patient (Eduardo Crivelli, male, 51 years old) with the same rigor a physician would expect: real numbers, physiological reasoning, and cited evidence.

The architecture is split by rate of change. Data changes daily (new weigh-ins, sleep sessions, step counts). Knowledge evolves monthly (new lab results shift reference-range interpretations, new PubMed papers refine mechanisms). The agent interface evolves quarterly (new tools, better prompts, additional few-shot examples). Separating these concerns into three modules means a change in one layer does not ripple into the others.

The three modules form a strict dependency chain: Module 3 (agent) depends on Module 2 (knowledge), which depends on Module 1 (data). No reverse dependencies exist.

```
┌─────────────────────────────────────────────────────────────────────┐
│  Module 3 — Agent Layer                                             │
│  Streamlit Chat  ·  MCP Server  ·  CLI Agent  ·  13 Tools           │
│  System Prompt (8-step workflow)  ·  Few-shot Examples               │
├─────────────────────────────────────────────────────────────────────┤
│  Module 2 — Knowledge Layer                                         │
│  OSI Semantic Model  ·  Ontology (214 classes)  ·  Knowledge Graph  │
│  Correlations (29 pairs)  ·  Metrics (73)  ·  PubMed Citations (40+)│
├─────────────────────────────────────────────────────────────────────┤
│  Module 1 — Data Layer                                              │
│  SQLite (17 tables, 6 views)  ·  5 Data Sources  ·  Loader Pipeline │
│  Raw → Cleaned → Database                                           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Module 1 — The Data Layer: "What Happened"

Module 1 is the data warehouse. It collects raw health data from five sources, normalizes it through a three-stage pipeline, and stores everything in a single SQLite database. No interpretation happens here — only facts.

### 2.1 Data Sources

The system ingests data from five distinct sources, each representing a different aspect of the patient's health:

**FitDays BIA Scale** provides daily body composition measurements — over 45 metrics per weigh-in, including total weight, body fat percentage, visceral fat level, muscle mass, skeletal muscle percentage, basal metabolic rate, body water, bone mass, and segmental fat and muscle readings for each limb. The scale uses bioelectrical impedance analysis, which means it also records raw impedance values that could be useful for custom calculations.

**Garmin Connect** supplies wearable data: weekly step counts, daily stress scores (derived from heart-rate variability), sleep duration and quality, floors climbed, and monthly activity summaries including specific exercise types like pilates sessions.

**Fleury Labs** is the clinical laboratory that processes Eduardo's blood work. Lab results span 13 categories: hematology, metabolic panel, lipid panel, liver function, thyroid, hormones (testosterone, estradiol, cortisol, DHEA-S, IGF-1), vitamins and minerals, iron studies, inflammation markers (CRP, homocysteine), prostate (PSA), muscle markers (creatine kinase), and serology. Each result carries a reference range and an automatic flag (normal, high, or low).

**ResMed myAir** provides nightly CPAP therapy data: usage hours, residual AHI (apnea-hypopnea index while on therapy), sleep score, and mask leak percentiles (50th, 70th, and 95th). This data is critical for monitoring the effectiveness of OSA treatment.

**Manual records** cover supplements (current regimen with dosages and timing) and surgical history (bilateral knee arthroscopy in 2025).

### 2.2 The Three-Stage Pipeline

Raw data files are never modified. Instead, the pipeline follows three stages:

**Stage 1 — Raw.** Original exports land in `1_health_data/raw/{source}/` exactly as downloaded from each platform. A broken Garmin export only breaks the cleaning step for Garmin data; it does not affect the scale data or the lab results.

**Stage 2 — Cleaned.** Python scripts normalize dates, standardize column names, handle encoding issues, and produce 14 clean CSV files in `1_health_data/cleaned/`. CSV was chosen over Parquet or Arrow for human readability and debuggability — a clinician or data scientist can open these files in any spreadsheet application.

**Stage 3 — Database.** The loader script (`scripts/load_csv.py`) reads the cleaned CSVs and writes them into `database/health.db`, a SQLite database with 17 tables and 6 analytical views. The loader supports two modes: incremental (default, safe to re-run, uses `ON CONFLICT ... DO UPDATE` for idempotency) and full rebuild (`--full` flag, drops and recreates all tables).

### 2.3 The Database Schema

The schema is defined in `config/schema.sql` and covers all clinical domains:

The core clinical tables include `body_composition` (45+ FitDays metrics per row), `lab_results` (biomarker, value, unit, reference range, flag, category), `sleep_studies` (full polysomnography data: AHI, sleep architecture percentages for N1/N2/N3/REM, SpO2 statistics, arousal index), `cpap_sessions` (nightly therapy data), and `imaging_studies` (supporting both numeric values and descriptive findings).

The activity tables include `garmin_steps`, `garmin_stress`, `garmin_sleep`, `garmin_floors`, `garmin_activities`, `garmin_activity_time`, and `garmin_pilates` — all as weekly or monthly aggregates.

Infrastructure tables include `patient_profile`, `reference_ranges` (with both standard and integrative-medicine optimal thresholds), `clinical_observations` (a unified timeline for supplements and events), and `data_sources` (an import registry that tracks every load with timestamp and row count).

Six views pre-join data for common analytical queries: `v_weekly_summary`, `v_monthly_activity_summary`, `v_latest_labs`, `v_flagged_labs`, `v_cpap_weekly`, and `v_imaging_timeline`.

### 2.4 Read-Only Enforcement

The database is opened in read-only mode (`file:health.db?mode=ro`) by the agent layer. Additionally, the `query_health_db` tool in Module 3 explicitly rejects any SQL statement containing `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, or `CREATE`. Four integration tests verify that write attempts are blocked. This design ensures the agent can never corrupt the patient's data.

---

## 3. Module 2 — The Knowledge Layer: "What Does It Mean"

Module 2 transforms raw data into clinical meaning. It holds the domain expertise that the agent needs to interpret numbers, trace physiological chains, and ground its claims in evidence. This module is organized as a four-layer knowledge stack with strict separation of concerns.

### 3.1 Layer 1 — Ontology

Nine OWL/Turtle files in `ontology/` define the biomedical domain formally. They cover anthropometric, metabolic, endocrine, sleep, cardiovascular, renal/hepatic, hematologic, and musculoskeletal concepts, plus a `bridges.ttl` that ties cross-domain relationships together. The ontology currently contains 214 classes, 34 evidence-bearing mechanistic axioms, 76 LOINC-coded biomarkers, and 27 SNOMED-coded conditions.

The ontology is not just a taxonomy — it encodes mechanistic relationships with evidence priors. For example, "WeightLossIntervention downregulates AHI (prior=0.95) [PMID:38908268]" is an axiom that tells the agent: reducing body weight is strongly expected to reduce the apnea-hypopnea index, and there is a specific PubMed paper supporting this claim.

### 3.2 Layer 2 — Data Catalog

dbt-style YAML files in `catalog/` document every data source (FitDays, Garmin, ResMed, Fleury, manual) and all 17 database tables with approximately 220 documented columns. Each entry includes lineage tags and freshness windows. This layer tells the agent what data actually exists, how to find it, and how recently it was updated.

### 3.3 Layer 3 — Metrics

MetricFlow-style YAML files in `metrics/` define 73 clinical metrics across three evidence tiers:

**Tier 1 — Descriptive** (49 metrics) are direct aggregates from the database: latest weight, average sleep duration, CPAP compliance rate, most recent lab values. These answer "what is the current state?"

**Tier 2 — Composite** (17 metrics) are validated clinical scores that combine multiple data points: Metabolic Syndrome score (NCEP ATP III criteria), Sarcopenia Risk (EWGSOP2 thresholds), OSA Severity Index, Cardiovascular Risk Composite (modulated by coronary artery calcium score), and Sleep Debt Score. Each composite metric includes the formula, the clinical guideline it follows, and the PMID for the guideline paper.

**Tier 3 — Predictive** (7 metrics) are forward-looking projections: projected AHI at target weight, projected weight in 30 and 90 days, and estimated weeks to target weight. These carry the highest uncertainty and are always presented with confidence intervals.

### 3.4 Layer 4 — The OSI Semantic Model

The master file `osi_semantic_model.yaml` follows the Open Semantic Integration (OSI) v2.0 format. It is a vendor-neutral orchestration spec that references and assembles layers 1 through 3 without duplicating content. It declares 14 datasets, 20 measures, 8 dimensions, and 4 relationships.

Critically, the OSI file also contains the `ai_context` block — the structured briefing that the agent reads before answering any question. This block is auto-generated by `scripts/generate_ai_context.py` and includes the patient profile, active goals, active diagnoses, key mechanistic relationships with evidence priors, query patterns mapped to metric tiers, tool-to-concept mappings, and clinical reasoning triggers. The `ai_context` block is discussed in detail in [Chapter 6](#6-grounding-techniques-how-the-agent-avoids-hallucination).

### 3.5 The Knowledge Graph

The knowledge graph (`knowledge_graph/graph.json`) encodes physiological relationships between 127 health concepts as a directed graph with 129 edges. Each node represents either a metric (weight, visceral_fat, glucose, HbA1c, testosterone) or an activity (cardio_exercise, resistance_training, pilates). Each edge carries structured metadata:

- **source** and **target**: the two connected concepts.
- **relationship**: the type of connection (e.g., "risk_factor", "reduces", "increases", "determines").
- **direction_of_effect**: "+" (positive/same direction) or "−" (inverse).
- **prior_strength**: a 0-to-1 confidence score derived from the literature.
- **evidence_level**: "strong", "moderate", or "weak".
- **mechanism**: a plain-language explanation (e.g., "Adipose aromatase converts testosterone to estradiol").
- **lag_weeks** (where applicable): how many weeks before an intervention shows measurable results.
- **computed_correlation**: the Pearson r from the patient's own data (0.0 if not yet computed for that pair).

This structure allows the agent to trace causal chains. For example, starting from "OSA", the agent can follow edges to "sleep fragmentation" → "cortisol elevation" → "insulin resistance" → "visceral fat accumulation", and at each step see the mechanism, the evidence level, and whether the patient's own data confirms the theoretical prediction.

### 3.6 Empirical Correlations

The file `knowledge_graph/correlations.json` holds 29 Pearson correlations computed from Eduardo's actual data (sample sizes range from 43 to 106 observations per pair). These are not theoretical predictions — they are statistical relationships observed in the patient's own measurements.

Notable examples: weight correlates with body fat at r=0.73 (as expected), weight with muscle mass at r=0.79 (indicating Eduardo tends to gain or lose both fat and muscle together), and stress score with weight at r=−0.40 (an inverse relationship where higher Garmin stress scores associate with lower weight — possibly reflecting the catabolic effect of stress hormones).

The agent uses these correlations to compare what should happen (according to the knowledge graph) with what actually happened (according to the data). When theory and reality diverge, the agent is trained to flag that divergence explicitly.

### 3.7 Evidence Cache

The `evidence/` folder holds 40 cached PubMed citations in `citations.json`, linked directly to ontology axioms and metric formulas. This creates an auditable chain from raw measurement to clinical claim. The agent can cite specific PMIDs when making non-obvious recommendations, and the `search_and_cache_evidence` tool can fetch new citations from PubMed when the local cache does not cover a question.

---

## 4. Module 3 — The Agent Layer: "What Should We Do"

Module 3 is the conversational interface. It takes the data from Module 1 and the knowledge from Module 2 and makes them accessible through an AI agent powered by Claude. The agent can answer health questions, trace physiological chains, and generate evidence-based recommendations.

### 4.1 Two Interfaces, One Tool Layer

The system offers two interfaces that share the same underlying tool functions:

**The Streamlit Chat** (`app/health_chat.py`, approximately 550 lines) is the primary day-to-day interface. It calls the Claude API directly via the Anthropic Python SDK and implements the tool-use loop manually (described in detail in Chapter 5). Each tool call renders inline as an expandable panel showing timing, inputs, and structured results with tables and charts. This transparency lets the user see exactly what data the agent consulted before reaching its conclusion.

**The Standalone CLI Agent** (`agent/standalone_agent.py`) uses the Claude Agent SDK and starts the MCP server as a subprocess over stdio transport. It supports a `--physician` flag that reformats all output for Eduardo's physician (Dra. Mariza) with SI units, PMID citations, and a structured Assessment → Data → Mechanism → Evidence → Recommendation format.

**The MCP Server** (`mcp_server/server.py`) wraps the same tool functions for consumption by MCP-compatible clients such as Claude Code or Cowork. It exposes 13 tools over the stdio transport protocol.

### 4.2 The 13 Tools

The tools are organized across five modules in `mcp_server/tools/` and cover every data domain in the system:

**Context tools** include `get_patient_context`, which loads the `ai_context` block from the OSI semantic model. This is always the first tool the agent calls — it provides the patient profile, active goals, diagnoses, and clinical reasoning triggers.

**Database tools** include `query_health_db` (raw SQL with write protection), `get_body_composition_trend` (weight, body fat, muscle mass over time), `get_cpap_summary` (therapy compliance and residual AHI), `get_weekly_overview` (cross-domain weekly snapshot), `get_activity_summary` (exercise patterns), and `get_sleep_study_results` (polysomnography data).

**Lab tools** include `get_latest_labs` (most recent values by category), `get_flagged_labs` (only abnormal results), and `get_biomarker_history` (longitudinal trend for a specific biomarker).

**Knowledge tools** include `get_knowledge_graph_neighbors` (traverses the graph from a given concept, returning connected nodes with mechanisms and evidence levels) and `get_correlations` (returns the 29 empirical Pearson correlations from the patient's data).

**Evidence tools** include `search_and_cache_evidence` (queries PubMed, caches results locally, and returns abstracts with PMIDs).

### 4.3 The System Prompt and 8-Step Clinical Reasoning Workflow

The system prompt (`prompts/system_prompt.md`) is sent as the `system` parameter in every Claude API call. It defines an 8-step workflow that structures how the agent approaches every health question:

**Step 1 — Orient.** Call `get_patient_context` first, always. This loads the OSI `ai_context` block so the agent knows who the patient is, what the goals are, and what diagnoses are active.

**Step 2 — Gather.** Use the named tools for common queries (body composition trends, latest labs, CPAP data). Resort to `query_health_db` with raw SQL only for ad-hoc questions that no named tool covers.

**Step 3 — Reason.** Trace physiological chains via `get_knowledge_graph_neighbors`. If the question is about insulin resistance, the agent should follow the graph from that node to discover connections to OSA, cortisol, visceral fat, and exercise — each with a mechanism and evidence level.

**Step 4 — Compare.** Check the patient's values against both standard medical reference ranges and integrative-medicine optimal ranges (which are typically tighter). The `reference_ranges` table stores both thresholds.

**Step 5 — Correlate.** Cross-reference knowledge graph predictions against the patient's empirical correlations. If the graph says "exercise should reduce visceral fat" but the correlations show a weak relationship (r=0.24 for steps vs. visceral fat), the agent should surface that gap.

**Step 6 — Search.** Query PubMed only after exhausting local data and knowledge. Cite by PMID. Never invent citations.

**Step 7 — Synthesize.** Lead with the clinical insight, use specific numbers from the tools, and connect findings across domains. For example: "Your HOMA-IR of 3.3 suggests insulin resistance, which the knowledge graph links to your moderate OSA (AHI 18.1) via the cortisol pathway. Your empirical data shows a stress-weight correlation of r=−0.40, which is consistent with this mechanism."

**Step 8 — Caveat.** State the confidence level of the analysis. Recommend discussing significant findings with the physician. Acknowledge data gaps (no blood pressure measurements, no waist circumference, no grip strength).

### 4.4 Few-Shot Examples

Three worked examples in `prompts/examples/` show the agent what "good" looks like: a lab interpretation with knowledge graph tracing, a 90-day body composition trend analysis with empirical correlations, and a literature search with PMID citations. Each example includes an educational "About This Example" section explaining the prompt engineering technique being demonstrated.

---

## 5. The Tool-Use Loop: How a Question Becomes an Answer

When the user types a question into the Streamlit chat, the following sequence occurs:

**Step 1 — Preparation.** The app assembles a message payload containing the conversation history plus the user's new question. It attaches the system prompt (with the 8-step workflow) and the JSON schemas for all 13 tools. This payload is sent to the Claude API.

**Step 2 — Claude's first response.** Claude reads the system prompt, recognizes it should call `get_patient_context` first (as instructed), and returns a response with `stop_reason: "tool_use"` containing one or more tool call requests. Each request specifies the tool name and the input parameters.

**Step 3 — Local execution.** The Streamlit app receives the tool call requests and executes them as local Python function calls. A `TOOL_DISPATCH` dictionary maps tool names to lambda functions. For database tools, this means running SQL queries against `health.db`. For knowledge tools, this means loading and traversing `graph.json` or `correlations.json`. For context tools, this means parsing `osi_semantic_model.yaml`. No health data leaves the machine during tool execution.

**Step 4 — Results returned.** The app packages the tool results and sends them back to Claude as a follow-up message. Claude can now inspect the actual data: lab values, body composition trends, graph neighbors, correlation coefficients.

**Step 5 — Iteration.** Claude may request additional tool calls if the first round of data was not sufficient. For example, after seeing flagged labs, Claude might call `get_knowledge_graph_neighbors` to understand the physiological connections, and then `get_correlations` to check empirical support. The loop repeats: Claude requests tools, the app executes them, results go back.

**Step 6 — Final answer.** When Claude has gathered enough data to answer the question, it returns a response with `stop_reason: "end_turn"` — a natural-language answer that references specific numbers from the tools, traces physiological chains from the knowledge graph, cites PMIDs where relevant, and includes appropriate caveats.

Throughout this process, the Streamlit interface renders each tool call as an expandable panel, so the user can see exactly what data the agent consulted. This transparency is a core design goal: the user should never have to wonder "where did that number come from?"

---

## 6. Grounding Techniques: How the Agent Avoids Hallucination

This is the central design challenge of the system. Large language models are known to hallucinate — to generate plausible-sounding but factually incorrect information. In a health context, hallucination is not just annoying; it is dangerous. A fabricated lab value or an invented physiological mechanism could lead to harmful clinical decisions.

The Personal Health AI Agent addresses this through six interlocking grounding layers. No single layer is sufficient on its own; they work together to make hallucination structurally difficult.

### 6.1 Grounding Layer 1 — The OSI Semantic Model as Agent Briefing

Before the agent answers any question, its first action is to call `get_patient_context`, which loads the `ai_context` block from `osi_semantic_model.yaml`. This block serves as a structured domain briefing — the equivalent of a physician reading a patient's chart before entering the exam room.

The `ai_context` block contains the patient profile (age, sex, active diagnoses, current medications), the patient's explicit goals (body fat reduction, visceral fat reduction, muscle preservation), key mechanistic relationships with evidence priors (e.g., "WeightLossIntervention downregulates AHI, prior=0.95, PMID:38908268"), query-pattern routing (which metric tier to consult for diagnostic, risk, or predictive questions), tool-to-concept mappings (which tool to call for body composition data, which for lab data), and clinical reasoning triggers (e.g., "if the user mentions a weight plateau, check sleep quality, stress, cortisol, and thyroid").

This briefing grounds the agent in the patient's specific context from the very first turn. Without it, the agent would rely on generic medical knowledge from its training data — knowledge that may not apply to a 51-year-old male with moderate OSA, bilateral knee surgery history, and specific cardiometabolic risk factors.

The `ai_context` block is auto-generated by `scripts/generate_ai_context.py` and is never hand-edited. When knowledge changes (new lab results, new diagnoses, updated correlations), the generator is re-run to produce a fresh briefing. This ensures the agent's context is always synchronized with the current state of the knowledge layer.

### 6.2 Grounding Layer 2 — Real Data via Read-Only Tools

Every number the agent cites comes from `health.db` via read-only SQL. The agent cannot invent lab values, body composition measurements, or CPAP compliance numbers — it must query the database through its tools, and those tools enforce read-only access at two levels: the SQLite URI uses `mode=ro`, and the `query_health_db` tool rejects any statement containing write keywords.

This is a fundamental architectural constraint: the agent has no mechanism to inject data into the system. It can only read what the loader pipeline has written. If the agent claims "your fasting glucose is 95 mg/dL", that number either came from the database or the agent is lying — and the tool-call transcript (visible in the Streamlit UI) makes it easy to verify which case applies.

The named tools (`get_latest_labs`, `get_body_composition_trend`, etc.) further constrain the agent by returning structured data in a consistent format. The agent does not need to write SQL for common queries, reducing the risk of malformed queries that return misleading results.

### 6.3 Grounding Layer 3 — Knowledge Graph for Causal Reasoning

When the agent needs to explain why something is happening — not just report what the numbers say — it traverses the knowledge graph via `get_knowledge_graph_neighbors`. This is where the system's causal reasoning lives.

The knowledge graph contains 127 nodes and 129 edges, each edge carrying a mechanism, evidence level, prior strength, and direction of effect. When the agent traces a chain from OSA → sleep fragmentation → cortisol elevation → insulin resistance → visceral fat accumulation, every link in that chain comes from the graph — not from the model's parametric memory.

This matters because LLMs can generate convincing-sounding physiological explanations that are subtly wrong. By constraining the agent to follow edges that have been explicitly encoded with mechanisms and evidence levels, the system ensures that causal claims are grounded in curated medical knowledge rather than statistical patterns in training data.

The graph also encodes temporal information via `lag_weeks` on applicable edges. When the agent says "expect to see changes in body composition 2-4 weeks after starting resistance training", that estimate comes from the graph, not from a general guess.

### 6.4 Grounding Layer 4 — Empirical Correlations as Reality Check

The knowledge graph encodes what should happen according to medical literature. The empirical correlations (`correlations.json`) record what actually happened in this specific patient's data. The agent is trained to compare the two and flag divergences.

For example, the knowledge graph predicts that increased physical activity should reduce visceral fat (a well-established relationship). But Eduardo's empirical data shows only a weak correlation between steps and visceral fat (r=0.24, n=43). This divergence could mean several things: the step count may not capture the type of exercise that most effectively reduces visceral fat (resistance training versus walking), the observation period may be too short, or confounding variables may be at play.

The agent does not try to resolve the divergence definitively. Instead, it surfaces it: "The knowledge graph predicts that increased activity should reduce visceral fat, but your empirical data shows only a weak correlation (r=0.24). This may indicate that step count alone is not the most relevant activity metric for visceral fat reduction."

This layer prevents the agent from making confident claims that contradict the patient's own data. It is the difference between saying "exercise reduces visceral fat" (a generic claim) and "exercise is expected to reduce visceral fat, but your data shows a weaker relationship than expected" (a grounded, patient-specific claim).

### 6.5 Grounding Layer 5 — Reasoning Patterns as Clinical Guardrails

The `ai_context` block includes encoded clinical heuristics in the form of trigger → check → explanation rules. These are not arbitrary rules; they are patterns derived from clinical practice that prevent the agent from jumping to conclusions.

For example, when a user mentions a weight plateau despite caloric deficit, the reasoning pattern triggers the agent to check sleep quality, stress levels, cortisol, and thyroid function before concluding that the diet is not working. Without this guardrail, the agent might simply recommend eating less — a common but often incorrect response that ignores the hormonal and metabolic factors that frequently stall weight loss in men over 50.

The reasoning patterns also guide tool selection. Instead of the agent deciding on its own which tools to call (and potentially missing important data), the patterns specify which checks are clinically relevant for each type of question. This reduces the risk of the agent providing a superficially correct but clinically incomplete answer.

### 6.6 Grounding Layer 6 — Cite or Caveat

The system prompt imposes a final constraint: for any non-obvious clinical claim, the agent must either cite a specific PMID or explicitly state that the claim is based on general medical knowledge without specific evidence support. The agent must also state its confidence level and recommend discussing significant findings with the physician.

This layer operates at the output level — it does not prevent hallucination during reasoning, but it forces the agent to be transparent about the basis for its claims. A claim backed by "PMID:38908268" can be independently verified. A claim labeled "moderate confidence, based on general endocrinology principles, discuss with your physician" is appropriately hedged.

The `search_and_cache_evidence` tool supports this layer by allowing the agent to fetch PubMed citations on the fly. When the local evidence cache does not cover a question, the agent can search for relevant papers, cache them locally for future use, and cite them in its answer.

### 6.7 How the Six Layers Work Together

No single grounding layer is sufficient. The OSI briefing orients the agent but does not prevent it from inventing numbers. The read-only tools prevent invented numbers but do not ensure correct interpretation. The knowledge graph provides correct interpretation but does not account for individual variation. The empirical correlations account for individual variation but do not explain mechanisms. The reasoning patterns prevent incomplete analysis but do not ensure evidence backing. The cite-or-caveat requirement ensures transparency but relies on the other layers providing correct underlying information.

Together, the six layers create a system where hallucination requires simultaneous failure at multiple points — the agent would need to bypass tool-use, ignore the knowledge graph, disregard empirical correlations, skip reasoning patterns, and fabricate citations, all while the tool-call transcript is visible to the user. This does not make hallucination impossible, but it makes it structurally difficult and easy to detect.

---

## 7. Data Flow Summary

To tie everything together, here is the complete data flow from a raw weigh-in to a grounded clinical recommendation:

**Data ingestion.** Eduardo steps on the FitDays scale. The scale syncs to the app, and the CSV export lands in `1_health_data/raw/scale/`. The loader script (`load_csv.py`) cleans and normalizes the data, then upserts it into `health.db`.

**Knowledge update.** If new lab results arrive or the knowledge graph is updated, `scripts/generate_ai_context.py` regenerates the `ai_context` block in the OSI semantic model. The empirical correlations are recomputed if new data changes the statistical relationships.

**Question.** Eduardo opens the Streamlit chat and asks: "How is my insulin sensitivity trending?"

**Orient.** The agent calls `get_patient_context` and learns that Eduardo has moderate OSA, active goals around cardiometabolic risk reduction, and that insulin resistance is a known concern.

**Gather.** The agent calls `get_latest_labs(category='metabolic')` and retrieves HOMA-IR 3.3 (high), fasting insulin 14 mU/L, and fasting glucose 95 mg/dL.

**Reason.** The agent calls `get_knowledge_graph_neighbors('insulin_resistance')` and traces connections: OSA → cortisol (+) → insulin resistance (+), exercise → insulin resistance (−), visceral fat → insulin resistance (+).

**Correlate.** The agent calls `get_correlations` and finds stress vs. weight r=−0.40 and steps vs. visceral fat r=+0.24.

**Synthesize.** The agent combines all findings: "Your HOMA-IR of 3.3 indicates elevated insulin resistance. The knowledge graph links this to your moderate OSA (AHI 18.1) via the cortisol pathway, and to your visceral fat level. Your empirical data shows a moderate stress-weight correlation (r=−0.40), consistent with cortisol-mediated effects. CPAP therapy, which you resumed on March 31, is expected to help — the graph predicts that effective CPAP reduces residual AHI and downstream cortisol elevation."

**Caveat.** "Confidence: moderate. HOMA-IR of 3.3 is above the optimal threshold of 1.0-2.0 but below the diabetes diagnostic range. The OSA → cortisol → insulin resistance chain is well-supported (evidence level: strong) but we lack direct cortisol measurements to confirm the intermediate step. Recommend discussing with Dra. Mariza at your next consultation."

Every number in that answer came from a tool call. Every causal chain came from the knowledge graph. Every empirical comparison came from the correlations file. And the caveat explicitly acknowledges the missing data point (direct cortisol measurement). This is what grounded clinical reasoning looks like.
