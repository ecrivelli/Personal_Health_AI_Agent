# Agent Integration Guide — consuming the Knowledge Stack

Most tutorials on building AI agents focus on prompt engineering or tool calling in isolation. This guide addresses a question that is just as important but far less documented: how does an AI agent actually consume structured knowledge at runtime? The patterns described here show how to give an agent a layered understanding of a domain so that it can do more than generate fluent text -- it can reason over real data, apply clinical thresholds, trace causal mechanisms, and cite published evidence. If you are building any kind of knowledge-grounded agent (health, finance, engineering, legal), the integration patterns in this document transfer directly.

> **Design Decision:** The guide organizes all possible user questions into four archetypal types -- diagnostic, risk assessment, predictive, and mechanistic. This is not arbitrary. Each type maps to a different layer of the knowledge stack and requires a different reasoning strategy. By classifying the question first, the agent avoids the common failure mode of trying to answer everything with the same tool or the same level of confidence. This "question-type routing" pattern is a lightweight but powerful way to add structure to agent behavior without building a complex orchestration framework.

How the future agent in `3_health_agent/` should consume the four-layer knowledge stack built in Module 2.

> See `docs/architecture_v2.md` for the architecture rationale and `agent_architecture_proposal.md` for the MCP-server plan.

## The four layers and the agent's entry points

```
┌────────────────────────────────────────────────────────────────┐
│  osi_semantic_model.yaml (Layer 4) — single entry point        │
│  The agent should read THIS FIRST on every new conversation.   │
└────────────────────────────────────────────────────────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
 ┌───────────────┐   ┌───────────────┐   ┌───────────────┐
 │ ontology/     │   │ catalog/      │   │ metrics/      │
 │ (SPARQL)      │   │ (YAML read)   │   │ (SQL compile) │
 └───────────────┘   └───────────────┘   └───────────────┘
         │                   │                   │
         └───────────────────┴───────────────────┘
                             ▼
                   1_health_data/database/health.db
                   (actual measurements — read-only)
```

## How an agent answers a question

Four archetypal question types, mapped to the layer that answers them:

### 1. Diagnostic ("How is my X trending?")

**Layer:** Metrics Tier 1 (descriptive)
**Path:**
1. Read OSI YAML → find the relevant `measures[]` entry by keyword match
2. Resolve `meta.metric_ref` → open the metric definition in `metrics/tier1_descriptive/`
3. Execute the metric's SQL (or have the MCP server do so) against `health.db`
4. Report the value with its `meta.unit` and `meta.target_optimal_*` bounds

**Example:**
```
User: "How is my insulin sensitivity trending?"
Agent: Consults OSI → finds `latest_homa_ir` measure → resolves to
       metrics/tier1_descriptive/lab_summary.yml#latest_homa_ir → runs SQL →
       reports: "Latest HOMA-IR is 3.3 (2026-01-30), above the optimal target
                of <1.5. You have 3 historical values since 2024; trend is
                [render with chart tool]."
```

### 2. Risk assessment ("Do I have metabolic syndrome?")

**Layer:** Metrics Tier 2 (composite scores)
**Path:**
1. OSI → `metabolic_syndrome_score` measure
2. Resolve → `metrics/tier2_composite/metabolic_syndrome.yml`
3. Note the metric's `meta.missing_components` — agent must surface these
4. Note the metric's `meta.formula_citation.pmid` — cite inline
5. Execute → report score + threshold interpretation + missing-data caveat

**Example:**
```
User: "Do I have metabolic syndrome?"
Agent: "Based on your available data, your ATP III-derived score is 3 —
        meeting the criteria for metabolic syndrome [PMID:11368702]. You
        have: central adiposity (visceral fat = 10), elevated triglycerides,
        low HDL. Note: blood pressure isn't measured in your data — the
        full score could be 4/5 depending on your BP. Recommend home BP
        monitoring to confirm."
```

### 3. Predictive ("What if I reach 95 kg?")

**Layer:** Metrics Tier 3 (predictive, strong-evidence-only)
**Path:**
1. OSI → `projected_ahi_at_target_weight` measure
2. Resolve → `metrics/tier3_predictive/projected_ahi.yml`
3. Read `meta.formula_summary`, `confidence`, `caveats` — all must be in the response
4. Execute → report projection + confidence + model limitations

**Example:**
```
User: "What would my AHI be at 95 kg?"
Agent: "Based on the dose-response from PMID 38908268 (Sleep Med Rev 2024:
        ~3% AHI reduction per 1% body weight loss), your projected diagnostic
        AHI at 95 kg would be approximately 15.0 events/h (down from 18.1).
        Confidence: moderate — this is a population-mean relationship with
        ±50% individual variability. Note: AHI rarely drops below 5 events/h
        regardless of weight loss due to residual anatomy factors."
```

### 4. Mechanism ("Why does visceral fat affect OSA?")

