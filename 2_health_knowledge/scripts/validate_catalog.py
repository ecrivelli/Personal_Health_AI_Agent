"""
Catalog Validator for Eduardo's Health Knowledge Layer.

Verifies the integrity of the dbt-style YAML catalog under
2_health_knowledge/catalog/ by cross-checking it against:
  1. Itself — every YAML must parse, every model name must be unique
  2. The SQLite database — every catalog model must exist as a table,
     and every documented column must exist (and vice versa)
  3. The OWL ontology — every meta.ontology_class IRI must resolve to
     an actual class in ontology/

Usage:
    python validate_catalog.py                # full report
    python validate_catalog.py --quick        # only show problems

Exit codes:
    0 — all checks passed
    1 — warnings present
    2 — errors present
"""
import sys
import os
import glob
import sqlite3
from collections import defaultdict

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML is required. Install with: pip install pyyaml")
    sys.exit(2)

try:
    from rdflib import Graph
except ImportError:
    print("ERROR: rdflib is required. Install with: pip install rdflib")
    sys.exit(2)


# Paths
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_DIR = os.path.join(ROOT, "catalog")
ONTOLOGY_DIR = os.path.join(ROOT, "ontology")
DB_PATH = os.path.join(os.path.dirname(ROOT), "1_health_data", "database", "health.db")

# Ontology IRI prefix expansions
PREFIX_MAP = {
    "crv:":      "https://crivelli.health/ontology/core#",
    "crv-met:":  "https://crivelli.health/ontology/metabolic#",
    "crv-slp:":  "https://crivelli.health/ontology/sleep#",
    "crv-anth:": "https://crivelli.health/ontology/anthropometric#",
    "crv-end:":  "https://crivelli.health/ontology/endocrine#",
    "crv-cv:":   "https://crivelli.health/ontology/cardiovascular#",
    "crv-rh:":   "https://crivelli.health/ontology/renal_hepatic#",
    "crv-hem:":  "https://crivelli.health/ontology/hematologic#",
    "crv-msk:":  "https://crivelli.health/ontology/musculoskeletal#",
}


def color(s, c):
    if not sys.stdout.isatty():
        return s
    codes = {"green": 92, "yellow": 93, "red": 91, "blue": 94, "bold": 1}
    return f"\033[{codes[c]}m{s}\033[0m"


def expand_iri(short):
    for prefix, ns in PREFIX_MAP.items():
        if short.startswith(prefix):
            return ns + short[len(prefix):]
    return None


def load_catalog():
    """Parse all catalog YAMLs. Returns (data, parse_errors)."""
    yamls = sorted(
        glob.glob(os.path.join(CATALOG_DIR, "sources", "*.yml"))
        + glob.glob(os.path.join(CATALOG_DIR, "tables", "*.yml"))
    )
    data = {}
    errors = []
    for f in yamls:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data[f] = yaml.safe_load(fh)
        except Exception as e:
            errors.append((f, str(e)))
    return data, errors


def load_ontology_iris():
    """Load all ontology files and return the set of subject IRIs."""
    g = Graph()
    files = (glob.glob(os.path.join(ONTOLOGY_DIR, "*.ttl"))
             + glob.glob(os.path.join(ONTOLOGY_DIR, "domains", "*.ttl")))
    for f in files:
        g.parse(f, format="turtle")
    return {str(s) for s in g.subjects()}


