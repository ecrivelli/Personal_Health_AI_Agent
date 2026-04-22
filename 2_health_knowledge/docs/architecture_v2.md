# Module 2 — Knowledge Stack Architecture v2

This document captures the design thinking behind a major architectural refactor of the project's knowledge layer. If you are learning how to build data-intensive AI systems, this is a valuable case study in how a working system evolves once its limitations become clear. The original knowledge stack served its purpose well, but as the project grew, four distinct concerns ended up tangled together in ways that made the system brittle, hard to extend, and impossible for standard tooling to consume. What follows is the reasoning process that led to a clean four-layer separation, the trade-offs considered, and the migration plan that keeps the system running while the rebuild happens. Reading this document will give you a concrete feel for the kind of architectural decisions that arise when a personal analytics project matures beyond its initial prototype.

> **Design Decision:** Why four layers instead of a single monolithic file? Each layer serves a fundamentally different audience and changes at a different pace. The ontology (Layer 1) captures stable medical knowledge and rarely changes. The data catalog (Layer 2) changes when a new data source is added. The metrics layer (Layer 3) changes when new analytical questions arise. The semantic orchestration layer (Layer 4) ties them together for consumers like BI tools and AI agents. Separating them means a new data source does not require touching the ontology, a new metric does not require editing the catalog, and each layer can be validated independently with its own tooling. This principle -- separation of concerns aligned to rate of change -- is one of the most broadly applicable lessons in data architecture.

**Status:** Phase 0 design — for review before full rebuild
**Date:** 2026-04-15
**Author:** Eduardo Crivelli + agent

## 1. Why a v2

The current `2_health_knowledge/` module conflates four distinct concerns into two artifacts:

| Concern | Currently lives in | Problem |
|---------|-------------------|---------|
| Ontology (what concepts exist, how they relate mechanistically) | `knowledge_graph/graph.json` | JSON ad-hoc schema, no W3C/OWL compliance, no LOINC/SNOMED codes, no Protégé compatibility |
| Empirical observations (Pearson r values from data) | `knowledge_graph/correlations.json` | Mixed with mechanistic edges in the graph (TBox/ABox conflation) |
| Reference data (units, ranges, optimal targets) | `reference_ranges.json` | Disconnected from the ontology; no evidence linkage for "optimal" targets |
| Semantic spec for consumers (BI tools, agent) | `osi_semantic_model.yaml` | Embeds a textual rendering of the graph; duplicate source of truth |

The v2 architecture cleanly separates these into four layers, with **OSI v1.0 YAML** acting as the orchestration spec on top — referencing the underlying layers rather than duplicating them.

## 2. Target stack

```
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 4: Semantic Layer  (osi_semantic_model.yaml v2)              │
│  Orchestration spec for BI tools and the LLM agent.                 │
│  References ontology IRIs, catalog entries, MetricFlow metrics.     │
│  Auto-generated ai_context block for natural-language reasoning.    │
└─────────────────────────────────────────────────────────────────────┘
           │ references           │ references           │ references
           ▼                      ▼                      ▼
┌───────────────────┐  ┌───────────────────┐  ┌───────────────────┐
│ LAYER 1: Ontology │  │ LAYER 2: Catalog  │  │ LAYER 3: Metrics  │
│ OWL 2 / Turtle    │  │ dbt-style YAML +  │  │ MetricFlow YAML   │
│ + LOINC, SNOMED,  │  │ OpenLineage tags  │  │ (dbt Semantic     │
│ FHIR references   │  │                   │  │  Layer / Cube)    │
│                   │  │ Documents every   │  │                   │
│ Concepts,         │  │ raw → cleaned →   │  │ Tier 1 descriptive│
│ relationships,    │  │ DB table with     │  │ Tier 2 composite  │
│ mechanisms        │  │ schema, lineage,  │  │ Tier 3 predictive │
│                   │  │ freshness, owner  │  │                   │
└───────────────────┘  └───────────────────┘  └───────────────────┘
           │
           └─────► EVIDENCE LAYER (cross-cutting)
                   PubMed citations linked to ontology axioms,
                   metric formulas, and reference-range "optimal" targets
```

### Why each choice