**Layer:** Ontology (Layer 1) via SPARQL
**Path:**
1. OSI → note the ontology IRIs in `meta.ontology_root_class`
2. SPARQL query the ontology for axioms linking source ↔ target
3. Extract mechanism, evidence level, linked PMID
4. Narrate the mechanism + cite evidence

**Example SPARQL:**
```sparql
PREFIX crv: <https://crivelli.health/ontology/core#>
PREFIX crv-anth: <https://crivelli.health/ontology/anthropometric#>
PREFIX crv-slp: <https://crivelli.health/ontology/sleep#>

SELECT ?mechanism ?pmid WHERE {
    ?ax a owl:Axiom ;
        owl:annotatedSource crv-anth:VisceralFat ;
        owl:annotatedProperty crv:upregulates ;
        owl:annotatedTarget crv-slp:AHI ;
        crv:hasMechanism ?mechanism .
    OPTIONAL { ?ax crv:hasEvidence/crv:hasPMID ?pmid }
}
```

**Example response:**
```
"Visceral fat increases AHI via UpperAirwayCollapse mechanism: excess
 upper-body adiposity narrows the pharyngeal airway and reduces functional
 residual capacity, increasing collapse risk during sleep. This is
 strong-evidence [PMID:38908268]."
```

## MCP server — recommended tool surface

For the `3_health_agent/mcp_server/` component (planned but not yet built), expose these tools:

| Tool name | Purpose | Layer used |
|-----------|---------|-----------|
| `get_osi_model` | Return full OSI YAML for initial agent context | 4 |
| `query_metric(name, **params)` | Execute a metric by name, return value + unit + thresholds | 3 |
| `list_metrics(tier=None, domain=None)` | Discover available metrics | 3 |
| `sparql_ontology(query)` | Execute a SPARQL query against the combined ontology | 1 |
| `explain_axiom(source, target)` | Find and render mechanistic axioms linking two concepts | 1 |
| `get_citation(pmid)` | Look up a cached PubMed citation | evidence/ |
| `run_health_check()` | Return output of unified health_check_knowledge.py | 5 |
| `query_health_db(sql)` | Execute read-only SQL against health.db | 1_health_data |

All tools should be **read-only**. Write paths go through `1_health_data/scripts/load_csv.py` after user review of CSVs.

## Recommended agent system prompt additions

The agent's system prompt should include:

1. **"Read `osi_semantic_model.yaml` first"** — the `ai_context.instructions` block is curated for exactly this purpose
2. **"Use tier-appropriate metrics"** — Tier 1 for diagnostic questions, Tier 2 for risk, Tier 3 for predictions
3. **"Always declare confidence + caveats on Tier 3"** — they're in `meta.caveats`
4. **"Cite PMIDs inline"** — format `[PMID:xxxxxxxx]` when referencing evidence
5. **"Surface missing-data flags"** — `meta.missing_components` is non-empty on MetSyn, Sarcopenia, CV risk; always mention these rather than overclaiming
6. **"Never fabricate dose-responses"** — if no Tier 3 metric exists for the question, say so rather than inventing

## Data flow diagram (request → response)

```
User question
     │
     ▼
[agent reads OSI YAML with ai_context + layer imports]
     │
     ▼
[classify question: diagnostic / risk / predictive / mechanism]
     │
     ▼
[select entry point — measure name, metric file, or SPARQL]
     │
     ▼
[MCP tool call: query_metric / sparql_ontology / query_health_db]
     │
     ▼
[resolve reference (metric_ref, catalog_ref, ontology IRI)]
     │
     ▼
[execute SQL against health.db OR SPARQL against ontology]
     │
     ▼
[format response with unit, threshold, confidence, caveats, PMID]
     │
     ▼
User receives evidence-based answer with appropriate hedging
```

## Keeping the stack fresh

When the underlying facts change (new lab panel, new CPAP data), the data flow is:

1. User runs `python 1_health_data/scripts/load_csv.py` (reloads DB)
2. User runs `python 2_health_knowledge/scripts/sync_layers.py --apply` (regenerates `ai_context`)
3. User runs `python 2_health_knowledge/scripts/health_check_knowledge.py` to verify
4. Agent picks up the refreshed data on next conversation

When the knowledge base itself changes (new ontology axiom, new metric, new citation):

1. User edits ontology/catalog/metric file directly
2. User runs `python 2_health_knowledge/scripts/sync_layers.py --apply`
3. The `ai_context` auto-reflects the change on next agent conversation

## Summary — one-liner for the agent's system prompt

> "To answer any health question for Eduardo, start by reading `2_health_knowledge/osi_semantic_model.yaml`. Use its `measures[]` entries for data queries, its `ai_context.instructions` for patient background, and resolve ontology IRIs via SPARQL only when the user asks about mechanism. Always cite PMIDs inline and surface Tier 2/3 caveats."
