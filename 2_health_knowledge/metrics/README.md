# Metrics Layer (Layer 3)

Not all numbers carry the same weight. A seven-day average of body weight is straightforward arithmetic anyone can verify in a spreadsheet; a metabolic syndrome score combines five biomarkers according to a published clinical formula (NCEP ATP III); a projected AHI at a target weight applies a dose-response curve extracted from a peer-reviewed systematic review. These three kinds of computation differ not just in complexity but in the consequences of getting them wrong. A bad average is inconvenient; a bad clinical score could trigger unnecessary alarm; a bad prediction could influence a treatment decision. Metric tiers formalize that gradient by grouping metrics according to the evidence burden they must meet before they are allowed to exist in the system.

The tier system also serves the AI agent directly. When the agent presents a Tier 1 metric, it can state the value matter-of-factly. When it presents a Tier 2 composite score, it must cite the validated formula and disclose any missing components. When it presents a Tier 3 prediction, it must communicate confidence level, caveats, and the specific PubMed reference behind the dose-response model. By encoding tier membership in the metric's YAML metadata, the agent's reasoning logic does not need to guess how much hedging language to use -- the tier tells it.

> **Design Decision:** Tier 3 follows a strong-evidence-only policy: a predictive metric is shipped only when backed by a published systematic review or RCT in the target population (adults over 50), a quantified dose-response relationship (not merely an association), and a linked PubMed-cited evidence item in the Layer 1 ontology. This conservatism is deliberate. Speculative projections -- however interesting -- erode trust the moment one turns out to be wrong, and in a personal health context the cost of a misleading prediction is higher than the cost of saying "we don't have enough evidence to project that yet." The bar can be lowered for exploratory analysis in notebooks, but anything surfaced through the agent must clear it.

MetricFlow-compatible YAML defining all computed metrics — from simple descriptive aggregates to evidence-based composite scores and predictive projections.

> See `docs/architecture_v2.md` for the full four-layer stack.

## Why three tiers

Metrics come in radically different flavors. Mixing them in one folder hides their semantic differences from BI tools and the agent. We separate them by **what kind of question they answer**:

| Tier | Question | Examples |
|------|----------|----------|
| **Tier 1 — Descriptive** | "What is happening?" — averages, trends, latest values, flags | `avg_weight_30d`, `cpap_compliance_pct`, `flagged_lab_count` |
| **Tier 2 — Composite Clinical Scores** | "What does this combination mean clinically?" — published scoring rules | `metabolic_syndrome_score`, `sarcopenia_risk`, `osa_severity_index` |
| **Tier 3 — Predictive** | "What will happen if X changes?" — evidence-backed projections | `projected_ahi_at_target_weight`, `weight_trajectory_30d` |

**Tier separation matters because of evidence requirements.** Tier 1 metrics are descriptive math — no clinical evidence needed. Tier 2 scores must reference a published validated formula (NCEP ATP III, EWGSOP2, etc.). Tier 3 predictions must reference a strong-evidence dose-response curve from the literature; we deliberately **do not** ship speculative projections.

## Files

```
metrics/
├── README.md                                 ← this file
├── tier1_descriptive/
│   ├── body_composition.yml                    weight, body fat, visceral fat trends
│   ├── cpap_compliance.yml                     CPAP nightly + weekly + monthly
│   ├── lab_summary.yml                         flagged labs, latest values, freshness
│   ├── activity.yml                            steps, exercise sessions, stress
│   └── sleep_quality.yml                       Garmin sleep duration, deficit, score
├── tier2_composite/
│   ├── metabolic_syndrome.yml                  NCEP ATP III (5-criterion)
│   ├── sarcopenia_risk.yml                     EWGSOP2 (BIA-only)
│   ├── osa_severity_index.yml                  AHI + Epworth + ODI composite
│   ├── sleep_debt_score.yml                    Garmin deficit + CPAP residual AHI
│   └── cardiovascular_risk.yml                 PCE-adapted multi-marker
└── tier3_predictive/
    ├── weight_trajectory.yml                   Linear/exponential fit on body comp
    └── projected_ahi.yml                       AHI at target weight (PMID 38908268)
```

## Format