| Layer | Format | Why this format |
|-------|--------|----------------|
| Ontology | OWL 2 / Turtle (`.ttl`) | W3C standard. Editable in **Protégé**. Reasoners (HermiT, Pellet) verify consistency. Compatible with biomedical ontologies (LOINC, SNOMED CT, FHIR). |
| Catalog | dbt `models.yml` style YAML | De-facto industry standard. Consumed by dbt, Cube, Atlan, DataHub, Lightdash. Tags allow ontology cross-referencing. |
| Metrics | MetricFlow YAML (dbt Semantic Layer spec) | Vendor-neutral metrics spec. Same YAML works in dbt, Cube, MetricFlow CLI. Maps cleanly to SQL. |
| Semantic | OSI v1.0 YAML | Already in use. Vendor-neutral. Will be refactored to reference layers 1-3 instead of duplicating. |

## 3. New directory layout

```
2_health_knowledge/
├── ontology/                          ← Layer 1 (OWL Turtle)
│   ├── README.md                      Explains structure + Protégé workflow
│   ├── core.ttl                       Upper ontology: shared classes, properties, prefixes
│   ├── domains/
│   │   ├── anthropometric.ttl         Body composition, weight, BMI, BIA
│   │   ├── metabolic.ttl              Glucose, insulin, lipids, HOMA-IR
│   │   ├── cardiovascular.ttl         Blood pressure, cardiac imaging, lipids vascular impact
│   │   ├── endocrine.ttl              Thyroid, sex hormones, cortisol, IGF-1
│   │   ├── musculoskeletal.ttl        Muscle mass, sarcopenia, joints, surgery
│   │   ├── renal_hepatic.ttl          Kidney function, liver enzymes, NAFLD
│   │   ├── hematologic.ttl            CBC, coagulation, iron metabolism
│   │   └── sleep.ttl                  OSA, polysomnography, sleep architecture, CPAP
│   ├── bridges.ttl                    Cross-domain axioms (e.g., OSA → insulin resistance)
│   └── migration_map.csv              Maps graph.json node IDs → new ontology IRIs
│
├── catalog/                           ← Layer 2 (dbt-style YAML)
│   ├── README.md
│   ├── sources/
│   │   ├── fitdays.yml                raw/scale/ FitDays exports
│   │   ├── garmin.yml                 raw/garmin/ Garmin exports
│   │   ├── resmed_myair.yml           raw/cpap/ ResMed exports
│   │   ├── fleury_labs.yml            medical_tests/ PDFs
│   │   └── manual.yml                 raw/supplementation/, raw/surgeries/
│   └── tables/
│       ├── lab_results.yml            Each DB table gets one YAML
│       ├── body_composition.yml
│       ├── cpap_sessions.yml
│       └── ... (one per table)
│
├── metrics/                           ← Layer 3 (MetricFlow YAML)
│   ├── README.md
│   ├── tier1_descriptive/
│   │   ├── body_composition.yml       avg_weight_7d, weight_trend_30d, etc.
│   │   ├── cpap_compliance.yml        cpap_compliance_pct, residual_ahi_avg
│   │   ├── lab_flags.yml              flagged_lab_count_by_category
│   │   └── ... (one per data domain)
│   ├── tier2_composite/
│   │   ├── metabolic_syndrome.yml     NCEP ATP III (5-criterion)
│   │   ├── sarcopenia_risk.yml        EWGSOP2-based using BIA SMI
│   │   ├── cardiovascular_risk.yml    Adapted FRS or QRISK
│   │   ├── osa_severity_index.yml     AHI + Epworth + ODI
│   │   └── sleep_debt_score.yml       Garmin deficit + CPAP residual AHI
│   └── tier3_predictive/
│       ├── weight_trajectory.yml      Linear/sigmoid fit on body_composition
│       ├── projected_ahi.yml          Using PMID 38908268 dose-response
│       └── ... (only those with strong PubMed evidence)
│
├── evidence/                          ← Cross-cutting (existing)
│   ├── citations.json                 PubMed cache (existing)
│   └── evidence_log.md                Clinical reasoning log (existing)
│
├── osi_semantic_model.yaml            ← Layer 4 (refactored to reference layers 1-3)
├── reference_ranges.json              ← Will be migrated INTO ontology as data properties
│
├── scripts/
│   ├── sync_layers.py                 Replaces sync_osi_graph.py — multi-layer sync
│   ├── validate_ontology.py           Runs reasoner, checks consistency
│   ├── health_check_knowledge.py      Analogous to data health check
│   └── generate_ai_context.py         Builds OSI ai_context from layers 1-3
│
└── docs/
    ├── architecture_v2.md             ← THIS DOCUMENT
    ├── ontology_authoring_guide.md    How to add new concepts in Protégé
    ├── metrics_authoring_guide.md     How to add new metrics with evidence
    └── migration_log.md               Tracks v1 → v2 migration progress
```

