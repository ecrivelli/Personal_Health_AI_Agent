# Ontology Layer (Layer 1)

An ontology, in the data-engineering sense, is a formal vocabulary that defines the concepts in a domain and the relationships between them. Think of it as a contract: if two systems both import the same ontology, they agree on what "fasting glucose" means, what units it uses, and how it relates to "insulin resistance." Without that contract, every consumer of the data -- a dashboard, an AI agent, a reporting script -- invents its own ad-hoc definitions, and inconsistencies creep in silently. An ontology eliminates that drift by making definitions explicit, machine-readable, and versionable.

This project uses **OWL 2** (the W3C Web Ontology Language, version 2) serialized as **Turtle** (`.ttl`), a concise RDF syntax that reads almost like structured English. OWL was chosen over lighter alternatives (plain JSON, SKOS thesauri, or ad-hoc YAML vocabularies) because it supports formal axioms -- statements like "every instance of OSA_Moderate has an AHI between 15 and 30" -- that an automated reasoner (HermiT, Pellet) can check for logical consistency. The standard toolchain is mature: Protege Desktop provides a visual class-hierarchy editor, and SPARQL gives you a query language that works across any RDF store. For a personal project the reasoning power may seem like overkill, but it pays off the moment you want to ask the knowledge graph a question it was not explicitly programmed to answer, because the reasoner can infer the answer from the axioms you already wrote.

Two external coding systems appear throughout the ontology. **LOINC** (Logical Observation Identifiers Names and Codes) is a universal catalog of laboratory and clinical observations -- every biomarker in this project carries a LOINC code so that its identity is unambiguous regardless of which lab performed the test. **SNOMED CT** (Systematized Nomenclature of Medicine -- Clinical Terms) is the complementary system for clinical conditions, procedures, and findings. Together, LOINC and SNOMED CT are the lingua franca of electronic health records worldwide, and annotating ontology classes with their codes means this project's knowledge layer can interoperate with any FHIR-compliant health system if that ever becomes useful.

> **Design Decision:** OWL 2 DL was chosen over simpler formats (such as a flat JSON taxonomy or a SKOS concept scheme) because the project requires mechanistic axioms with evidence annotations -- for example, "visceral fat upregulates hepatic triglyceride synthesis (PMID 11368702)." A SKOS scheme can label and relate concepts but cannot express cardinality restrictions, property chains, or class-level axioms that a reasoner can validate. The additional complexity of OWL is confined to this layer; downstream consumers (the catalog, the metrics layer, the agent) never parse Turtle directly -- they consume the OSI semantic model, which references ontology IRIs as opaque identifiers.

OWL 2 / Turtle ontologies for personal health knowledge management. This is the **truth source for concepts and their mechanistic relationships** — what things exist, how they relate biologically, and how those relationships are evidenced.

> See `docs/architecture_v2.md` for the full four-layer stack design.

## Files

```
ontology/
├── README.md                          ← this file
├── core.ttl                           upper ontology (always import first)
├── domains/
│   ├── metabolic.ttl                  glucose, insulin, lipids, NAFLD       (Phase 1 ✓)
│   ├── sleep.ttl                      OSA, polysomnography, CPAP            (Phase 1 ✓)
│   ├── anthropometric.ttl             body composition, BMI, BIA            (Phase 1.5)
│   ├── endocrine.ttl                  thyroid, sex hormones, cortisol       (Phase 1.5)
│   ├── cardiovascular.ttl             BP, cardiac imaging, vascular         (Phase 1.6)
│   ├── renal_hepatic.ttl              kidney, liver, NAFLD                  (Phase 1.6)
│   ├── hematologic.ttl                CBC, coagulation, iron                (Phase 1.7)
│   └── musculoskeletal.ttl            muscle, sarcopenia, joints, surgery   (Phase 1.7)
├── bridges.ttl                        cross-domain axioms                   (Phase 1.8)
└── migration_map.csv                  legacy graph.json node → new IRI map  (Phase 1 ✓)
```

## Phase 1 status

The **core ontology + two domain examples (metabolic, sleep)** are complete. They demonstrate every pattern needed to build the remaining 6 domains:
- LOINC code annotation on every biomarker
- SNOMED CT code annotation on every condition
- Reference and optimal ranges as data properties
- Mechanistic axioms with linked PubMed evidence
- Data linkage via `crv:measuredBy` to point at SQLite columns
- Cross-domain bridges (e.g., visceral fat → AHI in `sleep.ttl`)

The migration map (`migration_map.csv`) catalogs all 127 nodes from the legacy `knowledge_graph/graph.json` and indicates whether each:
- ✓ has been migrated (in `metabolic.ttl` or `sleep.ttl`),
- is queued for a later phase (with target IRI),
- is reclassified as a *derived metric* (will live in Layer 3, not Layer 1),
- is *deprecated* as redundant or vague.

## Opening in Protégé

