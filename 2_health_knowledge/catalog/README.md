# Data Catalog (Layer 2)

A data catalog is a metadata registry that answers the question every analyst dreads: "Where does this number actually come from?" In a traditional setup, tribal knowledge fills that gap -- someone remembers that the `weight_kg` column in the body-composition table originates from a FitDays smart-scale export, gets cleaned by a Python loader, and should be refreshed at least every two weeks. A catalog makes all of that explicit in structured, machine-readable files so that both humans and automated tools (BI platforms, data-quality monitors, AI agents) can discover assets, trace lineage, and verify freshness without asking anyone.

This project writes its catalog in **dbt's `schema.yml` v2 format** -- the same YAML shape that dbt, Cube, MetricFlow, and major open-source catalog tools (DataHub, OpenMetadata, Atlan) already understand. Choosing dbt-style YAML means zero custom parsing: any tool in the modern data stack can ingest these files natively. It also means that if the project ever migrates from SQLite to a warehouse, the catalog travels with it unchanged. Each column carries a `meta.ontology_class` annotation that links it back to Layer 1, creating an unbroken chain from raw measurement to formal concept definition.

> **Design Decision:** dbt-style YAML was chosen over a dedicated catalog tool (e.g., DataHub, Amundsen) or a custom JSON schema because the project is a single-person, single-database setup where running a catalog server would be pure overhead. The YAML files are human-readable, diffable in version control, and already compatible with the broader dbt ecosystem. If the project scales to multiple data sources or collaborators, these same files can be ingested into a hosted catalog tool with no rewrite.

dbt-style YAML catalog documenting every data asset in the project — what data exists, where it comes from, how fresh it is, what quality rules it must meet, and which ontology concepts it represents.

> See `docs/architecture_v2.md` for the full four-layer stack.

## Why this layer

The catalog answers four questions that are essential to both BI tools and the AI agent:

1. **What data do we have?** — every raw file, every cleaned CSV, every database table.
2. **Where did it come from?** — lineage from source to final consumption.
3. **Is it trustworthy?** — freshness windows, quality tests, ownership.
4. **What does it mean?** — ontology IRIs link each column back to Layer 1 concepts.

The catalog is consumable by:
- **dbt** (the YAML format is the standard `schema.yml` / `sources.yml` shape)
- **Cube** and **MetricFlow** (consume dbt YAML for semantic layer construction)
- **Atlan, DataHub, OpenMetadata, OpenLineage** (data catalog tools that ingest dbt)
- **The LLM agent** — reads the YAML directly to discover what tables/columns are available and which ontology concepts they correspond to

## Files

```
catalog/
├── README.md                       ← this file
├── sources/                        Raw data origins (one file per source)
│   ├── fitdays.yml                   raw/scale/ FitDays scale exports
│   ├── garmin.yml                    raw/garmin/ Garmin Connect exports
│   ├── resmed_myair.yml              raw/cpap/ ResMed myAir DynamoDB stream
│   ├── fleury_labs.yml               medical_tests/ PDF reports from Fleury
│   └── manual.yml                    raw/supplementation/, raw/surgeries/
└── tables/                         SQLite tables (grouped by domain)
    ├── body_composition.yml          1 table
    ├── garmin.yml                    7 tables (steps, stress, floors, sleep, etc.)
    ├── cpap.yml                      2 tables (cpap_sessions, cpap_devices)
    ├── lab_results.yml               1 table (central lab biomarker store)
    ├── imaging_studies.yml           1 table
    ├── sleep_studies.yml             1 table
    ├── clinical_observations.yml     1 table
    └── infrastructure.yml            3 tables (patient_profile, reference_ranges, data_sources)
```

## YAML schema

All files use **dbt's `schema.yml` v2 format** with `meta:` blocks for our custom annotations.

### Sources (`sources/*.yml`)

