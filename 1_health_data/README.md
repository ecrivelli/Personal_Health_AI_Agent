# Module 1: health_data — "What happened"

If you are building a health AI agent (or any analytical system that sits on top of messy real-world data), you need a solid data foundation before you can reason about anything. This module is that foundation. It collects health data from five different sources — a smart scale, a fitness tracker, a CPAP machine, laboratory tests, and manual records — and funnels everything through a disciplined three-stage pipeline into a single SQLite database. Nothing in this module interprets the data or draws conclusions; it only answers the question "what happened?" The interpretation layer (Module 2) and the agent layer (Module 3) build on top of it.

### What You'll Learn

By studying this module you will see how to design a **raw-to-database data pipeline** that keeps source files untouched, separates cleaning logic from loading logic, and uses idempotent upserts so the loader can be re-run safely at any time. You will also see **schema-first development** (the database structure is defined in a SQL file before any data is loaded) and **read-only access patterns** that let downstream consumers query freely without risk of corrupting the source of truth.

The data warehouse module. First in the logical sequence: gather the facts. Stores raw and cleaned health data, medical test PDFs, the SQLite database, and query helpers. This module contains only facts — no interpretation, no opinions about what the data means.

## Contents

- `raw/` — All original source data, organized by device/source
  - `raw/cpap/` — ResMed myAir export (19 CSV files from DynamoDB stream)
  - `raw/garmin/` — Garmin Connect exports (steps, sleep, stress, floors, activities, pilates)
  - `raw/scale/` — FitDays smart scale export (body composition)
  - `raw/supplementation/` — Current supplement regimen and history
  - `raw/surgeries/` — Surgical history and documentation
- `cleaned/` — 14 normalized CSV files ready for database import
- `medical_tests/` — Source medical documents (lab PDFs, imaging, polysomnography)
- `database/health.db` — SQLite database with 17 tables and 6 analytical views
- `config/schema.sql` — Full database schema definition
- `scripts/load_csv.py` — Data loader: reads all cleaned CSVs and upserts into the database
- `scripts/query_helpers.py` — Python functions for common analytical queries
- `docs/data_dictionary.md` — Describes every table, column, and unit
- `docs/how_to_access.md` — Guide: querying the DB with SQL, Python, or CLI
- `ingestion_manifest.csv` — Tracks processing status of all medical test PDFs

## Data Flow: Raw → Cleaned → Database

```
raw/{source}/  →  cleaned/*.csv  →  database/health.db
                  (load_csv.py)
```

Each data source follows the same three-stage pipeline: raw files are preserved exactly as exported, a cleaning step produces normalized CSVs, and the loader upserts them into SQLite. Raw data is never modified.

> **Design Decision:** Why three stages instead of loading raw files directly into the database? Separating raw preservation, cleaning, and loading gives you three independent failure points you can debug in isolation. If a Garmin export changes its column names, only the cleaning step breaks — the raw archive and the loader logic stay untouched. This also means you can re-derive the cleaned CSVs at any time from the original exports, which is essential when you discover a cleaning bug months later.

> **Design Decision:** Why CSV as the intermediate format between cleaning and loading? CSVs are human-readable, diffable in version control, and trivially inspectable with any spreadsheet tool. When something looks wrong in the database, you can open the cleaned CSV and see exactly what the loader received. Parquet or Arrow would be more efficient for large datasets, but at this scale (hundreds of rows, not millions) debuggability wins over performance.

### Stage 1: Raw data collection

Raw exports are dropped into `raw/{source}/` as-is from their origin. Nothing is renamed, reformatted, or filtered at this stage — the goal is a faithful archive of what each device or lab produced.

| Source directory | How data arrives | What to expect |
|-----------------|-----------------|----------------|
| `raw/cpap/` | Download "My Data" from ResMed myAir app (sends a ZIP to your email). Unzip and place all 19 CSVs here. | DynamoDB stream exports with heavy AWS metadata. Only `SLEEP_RECORD.csv` and `FLOWGEN.csv` carry clinical data; the rest is app telemetry. |
| `raw/garmin/` | Export from Garmin Connect web → Reports → download CSVs for steps, stress, sleep, floors, activities, activity time, and pilates. | Weekly or monthly aggregates. Column names vary by report type. |
| `raw/scale/` | Export from FitDays mobile app → "Export XLS". Save as `fitdays_eddie.csv`. | Single file with one row per weigh-in. Contains ~45 body composition metrics per row including segmental analysis and bioelectrical impedance. |
| `raw/supplementation/` | Maintained manually. Edit `current_supplements.csv` when the regimen changes. | Tracks brand, product, daily dose, and active status. |
| `raw/surgeries/` | Maintained manually. Add rows to `surgical_history.csv` after a procedure. | Links each surgery to its pre-operative evaluation ficha and imaging studies. |
| `medical_tests/` | Download PDF from Fleury portal. Rename to `YYYY_MM_DD_{study_type}.pdf` and place here. | Lab results, imaging studies, ECGs, polysomnography. Processing status is tracked in `ingestion_manifest.csv`. |

### Stage 2: Cleaning (raw → cleaned/)

