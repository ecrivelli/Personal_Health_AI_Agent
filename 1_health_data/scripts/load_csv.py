"""
Data loader for Eduardo's Health Database.
Loads all cleaned CSVs into the SQLite database.
Supports both full reload and incremental upsert.

Usage:
    python load_csv.py              # incremental upsert (safe, default)
    python load_csv.py --full       # drop + recreate all tables from schema
"""
import csv
import sqlite3
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'database', 'health.db')
SCHEMA_PATH = os.path.join(BASE_DIR, 'config', 'schema.sql')
CLEANED_DIR = os.path.join(BASE_DIR, 'cleaned')
RAW_DIR = os.path.join(BASE_DIR, 'raw')

# ============================================================
# CATEGORY MAPPING FOR LAB RESULTS
# ============================================================
BIOMARKER_CATEGORIES = {
    # Hematology
    'Hemoglobina': 'hematology', 'Hematócrito': 'hematology',
    'Eritrócitos': 'hematology', 'VCM': 'hematology', 'HCM': 'hematology',
    'CHCM': 'hematology', 'RDW': 'hematology', 'Leucócitos': 'hematology',
    'Plaquetas': 'hematology', 'Neutrófilos': 'hematology',
    'Linfócitos': 'hematology', 'Monócitos': 'hematology',
    'Eosinófilos': 'hematology', 'Basófilos': 'hematology',
    'Hemossedimentação (VHS)': 'hematology',
    'Volume Plaquetário Médio': 'hematology',  # MPV
    'Tempo de Protrombina': 'hematology', 'INR': 'hematology', 'TTPA': 'hematology',
    # Metabolic
    'Glicose': 'metabolic', 'Hemoglobina Glicada': 'metabolic',
    'Glicemia Média Estimada': 'metabolic',
    'Insulina': 'metabolic', 'HOMA-IR': 'metabolic',
    'Ácido Úrico': 'metabolic', 'Creatinina': 'metabolic',
    'Ureia': 'metabolic', 'Cistatina C': 'metabolic',
    'TFG (CKD-EPI)': 'metabolic', 'TFG CKD-EPI 2021': 'metabolic',
    'Creatinina Urinária': 'metabolic', 'Albuminúria': 'metabolic',
    # Lipids
    'Colesterol Total': 'lipids', 'HDL': 'lipids', 'LDL': 'lipids',
    'HDL-Colesterol': 'lipids', 'LDL-Colesterol': 'lipids',
    'VLDL-Colesterol': 'lipids', 'Colesterol não-HDL': 'lipids',
    'Não-HDL': 'lipids',
    'Triglicerídeos': 'lipids', 'Triglicérides': 'lipids',
    'ApoB': 'lipids', 'Lp(a)': 'lipids',
    # Liver
    'TGO (AST)': 'liver', 'TGP (ALT)': 'liver',
    'AST (TGO)': 'liver', 'ALT (TGP)': 'liver',
    'GGT': 'liver', 'Gama-GT': 'liver',
    'Fosfatase Alcalina': 'liver', 'Bilirrubina Total': 'liver',
    'Bilirrubina Direta': 'liver', 'Bilirrubina Indireta': 'liver',
    # Thyroid
    'TSH': 'thyroid', 'T4 Livre': 'thyroid', 'T3 Livre': 'thyroid',
    # Hormones
    'Testosterona Total': 'hormones', 'Testosterona Livre': 'hormones',
    'Testosterona Biodisponível': 'hormones',
    'SHBG': 'hormones', 'Cortisol': 'hormones',
    'DHEA-S': 'hormones', 'DHEA': 'hormones',
    'Estradiol': 'hormones', 'LH': 'hormones', 'FSH': 'hormones',
    'Prolactina': 'hormones', 'IGF-1': 'hormones',
    # Vitamins & minerals
    'Vitamina D (25-OH)': 'vitamins_minerals', '25-OH Vitamina D': 'vitamins_minerals',
    'Vitamina B12': 'vitamins_minerals', 'Vitamina B-12': 'vitamins_minerals',
    'Ácido Fólico': 'vitamins_minerals', 'Magnésio': 'vitamins_minerals',
    'Zinco': 'vitamins_minerals', 'Cálcio': 'vitamins_minerals',
    'Fósforo': 'vitamins_minerals', 'Sódio': 'vitamins_minerals',
    'Potássio': 'vitamins_minerals',
    # Iron
    'Ferro': 'iron', 'Ferritina': 'iron', 'Transferrina': 'iron',
    'Saturação de Transferrina': 'iron',
    # Inflammation
    'PCR Ultrassensível': 'inflammation',
    # Prostate
    'PSA Total': 'prostate', 'PSA Livre': 'prostate',
    'PSA Livre/Total': 'prostate',
    # Muscle
    'CK (Creatinoquinase)': 'muscle',
    # Serology
    'Anti-HBs': 'serology', 'AgHBs': 'serology',
    'Anti-HBc Total': 'serology', 'Anti-HCV': 'serology', 'HIV': 'serology',
}