## 4. IRI scheme for the ontology

All ontology entities use stable IRIs under a namespace we control:

| Prefix | Expansion | Purpose |
|--------|-----------|---------|
| `crv:` | `https://crivelli.health/ontology/core#` | Core upper ontology |
| `crv-met:` | `https://crivelli.health/ontology/metabolic#` | Metabolic domain |
| `crv-cv:` | `https://crivelli.health/ontology/cardiovascular#` | Cardiovascular domain |
| `crv-slp:` | `https://crivelli.health/ontology/sleep#` | Sleep domain |
| `crv-end:` | `https://crivelli.health/ontology/endocrine#` | Endocrine domain |
| `crv-msk:` | `https://crivelli.health/ontology/musculoskeletal#` | Musculoskeletal domain |
| `crv-rh:` | `https://crivelli.health/ontology/renal_hepatic#` | Renal & hepatic domain |
| `crv-hem:` | `https://crivelli.health/ontology/hematologic#` | Hematologic domain |
| `crv-anth:` | `https://crivelli.health/ontology/anthropometric#` | Anthropometric domain |
| `loinc:` | `https://loinc.org/` | LOINC codes for lab observations |
| `sct:` | `http://snomed.info/id/` | SNOMED CT clinical concepts |
| `fhir:` | `http://hl7.org/fhir/` | FHIR resources for clinical data structures |
| `owl:`, `rdf:`, `rdfs:`, `xsd:` | W3C standards | Standard Semantic Web vocabularies |

The base namespaces are *fictional but stable* — they don't need to resolve to real URLs. They function as unique identifiers, which is what RDF requires.

## 5. Core upper ontology — concepts

The `core.ttl` file defines the shared vocabulary every domain uses:

### Top-level classes

```
crv:ClinicalConcept                  ← root
├── crv:Observable                   ← something we measure
│   ├── crv:Biomarker                ← lab biomarker (linked to LOINC)
│   ├── crv:AnthropometricMeasure    ← weight, BMI, etc.
│   ├── crv:PhysiologicalSignal      ← HR, SpO2, AHI
│   └── crv:CompositeScore           ← derived clinical score
├── crv:Condition                    ← diagnosis/state (linked to SNOMED CT)
│   ├── crv:Disease                  ← OSA, T2DM, sarcopenia
│   ├── crv:RiskState                ← prediabetes, metabolic syndrome
│   └── crv:LifeStage                ← adult male 50+, postmenopausal
├── crv:Intervention                 ← something done to change physiology
│   ├── crv:Pharmacological          ← medications
│   ├── crv:Supplement               ← whey, creatine, vitamins
│   ├── crv:Surgical                 ← arthroscopic toilette
│   ├── crv:DeviceTherapy            ← CPAP, mandibular device
│   ├── crv:Behavioral               ← exercise type, dietary pattern
│   └── crv:NutritionalProtocol      ← Mediterranean, IF, ketogenic
├── crv:Mechanism                    ← physiological process
│   ├── crv:RegulatoryMechanism      ← e.g., insulin signaling
│   ├── crv:DamageMechanism          ← e.g., glycation, lipotoxicity
│   └── crv:RecoveryMechanism        ← e.g., autophagy, muscle protein synthesis
└── crv:EvidenceItem                 ← citation linking facts to PubMed
```

### Top-level object properties

```
crv:regulates              ← X regulates Y (sign agnostic)
crv:upregulates            ← X increases Y (subPropertyOf regulates)
crv:downregulates          ← X decreases Y (subPropertyOf regulates)
crv:correlatesWith         ← X correlates with Y empirically (symmetric)
crv:isPartOf               ← X is_part_of Y (transitive)
crv:hasEvidence            ← X is supported by EvidenceItem
crv:contributesToRisk      ← Observable contributes to RiskState/Disease
crv:treatsCondition        ← Intervention treats Condition
crv:hasMechanism           ← Intervention/Observable has Mechanism
crv:measuredBy             ← Observable is measured by which dataset/column
```

### Top-level data properties