[Protégé Desktop 5.6+](https://protege.stanford.edu/) is the recommended editor.

1. **Install Protégé** from the official download.
2. **File → Open** and select `core.ttl`. Protégé will load the upper ontology.
3. **File → Open** again and select a domain file (e.g., `domains/metabolic.ttl`). Protégé will recognize the `owl:imports` declaration and load the core automatically.
4. **Class hierarchy view** (left panel) shows the inheritance tree.
5. **Object Property hierarchy view** shows the relationship vocabulary.
6. **Individuals view** shows named individuals (controlled vocab values, evidence items).

### Editing tips

- **Add a new biomarker**: right-click `crv:Biomarker` → "Add subclass". Then in the right panel add data property assertions for `crv:hasLOINC`, `crv:hasUnit`, `crv:hasReferenceRangeLow`, etc.
- **Add a new mechanistic relationship**: use the OWL Axioms view to add an axiom like `<source> crv:upregulates <target>` with annotations for `crv:hasMechanism`, `crv:hasEvidence`, `crv:hasEvidenceLevel`.
- **Save**: always save as Turtle (`.ttl`), not RDF/XML — Turtle diffs are human-readable.

### Running a reasoner (consistency check)

1. Load all the ontologies you want to reason over (`core.ttl` + all `domains/*.ttl` + `bridges.ttl`).
2. **Reasoner → HermiT** (or Pellet, or ELK if your axioms are in the EL profile).
3. **Reasoner → Start reasoner**.
4. Inferred class hierarchy will appear (golden background). Inconsistencies show as `owl:Nothing` subclasses.

For Phase 1 examples, all axioms are in **OWL 2 DL** profile, so HermiT and Pellet will work. ELK is faster but only handles the EL profile (no inverse properties, no nominals).

## IRI scheme reminder

Every entity has a stable namespace IRI. The IRIs are *fictional but deterministic* — they don't need to resolve to live URLs. They function as globally unique identifiers (RDF requirement).

| Prefix | Namespace |
|--------|-----------|
| `crv:` | `https://crivelli.health/ontology/core#` |
| `crv-met:` | `https://crivelli.health/ontology/metabolic#` |
| `crv-slp:` | `https://crivelli.health/ontology/sleep#` |
| `crv-anth:` | `https://crivelli.health/ontology/anthropometric#` |
| `crv-end:` | `https://crivelli.health/ontology/endocrine#` |
| `crv-cv:` | `https://crivelli.health/ontology/cardiovascular#` |
| `crv-rh:` | `https://crivelli.health/ontology/renal_hepatic#` |
| `crv-hem:` | `https://crivelli.health/ontology/hematologic#` |
| `crv-msk:` | `https://crivelli.health/ontology/musculoskeletal#` |
| `loinc:` | `https://loinc.org/` |
| `sct:` | `http://snomed.info/id/` |
| `fhir:` | `http://hl7.org/fhir/` |

## Conventions

- **Class names**: `PascalCase`, e.g. `crv-met:HOMA_IR`, `crv-slp:OSA_Moderate`
- **Property names**: `camelCase`, e.g. `crv:upregulates`, `crv:hasLOINC`
- **Individuals & evidence items**: `PascalCase` with descriptive prefix, e.g. `crv-met:Evidence_NCEP_ATPIII`
- **Axiom annotations**: prefixed with underscore, e.g. `crv-slp:_axiom_OSA_to_IR`
- **Portuguese aliases**: use `skos:altLabel` with `@pt` language tag, e.g. `skos:altLabel "Glicose"@pt`
- **Always cite evidence**: every mechanistic axiom should have `crv:hasEvidenceLevel` and (where possible) `crv:hasEvidence` pointing to a `crv:EvidenceItem` with a `crv:hasPMID`.
- **Data linkage**: every `crv:Observable` should declare `crv:measuredBy "<table>.<column> [WHERE …]"` so the catalog/metrics layers can resolve where to query.

## How this layer relates to the others

```
ontology/        ← Layer 1: TRUTH about concepts and relationships (this folder)
catalog/         ← Layer 2: TRUTH about data we have (referenced by ontology via measuredBy)
metrics/         ← Layer 3: TRUTH about computed measurements (Tier 1/2/3)
osi_semantic_model.yaml  ← Layer 4: ORCHESTRATION for BI tools and the LLM agent
                            (references all three layers above)
```

The agent never reads this Turtle directly to answer questions — it consults the **OSI semantic model**, which references ontology IRIs. SPARQL queries against the ontology are issued by the agent's MCP server (Phase 6) when deeper traversal is needed (e.g., "find all biomarkers that contribute to cardiovascular risk").

## What's NOT in this layer

These belong elsewhere (deliberately separated to avoid TBox/ABox conflation):

- **Empirical correlations** (Pearson r values from your data) → Layer 3 metrics or annotations on `crv:correlatesWith` instances at query time
- **Patient-specific values** (your last HbA1c was 5.6%) → Layer 2 catalog + Layer 3 metrics
- **Clinical reasoning narratives** ("you should consider X because Y") → `evidence/evidence_log.md` and Module 3 (agent prompt)
- **PDF transcriptions** (raw lab values, study findings) → Module 1 (`1_health_data/`)

## Roadmap (remaining domains)

Each domain delivery follows the same template:
1. Create `domains/<domain>.ttl` importing `core.ttl`
2. Define biomarker classes with LOINC codes
3. Define condition classes with SNOMED CT codes
4. Add mechanistic axioms with PubMed evidence
5. Add `crv:measuredBy` data linkage
6. Update `migration_map.csv` rows with status `Phase X — DONE`

Cross-domain axioms accumulate in `bridges.ttl` (final integration step in Phase 1.8).