# Ficha mapping (collection date → ficha number)
DATE_TO_FICHA = {
    '2025-01-08': '4602361937',
    '2025-05-13': '4230018270',
    '2025-08-10': '4602413362',
    '2026-01-30': '4230022024',
}


def read_csv(filename):
    """Read a CSV file and return list of dicts."""
    filepath = os.path.join(CLEANED_DIR, filename)
    if not os.path.exists(filepath):
        print(f"  SKIP: {filename} not found")
        return []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        return list(reader)


def full_reload(conn):
    """Drop all tables/views and recreate from schema."""
    print("FULL RELOAD: dropping all objects and recreating from schema.sql")
    # Drop views first, then tables
    objects = conn.execute(
        "SELECT type, name FROM sqlite_master WHERE type IN ('view','table') AND name != 'sqlite_sequence'"
    ).fetchall()
    for obj_type, name in objects:
        conn.execute(f"DROP {obj_type} IF EXISTS [{name}]")
    conn.commit()

    with open(SCHEMA_PATH, 'r') as f:
        conn.executescript(f.read())
    print("  Schema recreated.")


def ensure_schema(conn):
    """Create any missing tables/views from schema (incremental)."""
    with open(SCHEMA_PATH, 'r') as f:
        conn.executescript(f.read())


def load_lab_results(conn):
    """Load lab_results.csv with category enrichment and upsert."""
    rows = read_csv('lab_results.csv')
    if not rows:
        return 0

    inserted = 0
    for row in rows:
        biomarker = row['biomarker']
        category = BIOMARKER_CATEGORIES.get(biomarker)
        ficha = DATE_TO_FICHA.get(row['date'])

        # Handle non-numeric values (e.g. 'não reagente', '<3')
        raw_value = row['value']
        try:
            value = float(raw_value)
        except (ValueError, TypeError):
            value = None  # store as NULL; the raw text is still in the CSV

        try:
            conn.execute("""
                INSERT INTO lab_results (date, biomarker, value, unit, reference_range, flag, category, source, ficha)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Fleury', ?)
                ON CONFLICT(date, biomarker) DO UPDATE SET
                    value = excluded.value,
                    unit = excluded.unit,
                    reference_range = excluded.reference_range,
                    flag = excluded.flag,
                    category = COALESCE(excluded.category, lab_results.category),
                    ficha = COALESCE(excluded.ficha, lab_results.ficha)
            """, (row['date'], biomarker, value, row['unit'], row['reference_range'],
                  row['flag'], category, ficha))
            inserted += 1
        except sqlite3.Error as e:
            print(f"  ERROR on {row['date']} {biomarker}: {e}")

    conn.commit()
    return inserted


def load_imaging_studies(conn):
    """Load imaging_studies.csv with upsert."""
    rows = read_csv('imaging_studies.csv')
    if not rows:
        return 0

    inserted = 0
    for row in rows:
        # Handle numeric vs text values
        raw_value = row.get('value', '')
        try:
            value = float(raw_value) if raw_value else None
        except (ValueError, TypeError):
            value = None

        # Store non-numeric values in value_text
        value_text = raw_value if value is None and raw_value else None

        try:
            conn.execute("""
                INSERT INTO imaging_studies (date, study_type, study_name, ficha, key_finding,
                    value, value_text, unit, reference, flag, notes, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Fleury')
                ON CONFLICT(date, study_name, key_finding) DO UPDATE SET
                    study_type = excluded.study_type,
                    ficha = COALESCE(excluded.ficha, imaging_studies.ficha),
                    value = excluded.value,
                    value_text = excluded.value_text,
                    unit = excluded.unit,
                    reference = excluded.reference,
                    flag = excluded.flag,
                    notes = excluded.notes
            """, (row['date'], row['study_type'], row['study_name'], row.get('ficha'),
                  row['key_finding'], value, value_text, row.get('unit'),
                  row.get('reference'), row.get('flag'), row.get('notes')))
            inserted += 1
        except sqlite3.Error as e:
            print(f"  ERROR on {row['date']} {row.get('study_name')} {row.get('key_finding')}: {e}")

    conn.commit()
    return inserted


def load_sleep_studies(conn):
    """Load sleep_studies.csv with upsert."""
    rows = read_csv('sleep_studies.csv')
    if not rows:
        return 0

    inserted = 0
    for row in rows:
        # Build column list dynamically from CSV headers that match table columns
        table_cols = [d[1] for d in conn.execute("PRAGMA table_info(sleep_studies)").fetchall()]
        insert_cols = []
        insert_vals = []
        for col in row:
            if col in table_cols and row[col]:
                insert_cols.append(col)
                try:
                    insert_vals.append(float(row[col]))
                except (ValueError, TypeError):
                    insert_vals.append(row[col])

        placeholders = ', '.join(['?'] * len(insert_cols))
        col_names = ', '.join(insert_cols)

        try:
            conn.execute(f"""
                INSERT OR REPLACE INTO sleep_studies ({col_names})
                VALUES ({placeholders})
            """, insert_vals)
            inserted += 1
        except sqlite3.Error as e:
            print(f"  ERROR on sleep study {row.get('date')}: {e}")

    conn.commit()
    return inserted


