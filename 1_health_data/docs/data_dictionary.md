# Data Dictionary — Eduardo Crivelli Health Database

A data dictionary is a reference document that describes every table, column, data type, and unit in a database. If you have ever opened a dataset and wondered "what does this column actually mean?" or "is this value in milligrams or micrograms?", you have felt the pain that a data dictionary prevents. For health data especially, ambiguity can be dangerous: confusing mg/dL with mmol/L for glucose, for example, would make every reference range comparison meaningless.

This dictionary is organized by table. Each table section lists its columns along with their SQL type, unit of measurement, and a plain-language description. Where a column has a controlled vocabulary (like the `flag` column in `lab_results`), the allowed values are listed. The tables overview at the top gives you a quick map of what lives where.

One thing you will notice is that biomarker names in the `lab_results` table are in Portuguese (e.g., "Testosterona Total" rather than "Total Testosterone"). This is intentional: the names are preserved exactly as they appear on the Fleury laboratory reports, which are the source of truth. Translating them would introduce a mapping step that could silently lose or alter clinical meaning. The semantic layer in Module 2 handles the mapping to standardized English identifiers where needed.

## Tables Overview

| Table | Description | Rows | Granularity | Source |
|-------|-------------|------|-------------|--------|
| patient_profile | Patient demographics and clinical context | 1 | static | manual |
| body_composition | Body composition measurements from smart scale | ~109 | every 2-3 days | FitDays (raw/scale/) |
| garmin_steps | Weekly step totals | 52 | weekly | Garmin Connect (raw/garmin/) |
| garmin_stress | Weekly average stress scores | 52 | weekly | Garmin Connect (raw/garmin/) |
| garmin_sleep | Weekly sleep quality metrics | 52 | weekly | Garmin Connect (raw/garmin/) |
| garmin_floors | Weekly floors climbed/descended | 52 | weekly | Garmin Connect (raw/garmin/) |
| garmin_activities | Monthly activity counts by type | ~45 | monthly | Garmin Connect (raw/garmin/) |
| garmin_activity_time | Monthly activity duration by type | ~45 | monthly | Garmin Connect (raw/garmin/) |
| garmin_pilates | Monthly pilates session summaries | ~10 | monthly | Garmin Connect (raw/garmin/) |
| lab_results | Blood test results with flags | ~271 | per test date | Fleury Labs (medical_tests/) |
| reference_ranges | Biomarker reference ranges | 60 | static | Fleury Labs |
| sleep_studies | Polysomnography / home sleep test results | 1 | per study | Fleury Labs (medical_tests/) |
| imaging_studies | Non-lab medical studies (cardiac, orthopedic, etc.) | ~25 | per study | Fleury Labs (medical_tests/) |
| cpap_sessions | Nightly CPAP therapy data from ResMed myAir | ~13 | nightly | ResMed myAir (raw/cpap/) |
| cpap_devices | CPAP device and mask registry | 1 | per device | ResMed myAir (raw/cpap/) |
| clinical_observations | Medications, supplements, surgeries, events | ~7 | event-based | manual (raw/supplementation/, raw/surgeries/) |
| data_sources | Registry of imported data files | ~14 | per import | automatic |

## body_composition

| Column | Type | Unit | Description |
|--------|------|------|-------------|
| date | DATE | YYYY-MM-DD | Measurement date |
| time | TEXT | HH:MM | Time of measurement |
| weight_kg | REAL | kg | Total body weight |
| bmi | REAL | kg/m² | Body Mass Index |
| body_fat_pct | REAL | % | Total body fat percentage |
| subcutaneous_fat_pct | REAL | % | Subcutaneous fat percentage |
| visceral_fat | REAL | level | Visceral fat level (1-59 scale) |
| body_water_pct | REAL | % | Total body water percentage |
| skeletal_muscle_pct | REAL | % | Skeletal muscle as % of body weight |
| muscle_mass_kg | REAL | kg | Total muscle mass |
| bone_mass_kg | REAL | kg | Estimated bone mass |
| protein_pct | REAL | % | Protein as % of body weight |
| bmr_kcal | REAL | kcal | Basal metabolic rate |
| body_age | INTEGER | years | Metabolic age estimate |
| fat_mass_kg | REAL | kg | Absolute fat mass |
| water_weight_kg | REAL | kg | Absolute water weight |
| skeletal_muscle_mass_kg | REAL | kg | Absolute skeletal muscle mass |
| muscle_rate_pct | REAL | % | Muscle rate percentage |
| protein_mass_kg | REAL | kg | Absolute protein mass |
| obesity_pct | REAL | % | Obesity index |
| fat_free_weight_kg | REAL | kg | Fat-free body weight |
| smi | REAL | kg/m² | Skeletal Muscle Index |
| body_score | REAL | points | Overall body composition score |
| seg_fat_* | REAL | % | Segmental fat analysis (right_arm, left_arm, trunk, right_leg, left_leg) |
| seg_muscle_* | REAL | % | Segmental muscle balance (right_arm, left_arm, trunk, right_leg, left_leg) |
| impedance_* | REAL | Ω | Bioelectrical impedance (right_arm, left_arm, trunk, right_leg, left_leg) |