```
crv:hasReferenceRangeLow      xsd:decimal
crv:hasReferenceRangeHigh     xsd:decimal
crv:hasOptimalRangeLow        xsd:decimal
crv:hasOptimalRangeHigh       xsd:decimal
crv:hasUnit                   xsd:string
crv:hasLOINC                  xsd:string         ← LOINC code annotation
crv:hasSNOMED                 xsd:string         ← SNOMED CT code
crv:hasPMID                   xsd:string         ← Linked PubMed citation
crv:hasEvidenceLevel          {STRONG, MODERATE, WEAK}
crv:hasPriorStrength          xsd:decimal (0-1)
crv:hasComputedCorrelation    xsd:decimal (Pearson r from data)
```

## 6. How OSI v2 will reference the layers

Today's OSI YAML inlines a copy of the graph as text. The v2 OSI YAML will look like this (sketch):

```yaml
# osi_semantic_model.yaml v2
osi_version: 1.0
name: eduardo_crivelli_health
ontology_imports:
  - ontology/core.ttl
  - ontology/domains/metabolic.ttl
  - ontology/domains/sleep.ttl
  # ...
catalog_imports:
  - catalog/tables/lab_results.yml
  - catalog/tables/body_composition.yml
  # ...
metric_imports:
  - metrics/tier1_descriptive/body_composition.yml
  - metrics/tier2_composite/metabolic_syndrome.yml
  # ...

datasets:
  lab_results:
    catalog_ref: catalog/tables/lab_results.yml      # ← references, not duplicates
    ontology_class: crv:Biomarker                    # ← references ontology IRI

measures:
  metabolic_syndrome_score:
    metric_ref: metrics/tier2_composite/metabolic_syndrome.yml
    ontology_class: crv:CompositeScore

ai_context:
  generated_at: <timestamp>
  generator: scripts/generate_ai_context.py
  # the body of ai_context is now FULLY auto-generated from the layers above,
  # not curated by hand
```

The `scripts/generate_ai_context.py` walks all imported layers, queries the OWL ontology for relevant axioms via SPARQL, and assembles a coherent natural-language briefing. The OSI YAML stays small and authoritative.

## 7. Migration plan

Migration is **non-destructive**: the v1 files (`graph.json`, `correlations.json`, current `osi_semantic_model.yaml`) stay in place during the build. Once v2 is validated, v1 files become read-only references, then are archived under `archive/v1/`.

Per-domain migration order (incremental, not a big bang):

1. **Metabolic** (Phase 1, included in this delivery — most relevant to weight loss)
2. **Sleep** (Phase 1, included in this delivery — most relevant to OSA diagnosis)
3. Anthropometric (Phase 1.5)
4. Endocrine (Phase 1.5)
5. Cardiovascular (Phase 1.6)
6. Renal/Hepatic (Phase 1.6)
7. Hematologic (Phase 1.7)
8. Musculoskeletal (Phase 1.7)
9. Bridges across domains (Phase 1.8 — final integration)

Each domain delivery includes:
- A `.ttl` file ready to open in Protégé
- LOINC codes for all biomarkers in that domain
- SNOMED CT codes for conditions in that domain
- Mechanistic relationships ported from `graph.json`
- A migration audit row added to `migration_map.csv`

## 8. Open questions deferred to later phases

- **Phase 2 (Catalog):** Whether to use OpenLineage's full event-based spec or just dbt YAML tags
- **Phase 3 (Metrics):** Specific composite scores to validate per domain (will research Brazil-validated scores first)
- **Phase 4 (OSI v2):** Whether OSI v1.0 spec supports the level of layer-referencing we want, or whether we need to extend it with our own properties
- **Phase 5:** Reasoner choice (HermiT vs Pellet vs ELK) — depends on which OWL profile our axioms fall into
- **Phase 6:** Whether to integrate with a triple store (GraphDB, Stardog) for SPARQL queries from the agent

## 9. Acceptance criteria for Phase 0 + 1

**Phase 0 (this document) is complete when:**
- [x] Architecture is documented end-to-end
- [x] Directory layout is specified
- [x] IRI scheme is locked in
- [x] Core ontology vocabulary is enumerated
- [x] Migration plan is non-destructive and incremental

**Phase 1 (delivered alongside Phase 0) is complete when:**
- [ ] `ontology/core.ttl` exists and parses without error
- [ ] `ontology/domains/metabolic.ttl` exists and imports core
- [ ] `ontology/domains/sleep.ttl` exists and imports core
- [ ] `ontology/migration_map.csv` documents which graph.json nodes are now in the new ontology
- [ ] `ontology/README.md` explains how to open the ontology in Protégé and run a reasoner
- [ ] LOINC and SNOMED codes are present where applicable
- [ ] Existing graph.json and correlations.json are NOT modified or deleted