We use the [**dbt Semantic Layer / MetricFlow YAML spec**](https://docs.getdbt.com/docs/build/metrics-overview) — vendor-neutral, supported by dbt, Cube, and any MetricFlow-compatible tool.

### Tier 1 example — simple metric

```yaml
metrics:
  - name: avg_weight_7d
    label: "Average Weight (7-day)"
    description: "Mean body weight over the trailing 7 days"
    type: simple
    type_params:
      measure: body_composition_weight_kg_avg
    filter: |
      {{ Dimension('date') }} >= dateadd('day', -7, current_date)
    meta:
      tier: 1
      ontology_class: "crv-anth:Weight"
      catalog_table: "body_composition"
      unit: "kg"

semantic_models:
  - name: body_composition_sm
    model: ref('body_composition')
    measures:
      - name: body_composition_weight_kg_avg
        agg: average
        expr: weight_kg
    dimensions:
      - name: date
        type: time
        type_params:
          time_granularity: day
```

### Tier 2 example — derived metric (composite score)

```yaml
metrics:
  - name: metabolic_syndrome_score
    label: "Metabolic Syndrome Component Score"
    description: "Number of NCEP ATP III metabolic syndrome criteria met (0-5). ≥3 = MetSyn."
    type: derived
    type_params:
      expr: |
        (CASE WHEN avg_visceral_fat_30d >= 10 THEN 1 ELSE 0 END)
        + (CASE WHEN avg_triglycerides_latest >= 150 THEN 1 ELSE 0 END)
        + (CASE WHEN avg_hdl_latest < 40 THEN 1 ELSE 0 END)
        + (CASE WHEN avg_glucose_latest >= 100 THEN 1 ELSE 0 END)
      metrics:
        - avg_visceral_fat_30d
        - avg_triglycerides_latest
        - avg_hdl_latest
        - avg_glucose_latest
    meta:
      tier: 2
      formula_citation:
        pmid: "11368702"
        title: "NCEP ATP III"
        ontology_evidence_iri: "crv-met:Evidence_NCEP_ATPIII"
      missing_components: ["blood_pressure", "waist_circumference"]
      threshold_metsyn: 3
      threshold_severe: 4
```

### Tier 3 example — predictive metric

```yaml
metrics:
  - name: projected_ahi_at_target_weight
    label: "Projected AHI at Target Weight"
    description: "Estimated AHI given a target weight loss based on PMID 38908268 dose-response."
    type: derived
    type_params:
      expr: |
        ahi_baseline + ahi_baseline * (-0.03) *
        ((current_weight - target_weight) / current_weight * 100)
      metrics:
        - ahi_baseline
        - current_weight
    meta:
      tier: 3
      formula_citation:
        pmid: "38908268"
        title: "Weight reduction dose-response with AHI improvement (Sleep Med Rev 2024)"
        ontology_evidence_iri: "crv-slp:Evidence_WeightLoss_AHI_2024"
      formula_type: "dose-response"
      formula_summary: "Each 1% body weight change → ~3% AHI change"
      input_parameters: ["target_weight"]
      confidence: "moderate"
      caveats:
        - "Dose-response is population-average; individual response varies ±50%"
        - "Plateau effect not modeled — AHI floor likely 5-7 events/h regardless of weight"
        - "Most accurate for moderate-severe OSA at baseline"
```

## Required `meta:` annotations

Every metric must declare:

| Field | Tier | Purpose |
|-------|------|---------|
| `tier` | all | 1, 2, or 3 |
| `ontology_class` | tier 1 (when applicable) | IRI of the ontology Observable this measures |
| `catalog_table` | tier 1 | DB table from `catalog/tables/` that this aggregates |
| `unit` | tier 1+2 | UCUM unit string |
| `formula_citation` | tier 2+3 | Object with `pmid`, `title`, and `ontology_evidence_iri` |
| `missing_components` | tier 2 | Components of the published score we lack data for (transparency) |
| `confidence` | tier 3 | `high` / `moderate` / `low` — drives agent hedging language |
| `caveats` | tier 3 | List of model limitations the agent should communicate |

## Strong-evidence-only policy (Tier 3)

Tier 3 predictive metrics are deliberately conservative. We ship only projections backed by:

1. A **published systematic review or RCT in adults ≥50** (target population), AND
2. A **quantified dose-response** (not just "X is associated with Y"), AND
3. A **linked `crv:EvidenceItem` IRI** in the Layer 1 ontology with a PMID.

Things we deliberately **don't** ship: time-to-optimal-Lp(a) (Lp(a) is genetically fixed), projected testosterone at any specific weight (response is highly individualized), expected metabolic syndrome score in 6 months (too many interacting variables).

## Cross-references

- **`meta.ontology_class`** must resolve to a class in `ontology/`
- **`meta.catalog_table`** must exist as a model in `catalog/tables/`
- **`meta.formula_citation.ontology_evidence_iri`** must resolve to a `crv:EvidenceItem` instance
- **`type_params.metrics`** must reference other metrics defined in this folder
- **`semantic_models[].model`** uses dbt's `ref()` notation pointing at table names

The `scripts/validate_metrics.py` helper checks all of these.

## How this layer relates to the others

```
Layer 1 (ontology/)           ← classes referenced via meta.ontology_class
                                          ▲
Layer 2 (catalog/)            ← tables referenced via meta.catalog_table
                                          ▲
Layer 3 (metrics/)            ← THIS LAYER — computes values
                                          ▲
Layer 4 (osi_semantic_model.yaml)   ← orchestration consumed by agent + BI tools
```