## lab_results

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Test collection date |
| biomarker | TEXT | Name of the biomarker (Portuguese) |
| value | REAL | Measured value (NULL for qualitative results like "não reagente") |
| unit | TEXT | Unit of measurement |
| reference_range | TEXT | Normal range (e.g., "70-99", "<150", ">40") |
| flag | TEXT | Status: normal, high, low, below_detection, unknown |
| category | TEXT | Category: hematology, metabolic, lipids, hormones, liver, thyroid, inflammation, vitamins_minerals, iron, prostate, muscle, serology |
| ficha | TEXT | Fleury lab order number |

## Lab Test Dates

| Date | Ficha | Notes |
|------|-------|-------|
| 2026-01-30 | 4230022024 | Most recent comprehensive panel |
| 2025-08-10 | 4602413362 | Pre-operative evaluation (knee surgery) |
| 2025-05-13 | 4230018270 | Includes Lp(a), urinalysis |
| 2024-08-03 | 4230014787 | |
| 2024-07-30 | 4230014729 | |
| 2024-06-08 | 4602316716 | |
| 2024-01-04 | 4230012231 | Baseline (earliest) |
| 2023-01-20 | — | Historical (PSA, hormones) |
| 2018-01-06 | — | Historical (PSA, hormones) |
| 2016-06-04 | — | Historical (hormones) |

## imaging_studies

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Study date |
| study_type | TEXT | Category: vascular, cardiac, orthopedic, pulmonary |
| study_name | TEXT | Specific study (e.g., "Ecocardiograma", "RM Joelhos Bilateral") |
| ficha | TEXT | Fleury lab order number |
| key_finding | TEXT | Name of the measured parameter |
| value | REAL | Numeric value (NULL for descriptive findings) |
| value_text | TEXT | Text value for non-numeric findings |
| unit | TEXT | Unit of measurement |
| reference | TEXT | Reference range |
| flag | TEXT | normal, high, low, unknown |

## cpap_sessions

| Column | Type | Unit | Description |
|--------|------|------|-------------|
| date | DATE | YYYY-MM-DD | Night of therapy |
| usage_hours | REAL | hours | Total CPAP usage time |
| ahi | REAL | events/hr | Residual AHI on therapy |
| mode | TEXT | — | Therapy mode (AutoSet, CPAP) |
| sleep_score | INTEGER | 0-100 | myAir composite score |
| ahi_score | INTEGER | 0-5 | AHI component of sleep_score |
| leak_score | INTEGER | 0-20 | Leak component |
| mask_score | INTEGER | 0-5 | Mask fit component |
| usage_score | INTEGER | 0-70 | Usage hours component |
| mask_session_count | INTEGER | count | Mask on/off events |
| leak_50_percentile | REAL | L/min | Median leak rate |
| leak_70_percentile | REAL | L/min | 70th percentile leak |
| leak_95_percentile | REAL | L/min | 95th percentile leak |
| device_serial | TEXT | — | Flow generator serial number |

## cpap_devices

| Column | Type | Description |
|--------|------|-------------|
| serial_number | TEXT | Device serial number |
| device_type | TEXT | PAP (positive airway pressure) |
| product_code | TEXT | ResMed product code |
| mask_name | TEXT | Mask manufacturer and model |
| mask_code | TEXT | Mask model code |
| assigned_date | DATE | Date device was assigned |
| is_active | BOOLEAN | Currently in use |

## clinical_observations

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Observation date |
| type | TEXT | medication, supplement, diet_change, event, symptom, note |
| description | TEXT | Free-text description |
| start_date | DATE | When it started (for ongoing items) |
| end_date | DATE | When it ended (NULL if ongoing) |
| active | BOOLEAN | Currently active |

## Views

| View | Description |
|------|-------------|
| v_weekly_summary | Joins weekly Garmin data with body composition averages |
| v_monthly_activity_summary | Monthly activity counts with body composition trends |
| v_latest_labs | Latest value for each biomarker with previous value for comparison |
| v_flagged_labs | All out-of-range lab results |
| v_cpap_weekly | Weekly CPAP therapy summary with compliance rate (>=4h/night) |
| v_imaging_timeline | Imaging studies grouped by date with abnormality flags |

## Raw Data Sources

| Source | Location | Format | Files | Notes |
|--------|----------|--------|-------|-------|
| ResMed myAir | raw/cpap/ | CSV (DynamoDB export) | 19 | SLEEP_RECORD.csv is the key clinical file |
| Garmin Connect | raw/garmin/ | CSV | 7 | Weekly/monthly aggregates |
| FitDays Scale | raw/scale/ | CSV | 1 | fitdays_eddie.csv |
| Supplements | raw/supplementation/ | CSV | 1 | current_supplements.csv + README |
| Surgeries | raw/surgeries/ | CSV | 1 | surgical_history.csv + README |

## Knowledge Graph

The knowledge graph (graph.json / graph.graphml) contains 127 nodes and 129 edges representing physiological relationships. Node categories: body_composition, activity, lifestyle, metabolic, lipids, hormones, thyroid, liver, kidney, inflammation, vitamins, iron, muscle, condition.

Edge attributes include: relationship type, direction of effect (+/-), prior strength (0-1), evidence level (weak/moderate/strong), and mechanism description.

Computed correlations (correlations.json) contain Pearson r values calculated from actual data, including lagged analyses.
