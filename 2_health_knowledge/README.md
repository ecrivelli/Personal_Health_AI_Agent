# Module 2: health_knowledge — "What does it mean"

## What You'll Learn

By studying this module you will gain practical exposure to:

- **Semantic layers** -- how to sit a meaning layer on top of raw data so that both humans and AI agents query concepts, not columns.
- **Knowledge graphs** -- modeling real-world relationships (biological mechanisms, clinical evidence) as typed nodes and edges.
- **Ontology design with OWL** -- using the W3C standard Web Ontology Language to define classes, properties, and axioms that a machine reasoner can check for consistency.
- **Data catalogs (dbt-style)** -- documenting every table, column, lineage path, and freshness window in vendor-neutral YAML that tooling across the modern data stack can consume.
- **Metric tiers** -- separating descriptive aggregates, validated composite scores, and predictive projections so that evidence requirements scale with clinical risk.
- **Evidence-based scoring** -- linking every formula and axiom back to PubMed citations, creating an auditable chain from raw measurement to clinical interpretation.

## Why a knowledge layer?

A knowledge layer is the interpretive bridge between "data we collected" and "actions we should take." Raw tables tell you that a fasting glucose value was 102 mg/dL on a given date; the knowledge layer tells you that 102 mg/dL exceeds the optimal threshold, that fasting glucose mechanistically relates to insulin resistance via hepatic gluconeogenesis, and that a published scoring formula (NCEP ATP III) counts it as one criterion toward metabolic syndrome. Without this separation, clinical logic ends up scattered across SQL queries, application code, and prompt templates -- impossible to audit, version, or reuse. By isolating knowledge into its own module with formal schemas, you get a single source of truth that the AI agent, a BI dashboard, or a future clinician reviewer can all consume through the same interface.

The semantic and intelligence layer. Second in the logical sequence: interpret the facts collected by Module 1. Owns concept definitions, clinical relationships, evidence-based scoring rules, and the LLM agent's briefing context.

## Four-layer data stack (architecture v2)

This module implements a proper data stack with strict separation of concerns:

```
┌──────────────────────────────────────────────────────────────────┐
│  Layer 4  osi_semantic_model.yaml                                │
│  Thin orchestration spec — references layers 1-3                 │
│  Vendor-neutral OSI v1.0 format                                  │
└──────────────────────────────────────────────────────────────────┘
          │ references          │ references          │ references
          ▼                     ▼                     ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│ Layer 1         │  │ Layer 2         │  │ Layer 3         │
│ Ontology        │  │ Data Catalog    │  │ Metrics         │
│ OWL/Turtle      │  │ dbt YAML        │  │ MetricFlow YAML │
│ + LOINC, SNOMED │  │ + lineage tags  │  │ (3 tiers)       │
└─────────────────┘  └─────────────────┘  └─────────────────┘
          │
          └─► Cross-cutting: evidence/ (PubMed citations)
```

See `docs/architecture_v2.md` for the full rationale and migration plan.

## Contents

| Path | Purpose |
|------|---------|
| `ontology/` | Layer 1 — OWL Turtle ontologies (9 domain files + bridges) |
| `catalog/` | Layer 2 — dbt-style YAML for every source and table |
| `metrics/` | Layer 3 — MetricFlow YAML organized by tier (descriptive / composite / predictive) |
| `osi_semantic_model.yaml` | Layer 4 — orchestration spec (references layers 1-3) |
| `evidence/` | Cross-cutting — cached PubMed citations + reasoning log |
| `scripts/` | Validators, generator, sync, reasoner, health check |
| `docs/` | Architecture, agent integration guide, migration notes |
| `archive/` | v1 files preserved for reference |

## Quickstart

**Open the ontology in Protégé:** `ontology/bridges.ttl` (auto-imports all domains)

**Generate the agent briefing:**
```bash
python scripts/generate_ai_context.py --update-osi
```

**Run the unified health check:**
```bash
python scripts/health_check_knowledge.py
```

**Full sync after data or knowledge changes:**
```bash
python scripts/sync_layers.py --apply
```

## Key numbers (current state)

| Layer | Scale |
|-------|-------|
| Ontology | 214 classes, 34 evidence-bearing axioms, 9 domains, 76 LOINC-coded biomarkers, 27 SNOMED-coded conditions |
| Catalog | 5 raw sources, 17 cataloged DB tables, ~220 documented columns |
| Metrics | 73 metrics total — 49 Tier 1, 17 Tier 2, 7 Tier 3 |
| Evidence | 37 cached PubMed citations |
| OSI | 14 datasets, 20 measures, 8 dimensions, 4 relationships |

## Scripts

| Script | Purpose |
|--------|---------|
| `generate_ai_context.py` | Builds the natural-language briefing for LLM agents from layers 1-3 |
| `sync_layers.py` | Runs the generator + health check after layer changes (dry-run or --apply) |
| `validate_catalog.py` | Cross-checks catalog ↔ database ↔ ontology |
| `validate_metrics.py` | Cross-checks metrics ↔ catalog ↔ ontology |
| `validate_osi.py` | Cross-checks OSI ↔ all layers |
| `evidence_audit.py` | Reports PMID coverage across ontology axioms and metric formulas |
| `reason_ontology.py` | Light-weight consistency/coherence check on the OWL ontology |
| `health_check_knowledge.py` | Unified report across all five checks |
| `sync_osi_graph.py` | DEPRECATED — v1 sync script, now a stub redirecting to sync_layers.py |

## When This Module Changes

- Medical understanding evolves → add axioms in `ontology/domains/*.ttl`
- New data source appears → new file in `catalog/sources/` and `catalog/tables/`
- New clinical score validated → new file in `metrics/tier2_composite/`
- New PubMed evidence → append to `evidence/citations.json`

After any change, run `sync_layers.py --apply` to regenerate the agent context.

## Dependencies

- **Module 1 (`1_health_data/`)** — the catalog layer references tables in `health.db`
- **Python packages**: `rdflib`, `pyyaml`
- **External tools (optional)**: Protégé Desktop for ontology editing, HermiT/Pellet for full OWL 2 reasoning

## For agents and future maintainers

- The agent integration guide is in `docs/agent_integration_guide.md` — read this to understand how `3_health_agent/` should consume this stack.
- The architecture v2 spec is in `docs/architecture_v2.md` — read this to understand why the layers are separated this way.