def load_generic_csv(conn, filename, table_name, unique_cols=None):
    """Generic CSV loader for simple tables (garmin, body_composition)."""
    rows = read_csv(filename)
    if not rows:
        return 0

    table_cols = [d[1] for d in conn.execute(f"PRAGMA table_info({table_name})").fetchall()]
    inserted = 0

    for row in rows:
        insert_cols = []
        insert_vals = []
        for col in row:
            if col in table_cols and row[col] not in (None, ''):
                insert_cols.append(col)
                try:
                    insert_vals.append(float(row[col]))
                except (ValueError, TypeError):
                    insert_vals.append(row[col])

        placeholders = ', '.join(['?'] * len(insert_cols))
        col_names = ', '.join(insert_cols)

        try:
            conn.execute(f"INSERT OR REPLACE INTO {table_name} ({col_names}) VALUES ({placeholders})",
                         insert_vals)
            inserted += 1
        except sqlite3.Error as e:
            print(f"  ERROR in {table_name}: {e}")

    conn.commit()
    return inserted


def update_data_sources(conn, source_name, source_type, file_path, rows_imported):
    """Update the data_sources registry."""
    conn.execute("""
        INSERT OR REPLACE INTO data_sources (source_name, source_type, file_path, rows_imported, imported_at, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (source_name, source_type, file_path, rows_imported,
          datetime.now().isoformat(), f'Loaded by load_csv.py'))
    conn.commit()


def main():
    full = '--full' in sys.argv

    print(f"Database: {DB_PATH}")
    print(f"Mode: {'FULL RELOAD' if full else 'INCREMENTAL UPSERT'}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=DELETE")

    if full:
        full_reload(conn)
    else:
        ensure_schema(conn)

    # Load each data source
    loaders = [
        ('Body Composition', 'fitdays', 'body_composition.csv', 'body_composition',
         lambda: load_generic_csv(conn, 'body_composition.csv', 'body_composition')),
        ('Garmin Steps', 'garmin', 'garmin_steps.csv', 'garmin_steps',
         lambda: load_generic_csv(conn, 'garmin_steps.csv', 'garmin_steps')),
        ('Garmin Stress', 'garmin', 'garmin_stress.csv', 'garmin_stress',
         lambda: load_generic_csv(conn, 'garmin_stress.csv', 'garmin_stress')),
        ('Garmin Floors', 'garmin', 'garmin_floors.csv', 'garmin_floors',
         lambda: load_generic_csv(conn, 'garmin_floors.csv', 'garmin_floors')),
        ('Garmin Sleep', 'garmin', 'garmin_sleep.csv', 'garmin_sleep',
         lambda: load_generic_csv(conn, 'garmin_sleep.csv', 'garmin_sleep')),
        ('Garmin Activities', 'garmin', 'garmin_activities.csv', 'garmin_activities',
         lambda: load_generic_csv(conn, 'garmin_activities.csv', 'garmin_activities')),
        ('Garmin Activity Time', 'garmin', 'garmin_activity_time.csv', 'garmin_activity_time',
         lambda: load_generic_csv(conn, 'garmin_activity_time.csv', 'garmin_activity_time')),
        ('Garmin Pilates', 'garmin', 'garmin_pilates.csv', 'garmin_pilates',
         lambda: load_generic_csv(conn, 'garmin_pilates.csv', 'garmin_pilates')),
        ('Lab Results', 'lab', 'lab_results.csv', None,
         lambda: load_lab_results(conn)),
        ('Sleep Studies', 'lab', 'sleep_studies.csv', None,
         lambda: load_sleep_studies(conn)),
        ('Imaging Studies', 'lab', 'imaging_studies.csv', None,
         lambda: load_imaging_studies(conn)),
        ('Clinical Observations', 'manual', 'clinical_observations.csv', 'clinical_observations',
         lambda: load_generic_csv(conn, 'clinical_observations.csv', 'clinical_observations')),
        ('CPAP Sessions', 'resmed', 'cpap_sessions.csv', 'cpap_sessions',
         lambda: load_generic_csv(conn, 'cpap_sessions.csv', 'cpap_sessions')),
    ]

    for name, src_type, csv_file, table, loader_fn in loaders:
        print(f"Loading {name}...")
        count = loader_fn()
        print(f"  → {count} rows processed")
        update_data_sources(conn, name, src_type, f'cleaned/{csv_file}', count)

    # Summary
    print("\n=== DATABASE SUMMARY ===")
    for table_name in ['patient_profile', 'body_composition', 'garmin_steps',
                        'garmin_stress', 'garmin_floors', 'garmin_sleep',
                        'garmin_activities', 'garmin_activity_time', 'garmin_pilates',
                        'lab_results', 'reference_ranges', 'sleep_studies',
                        'imaging_studies', 'clinical_observations', 'data_sources']:
        try:
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            print(f"  {table_name}: {count} rows")
        except sqlite3.Error:
            print(f"  {table_name}: TABLE NOT FOUND")

    conn.close()
    print("\nDone.")


if __name__ == '__main__':
    main()