```yaml
version: 2

sources:
  - name: fitdays
    description: "FitDays smart scale BIA exports (XLS → CSV)"
    loader: "Manual export from FitDays mobile app"
    meta:
      origin: "raw/scale/fitdays_eddie.csv"
      ontology_domain: "anthropometric"
      owner: "Eduardo Crivelli"
    freshness:
      warn_after: { count: 14, period: day }
      error_after: { count: 30, period: day }
    loaded_at_field: "date"
    tables:
      - name: fitdays_eddie
        description: "Raw FitDays export — 1 row per weigh-in, ~45 columns"
        columns:
          - name: date
            description: "Measurement date (ISO 8601)"
            tests:
              - not_null
```

### Tables (`tables/*.yml`)

```yaml
version: 2

models:
  - name: body_composition
    description: "Cleaned body composition measurements from FitDays smart scale"
    meta:
      ontology_domain: "anthropometric"
      lineage:
        upstream: ["sources.fitdays.fitdays_eddie"]
        cleaning_step: "scripts/load_csv.py → load_generic_csv()"
      freshness:
        warn_after_days: 14
        error_after_days: 30
        date_column: "date"
      grain: "one row per (date, time) measurement"
    columns:
      - name: weight_kg
        description: "Total body weight in kilograms"
        data_type: REAL
        meta:
          ontology_class: "crv-anth:Weight"
          unit: "kg"
          loinc: "29463-7"
        tests:
          - not_null
```

## Conventions

- **`meta.ontology_class`** — the IRI of the Layer 1 ontology class this column represents. Use full prefixed form (e.g., `crv-met:Glucose`, not just `Glucose`).
- **`meta.ontology_domain`** — the domain ontology (`anthropometric`, `metabolic`, `sleep`, etc.) for the table as a whole.
- **`meta.lineage`** — explicit upstream sources and the cleaning step that produced the model.
- **`meta.freshness`** — same threshold philosophy as `1_health_data/scripts/health_check.py`. The catalog version is the canonical declaration; the health check should read these values rather than hardcode them (Phase 6 task).
- **`tests`** — dbt test macros. `not_null`, `unique`, `accepted_values`, and `relationships` cover most cases.
- **`grain`** — the natural primary key / unique combination for the table. Crucial for metric definitions in Layer 3.

## How this layer relates to the others

```
Layer 1 (ontology/)        ← classes referenced via meta.ontology_class
                                          ▲
Layer 2 (catalog/)         ← THIS LAYER — links data to concepts
                                          ▲
Layer 3 (metrics/)         ← MetricFlow models that aggregate cataloged columns
                                          ▲
Layer 4 (osi_semantic_model.yaml)   ← orchestration consumed by agent + BI tools
```

A typical end-to-end flow:
1. The agent receives a question like *"How is my insulin sensitivity trending?"*
2. It consults Layer 4 (OSI YAML) to find the relevant metric.
3. The metric (Layer 3) references one or more catalog tables (Layer 2).
4. The catalog tells it: "the data is in `lab_results` where `biomarker = 'HOMA-IR'`, the ontology class is `crv-met:HOMA_IR`, freshness is good if measured within 365 days."
5. Optionally, the agent traverses Layer 1 to find related concepts (e.g., "what affects HOMA-IR?") via SPARQL.

## What's NOT in this layer

- **Concept definitions** — those live in `ontology/`
- **Computed/aggregated values** — those live in `metrics/` (Phase 3)
- **Data values themselves** — those live in `1_health_data/database/health.db`
- **Historical change tracking** (Type 2 SCD) — out of scope; the loader uses `INSERT OR REPLACE`

## Validation

A `scripts/validate_catalog.py` helper (Phase 6) will:
- Parse every YAML file
- Cross-check that every `meta.ontology_class` IRI actually exists in `ontology/`
- Cross-check that every `lineage.upstream` source exists in `sources/`
- Verify all referenced columns exist in the SQLite database
- Report any drift between catalog declarations and actual schema