def main():
    quick = "--quick" in sys.argv
    issues = {"pass": 0, "warn": 0, "fail": 0}
    findings = []

    def add(status, check, detail):
        issues[status] += 1
        findings.append((status, check, detail))

    # 1. Parse all YAMLs
    data, parse_errors = load_catalog()
    for f, err in parse_errors:
        add("fail", "yaml.parse", f"{os.path.basename(f)}: {err}")
    if not parse_errors:
        add("pass", "yaml.parse", f"{len(data)} files parsed")

    # 2. Check uniqueness of model names
    model_locations = defaultdict(list)
    for f, d in data.items():
        for m in (d or {}).get("models", []) or []:
            model_locations[m["name"]].append(os.path.basename(f))
    duplicates = {n: locs for n, locs in model_locations.items() if len(locs) > 1}
    if duplicates:
        for name, locs in duplicates.items():
            add("fail", "models.unique", f"'{name}' defined in: {locs}")
    else:
        add("pass", "models.unique", f"{len(model_locations)} models, all unique")

    # 3. Cross-check models vs DB tables
    if not os.path.exists(DB_PATH):
        add("warn", "db.connect", f"Database not found at {DB_PATH} — skipping DB cross-check")
        db_tables = set()
    else:
        # Copy DB to avoid WAL conflicts
        import shutil, tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
        shutil.copy(DB_PATH, tmp)
        for ext in ["-wal", "-shm"]:
            try: os.remove(tmp + ext)
            except FileNotFoundError: pass
        conn = sqlite3.connect(tmp)
        db_tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        catalog_models = set(model_locations.keys())
        missing_in_db = catalog_models - db_tables
        missing_in_cat = db_tables - catalog_models - {"sqlite_sequence"}
        if missing_in_db:
            for t in sorted(missing_in_db):
                add("fail", "model.in_db", f"Catalog references '{t}' but it doesn't exist in DB")
        if missing_in_cat:
            for t in sorted(missing_in_cat):
                add("warn", "table.in_catalog", f"DB has '{t}' but it's not in any catalog file")
        if not missing_in_db and not missing_in_cat:
            add("pass", "model.in_db", f"{len(catalog_models)} catalog models all match DB tables")

        # 4. Per-column cross-check
        col_issues = 0
        for f, d in data.items():
            for m in (d or {}).get("models", []) or []:
                tname = m["name"]
                if tname not in db_tables:
                    continue
                cat_cols = {c["name"] for c in m.get("columns", []) or []}
                db_cols = {row[1] for row in conn.execute(f"PRAGMA table_info({tname})")}
                only_cat = cat_cols - db_cols
                only_db = db_cols - cat_cols
                if only_cat:
                    add("fail", "column.in_db", f"{tname}: catalog documents missing-in-DB columns: {sorted(only_cat)}")
                    col_issues += 1
                if only_db:
                    add("warn", "column.documented", f"{tname}: DB has undocumented columns: {sorted(only_db)}")
                    col_issues += 1
        if col_issues == 0 and db_tables:
            add("pass", "column.in_db", "All documented columns exist in DB and vice versa")

        conn.close()

    # 5. Cross-check ontology IRI references
    if os.path.exists(ONTOLOGY_DIR):
        try:
            ontology_iris = load_ontology_iris()
            referenced = set()
            for f, d in data.items():
                for m in (d or {}).get("models", []) or []:
                    for c in m.get("columns", []) or []:
                        iri = (c.get("meta") or {}).get("ontology_class")
                        if iri:
                            referenced.add(iri)
            unresolvable = []
            for short in referenced:
                full = expand_iri(short)
                if full is None or full not in ontology_iris:
                    unresolvable.append(short)
            if unresolvable:
                for u in sorted(unresolvable):
                    add("fail", "ontology.iri", f"IRI '{u}' not found in ontology")
            else:
                add("pass", "ontology.iri", f"{len(referenced)} ontology IRIs all resolve")
        except Exception as e:
            add("warn", "ontology.load", f"Could not load ontology: {e}")
    else:
        add("warn", "ontology.load", f"Ontology directory not found at {ONTOLOGY_DIR}")

    # Render report
    print(color("\n=== Catalog Validation ===", "bold"))
    print(f"  Catalog: {CATALOG_DIR}")
    print(f"  Database: {DB_PATH}\n")

    icons = {"pass": color("OK  ", "green"), "warn": color("WARN", "yellow"), "fail": color("FAIL", "red")}
    for status, check, detail in findings:
        if quick and status == "pass":
            continue
        print(f"  [{icons[status]}] {check:24s} {detail}")

    print(f"\n{color('Summary:', 'bold')}")
    print(f"  {color('Pass:', 'green')} {issues['pass']}   "
          f"{color('Warn:', 'yellow')} {issues['warn']}   "
          f"{color('Fail:', 'red')} {issues['fail']}")

    if issues["fail"]:
        print(color("\nOVERALL: CRITICAL ISSUES\n", "red"))
        sys.exit(2)
    elif issues["warn"]:
        print(color("\nOVERALL: WARNINGS PRESENT\n", "yellow"))
        sys.exit(1)
    else:
        print(color("\nOVERALL: HEALTHY\n", "green"))
        sys.exit(0)


if __name__ == "__main__":
    main()
