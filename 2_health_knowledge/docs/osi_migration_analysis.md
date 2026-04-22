# OSI Migration Analysis
## Making the HealthDB Semantic Layer Compatible with Open Semantic Interchange v1.0

This document is a case study in migrating from scattered, ad-hoc data artifacts to a vendor-neutral industry standard. Nearly every data project starts the same way: schema definitions in SQL, documentation in Markdown, domain knowledge in JSON, and reference data in yet another format. Each artifact makes sense on its own, but together they create a fragmented landscape where no single tool or consumer can see the full picture. The migration described here shows how to consolidate five separate files into one standards-compliant semantic model (OSI v1.0) without losing any information and without disrupting the working system. If you are working on any analytics project that has outgrown its initial file-per-concern approach, the analysis below provides a concrete template for how to evaluate a standard, map your existing artifacts onto it, and plan a non-destructive migration.

---

## What is OSI?

The [Open Semantic Interchange](https://open-semantic-interchange.org/) (v1.0, finalized January 27, 2026) is a vendor-neutral, Apache 2.0–licensed YAML specification for semantic layer definitions. It was developed by a working group anchored by Snowflake, dbt Labs, Salesforce, Tableau, Collibra, Omni, and JPMC.

Its purpose: allow a semantic model defined once to be consumed by any OSI-compatible tool — a BI tool, a data platform, or an AI agent — without translation.

**Reference:** [GitHub: open-semantic-interchange/OSI](https://github.com/open-semantic-interchange/OSI)

---

## The Current Semantic Layer (as-is)

The HealthDB project already has a rich semantic layer, but it is **dispersed across five separate files** in different formats:

| File | Format | What it encodes |
|---|---|---|
| `config/schema.sql` | SQL DDL | Table schemas, column names/types, SQL VIEWs for joins |
| `docs/data_dictionary.md` | Markdown | Column descriptions in prose tables |
| `knowledge_graph/graph.json` | JSON | 127 nodes (metrics/biomarkers) + 129 edges (physiological relationships) |
| `knowledge_graph/correlations.json` | JSON | 29 Pearson r values from actual data |
| `config/reference_ranges.json` | JSON | 60+ biomarker lab ranges |

No single file describes the model completely. A new tool, agent, or analyst must read **all five** and mentally assemble the picture. There is also no standard way for any BI tool or AI agent to automatically ingest these artifacts.

---

## The Target: One OSI YAML

**Output:** `HealthDB/osi_semantic_model.yaml`

A single, self-contained file with five top-level sections:

```
semantic_model:
  ai_context:       ← NEW (replaces graph.json edges + correlations.json)
  datasets:         ← maps from schema.sql tables + data_dictionary.md
  measures:         ← maps from schema.sql CREATE VIEW statements
  dimensions:       ← NEW (were implicit GROUP BY columns in SQL views)
  relationships:    ← maps from JOIN logic in SQL views (now explicit)
```

---

## What Changes — File by File

### 1. `config/schema.sql` — Partially replaced

**What stays:** The SQLite database (`health.db`) does not change. Tables remain exactly as defined. The SQL schema is the physical storage layer and OSI sits on top of it.

**What changes:**
- The `CREATE VIEW` statements (`v_weekly_summary`, `v_monthly_activity_summary`, `v_latest_labs`, `v_flagged_labs`) become **OSI `measures`** and **`relationships`**. The view logic is no longer only accessible to SQL clients — any OSI tool can now understand and execute the same aggregations.
- Column names are still referenced by `fields[].name`, but their **descriptions, units, and clinical context** are now inline in the YAML rather than requiring a separate lookup in the data dictionary.

| SQL Construct | OSI Equivalent |
|---|---|
| `CREATE TABLE body_composition (...)` | `datasets[name=body_composition]` |
| `CREATE VIEW v_weekly_summary AS SELECT ... JOIN ...` | `measures[name=avg_weight_7d, ...]` + `relationships[name=body_comp_to_garmin_weekly]` |
| `CREATE VIEW v_flagged_labs AS SELECT ... WHERE flag IN (...)` | `measures[name=flagged_biomarker_count]` with `FILTER` expression |
| `CREATE INDEX ...` | Unchanged (physical optimization, not semantic) |

---

### 2. `docs/data_dictionary.md` — Absorbed inline

The Markdown data dictionary contained column descriptions in prose tables. Under OSI, **every field description moves inline** as `datasets[].fields[].description`.

**Before (data_dictionary.md):**
```markdown
| visceral_fat | REAL | level | Visceral fat level (1-59 scale) |
```

**After (osi_semantic_model.yaml):**
```yaml
- name: visceral_fat
  type: float
  unit: "level (FitDays 1–59 scale)"
  description: >
    Visceral (organ/abdominal) fat level. MOST CLINICALLY IMPORTANT single metric.
    Risk thresholds: ≤5 optimal, 6–9 normal-high, 10–14 high risk, ≥15 very high.
    Patient: mostly 6.0, holiday peak 8.0. Directly linked to insulin resistance,
    inflammation, CVD risk.
```

The Markdown file can be deprecated. The YAML is now the single source of truth for field documentation.

---

### 3. `knowledge_graph/graph.json` — Split into two destinations

The knowledge graph has two components that migrate differently:

**Nodes (71 entries)** → `datasets[].fields[]`

Each node's `unit`, `description`, and `category` properties map directly into the corresponding OSI field definition. For example:

```json
"visceral_fat": {
  "category": "body_composition",
  "type": "metric",
  "unit": "level",
  "description": "Visceral fat level"
}
```
becomes an enriched field entry in `datasets[name=body_composition].fields[name=visceral_fat]` with clinical context added.

**Edges (129 entries)** → `ai_context.instructions`

The edge structure encodes physiological relationships with `mechanism`, `evidence_level`, `direction_of_effect`, and `prior_strength`. Under OSI, this knowledge moves into the **`ai_context.instructions`** block as natural language — which is exactly the format AI agents consuming OSI models expect.

```json
{
  "source": "resistance_training",
  "target": "muscle_mass",
  "relationship": "increases",
  "mechanism": "Progressive overload triggers myofibrillar hypertrophy",
  "evidence_level": "strong"
}
```
becomes in `ai_context`:
```yaml
Resistance training → muscle_mass (+), BMR (+), testosterone (+),
    IGF-1 (+), insulin resistance (−), sarcopenia_risk (−). [evidence: strong]
```

**graph.json can be deprecated** once the YAML is the authoritative source. The `.graphml` file may still be useful for graph visualization tools.

---

### 4. `knowledge_graph/correlations.json` — Moved to ai_context

The 29 empirical Pearson correlations (e.g., `steps_vs_visceral_fat: r = 0.24`) move into `ai_context.instructions` as labeled data points:

```yaml
EMPIRICAL CORRELATIONS (Pearson r, n = 43 weekly observations)
  steps vs weight:         r = +0.33
  steps vs visceral fat:   r = +0.24
  stress vs weight:        r = −0.40
```

This is important context for any AI agent querying the model — it tells the agent what the data actually showed, not just what physiological theory predicts.

---

### 5. `config/reference_ranges.json` — Stays as a dataset, also surfaces in ai_context

The reference ranges JSON is not eliminated. The `reference_ranges` table in SQLite and the corresponding **OSI dataset** remain. However, the `optimal_range` column — the integrative-medicine targets — is now also explicitly surfaced in `ai_context.instructions` so AI agents can apply the right thresholds without needing a JOIN.

---

## What is Genuinely New (Did Not Exist Before)

Three OSI constructs have no current equivalent anywhere in the project:

### `ai_context` block
The single biggest addition. This is a structured natural-language briefing section that tells any AI agent consuming the model:
- Who the patient is and what the clinical goals are
- Which conditions are active (OSA) and how they affect interpretation
- Which physiological relationships are established (from the knowledge graph)
- What the empirical correlations from the patient's own data show
- What the integrative-medicine reference targets are

No current file serves this purpose for external consumers. The knowledge graph is machine-readable JSON, not agent-ready natural language.

### Named `dimensions`
OSI requires dimensions to be **explicit named objects** with granularities declared. Previously, grouping axes existed only as implicit `GROUP BY` columns in SQL views. An OSI-compatible tool can now understand that `measurement_date` supports `[day, week, month, quarter]` aggregation without parsing SQL.

### Explicit `relationships`
The JOIN logic in `v_weekly_summary` and `v_monthly_activity_summary` is now a first-class semantic object with:
- Explicit cardinality (`many_to_one`)
- A portable `join_expression` in ANSI SQL
- A human-readable description

This allows a BI tool like Tableau or Omni to resolve cross-dataset queries without bespoke SQL views.

---

## Summary Table

| Artifact | Current State | After OSI | Action |
|---|---|---|---|
| `schema.sql` (tables) | Physical schema | Unchanged | No change |
| `schema.sql` (views) | SQL views | Replaced by `measures` + `relationships` | Views can be kept for SQL access; OSI is the semantic layer |
| `data_dictionary.md` | Markdown prose | Absorbed into `fields[].description` | **Deprecated** |
| `graph.json` (nodes) | JSON objects | Migrated to `fields[].description` | **Deprecated** |
| `graph.json` (edges) | JSON objects | Migrated to `ai_context.instructions` | **Deprecated** (keep `.graphml` for visualization) |
| `correlations.json` | JSON key-value | Migrated to `ai_context.instructions` | **Deprecated** |
| `reference_ranges.json` | JSON key-value | Stays as `reference_ranges` dataset; optimal ranges also in `ai_context` | Kept; JSON can be deprecated |
| `osi_semantic_model.yaml` | **Does not exist** | **Created** | New primary artifact |

---

## What an OSI-Compatible Tool Can Now Do

With `osi_semantic_model.yaml` in place, any tool that implements OSI v1.0 can:

1. **Auto-discover** all datasets, fields, and their business descriptions without reading SQL
2. **Execute measures** like `avg_weight_7d` or `cardio_sessions_per_month` without understanding the join logic
3. **Cross-dataset queries** (body composition vs Garmin activity) via the declared `relationships`, with cardinality and join expressions already defined
4. **AI agents** (e.g., Snowflake Cortex, Salesforce Einstein) can read `ai_context` and immediately understand that a rising BMR means muscle gain, that visceral fat ≥ 9 is a risk threshold, and that the patient has OSA as a confounding variable

---

*OSI specification: [open-semantic-interchange.org](https://open-semantic-interchange.org/) | [GitHub](https://github.com/open-semantic-interchange/OSI)*  
*dbt MetricFlow OSI alignment: [dbt Labs blog](https://www.getdbt.com/blog/the-osi-spec-updates)*

> **Key Takeaway:** The most important lesson from this migration is that adopting a standard does not mean starting over. Every existing artifact -- the SQL schema, the Markdown dictionary, the JSON knowledge graph, the correlations file, the reference ranges -- mapped cleanly onto an OSI construct. The standard gave each piece a permanent home and eliminated the need for consumers to mentally assemble the full picture from five separate files. If your project has reached the point where multiple files encode overlapping aspects of the same domain model, look for a vendor-neutral standard that can unify them. The migration cost is modest compared to the ongoing cost of keeping fragmented artifacts in sync.