Each raw source has a specific cleaning path that produces one or more normalized CSVs in `cleaned/`. The cleaning step handles column renaming, type coercion, deduplication, and stripping of metadata columns that don't belong in the analytical layer.

| Raw source | Cleaning method | Output file(s) | What the cleaning does |
|-----------|----------------|-----------------|----------------------|
| `raw/cpap/SLEEP_RECORD.csv` | `load_csv.py` extracts 14 clinical columns | `cpap_sessions.csv` | Strips 24 DynamoDB/AWS metadata columns, keeps date, usage_hours, AHI, scores, leak percentiles, device serial. Sorts chronologically. |
| `raw/cpap/FLOWGEN.csv` + `MASK.csv` | `load_csv.py` merges device + mask info | `cpap_devices.csv` | Extracts serial number, device type, mask name/code, assignment date from two separate files into one row. |
| `raw/garmin/*.csv` | Manual or scripted column rename | `garmin_steps.csv`, `garmin_stress.csv`, `garmin_floors.csv`, `garmin_sleep.csv`, `garmin_activities.csv`, `garmin_activity_time.csv`, `garmin_pilates.csv` | Standardizes column names to snake_case, converts week ranges to ISO dates, computes `sleep_deficit_minutes`. |
| `raw/scale/fitdays_eddie.csv` | Manual or scripted column rename | `body_composition.csv` | Maps FitDays column names to schema-aligned snake_case. Preserves all ~45 metrics. |
| `medical_tests/*.pdf` | Manual extraction (read PDF, transcribe values) | `lab_results.csv`, `imaging_studies.csv`, `sleep_studies.csv` | Values are read from Fleury PDF reports and entered as CSV rows. Each biomarker gets a date, value, unit, reference range, and flag. Non-lab studies (imaging, ECG, spirometry) go to `imaging_studies.csv`. |
| `raw/supplementation/` + `raw/surgeries/` | Manual curation | `clinical_observations.csv` | Combines supplement entries and surgical events into a unified timeline with type tags (supplement, event). |

### Stage 3: Loading (cleaned/ → database)

> **Design Decision:** Why SQLite instead of PostgreSQL, DuckDB, or a cloud data warehouse? SQLite requires zero configuration, ships as a single file you can copy or back up trivially, and supports read-only URI mode (`file:health.db?mode=ro`) so the agent layer can never accidentally corrupt the data. For a single-user health analytics project with well under a million rows, SQLite provides everything you need with none of the operational overhead.

The loader script reads every CSV in `cleaned/` and upserts into the corresponding SQLite table. It also enriches lab results with category labels and ficha numbers.

```bash
# Incremental upsert — safe to re-run anytime, won't duplicate rows
python scripts/load_csv.py

# Full rebuild — drops all tables and recreates from schema.sql
python scripts/load_csv.py --full
```

The loader processes sources in this order: body_composition → garmin (7 tables) → lab_results → sleep_studies → imaging_studies → clinical_observations → cpap_sessions → cpap_devices. Each load is registered in the `data_sources` table with a timestamp and row count.

Key behaviors of the loader: lab results get automatic `category` assignment (13 categories mapped from biomarker name) and `ficha` linkage (collection date → Fleury order number). Non-numeric lab values like "não reagente" are stored as NULL in the `value` column (the original text is preserved in the source CSV). Imaging study values can be numeric (`value` column) or descriptive (`value_text` column). All tables use `INSERT OR REPLACE` or `ON CONFLICT ... DO UPDATE` for idempotent reloads.

### Adding a new data source

To add a completely new source (e.g., Oura ring, CGM sensor):

1. Create `raw/{source_name}/` and drop the raw export there
2. Create a cleaned CSV in `cleaned/` that maps to a new table
3. Add the table definition to `config/schema.sql` (with `CREATE TABLE IF NOT EXISTS`)
4. Add a loader entry in `scripts/load_csv.py` (either use `load_generic_csv` or write a custom loader function)
5. Run `python scripts/load_csv.py` — the `ensure_schema()` call creates the new table automatically
6. Update `docs/data_dictionary.md` with the new table's column descriptions

## Data Sources

| Source | Raw Location | Cleaned File(s) | DB Table(s) | Granularity |
|--------|-------------|-----------------|-------------|-------------|
| FitDays Scale | raw/scale/ | body_composition.csv | body_composition | every 2-3 days |
| Garmin Connect | raw/garmin/ | garmin_*.csv (7 files) | garmin_* (7 tables) | weekly/monthly |
| Fleury Labs | medical_tests/*.pdf | lab_results.csv | lab_results | per test date |
| Fleury Imaging | medical_tests/*.pdf | imaging_studies.csv | imaging_studies | per study date |
| Fleury PSG | medical_tests/*.pdf | sleep_studies.csv | sleep_studies | per study |
| ResMed myAir | raw/cpap/ | cpap_sessions.csv, cpap_devices.csv | cpap_sessions, cpap_devices | nightly |
| Manual | raw/supplementation/, raw/surgeries/ | clinical_observations.csv | clinical_observations | event-based |

## When This Module Changes

New data source (e.g., Oura ring), new device export format, new ingestion frequency, or new medical test results. The knowledge and agent layers are unaffected.

## Dependencies

None. This is the bottom of the stack.
