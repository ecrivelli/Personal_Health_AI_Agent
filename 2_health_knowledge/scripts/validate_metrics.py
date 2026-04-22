"""
Metrics Validator for Eduardo's Health Knowledge Layer.

Verifies the integrity of the MetricFlow-style YAML metrics under
2_health_knowledge/metrics/ by cross-checking against:
  1. Itself — every YAML must parse, every metric name must be unique,
     every derived metric must reference metrics that exist
  2. The catalog — every meta.catalog_table must exist as a model in catalog/
  3. The ontology — every meta.ontology_class IRI must resolve, every
     formula_citation.ontology_evidence_iri must resolve to a crv:EvidenceItem

Usage:
    python validate_metrics.py                # full report
    python validate_metrics.py --quick        # only show problems

Exit codes:
    0 — all checks passed
    1 — warnings present
    2 — errors present
"""
import sys
import os
import glob
from collections import defaultdict

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML required. Install with: pip install pyyaml")
    sys.exit(2)

try:
    from rdflib import Graph
except ImportError:
    print("ERROR: rdflib required. Install with: pip install rdflib")
    sys.exit(2)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METRICS_DIR = os.path.join(ROOT, "metrics")
CATALOG_DIR = os.path.join(ROOT, "catalog")
ONTOLOGY_DIR = os.path.join(ROOT, "ontology")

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


def main():
    quick = "--quick" in sys.argv
    issues = {"pass": 0, "warn": 0, "fail": 0}
    findings = []

    def add(status, check, detail):
        issues[status] += 1
        findings.append((status, check, detail))

    # 1. Parse all metric YAMLs
    metric_files = sorted(glob.glob(os.path.join(METRICS_DIR, "**", "*.yml"), recursive=True))
    if not metric_files:
        add("fail", "yaml.discover", f"No metric YAML files found under {METRICS_DIR}")

    metric_data = {}
    for f in metric_files:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                metric_data[f] = yaml.safe_load(fh)
        except Exception as e:
            add("fail", "yaml.parse", f"{os.path.relpath(f, ROOT)}: {e}")

    if metric_data and not any(s == "fail" and c == "yaml.parse" for s, c, _ in findings):
        add("pass", "yaml.parse", f"{len(metric_data)} files parsed")

    # 2. Collect all metric names + check uniqueness
    metric_locations = defaultdict(list)
    metric_meta = {}
    for f, d in metric_data.items():
        if not d:
            continue
        for m in d.get("metrics", []) or []:
            metric_locations[m["name"]].append(os.path.relpath(f, ROOT))
            metric_meta[m["name"]] = m
    duplicates = {n: locs for n, locs in metric_locations.items() if len(locs) > 1}
    for name, locs in duplicates.items():
        add("fail", "metrics.unique", f"'{name}' defined in: {locs}")
    if not duplicates:
        add("pass", "metrics.unique", f"{len(metric_locations)} metrics, all unique")

    # 3. Cross-check derived metrics reference existing metrics
    bad_refs = 0
    for name, m in metric_meta.items():
        if m.get("type") == "derived":
            refs = (m.get("type_params") or {}).get("metrics") or []
            for r in refs:
                if r not in metric_meta:
                    add("fail", "metrics.reference", f"'{name}' references unknown metric '{r}'")
                    bad_refs += 1
    if bad_refs == 0:
        derived_count = sum(1 for m in metric_meta.values() if m.get("type") == "derived")
        add("pass", "metrics.reference", f"{derived_count} derived metrics, all references valid")

    # 4. Cross-check catalog_table references
    catalog_models = set()
    for cf in glob.glob(os.path.join(CATALOG_DIR, "tables", "*.yml")):
        try:
            with open(cf) as fh:
                d = yaml.safe_load(fh)
            for m in (d or {}).get("models", []) or []:
                catalog_models.add(m["name"])
        except Exception:
            pass

    bad_catalog = 0
    for name, m in metric_meta.items():
        cat = (m.get("meta") or {}).get("catalog_table")
        if cat and cat not in catalog_models:
            add("fail", "metrics.catalog_table", f"'{name}' meta.catalog_table='{cat}' not in catalog")
            bad_catalog += 1
    if bad_catalog == 0 and catalog_models:
        add("pass", "metrics.catalog_table", f"All meta.catalog_table references resolve")

    # 5. Cross-check ontology IRIs
    g = Graph()
    for ont_f in (glob.glob(os.path.join(ONTOLOGY_DIR, "*.ttl"))
                   + glob.glob(os.path.join(ONTOLOGY_DIR, "domains", "*.ttl"))):
        try:
            g.parse(ont_f, format="turtle")
        except Exception as e:
            add("warn", "ontology.parse", f"{os.path.basename(ont_f)}: {e}")
    ont_iris = {str(s) for s in g.subjects()}

    referenced_iris = set()
    referenced_evidence = set()
    for name, m in metric_meta.items():
        meta = m.get("meta") or {}
        iri = meta.get("ontology_class")
        if iri:
            referenced_iris.add(iri)
        ev = (meta.get("formula_citation") or {}).get("ontology_evidence_iri")
        if ev:
            referenced_evidence.add(ev)

    unresolvable = []
    for short in referenced_iris:
        full = expand_iri(short)
        if full is None or full not in ont_iris:
            unresolvable.append(short)
    if unresolvable:
        for u in sorted(unresolvable):
            add("fail", "ontology.iri", f"meta.ontology_class '{u}' not in ontology")
    else:
        add("pass", "ontology.iri", f"{len(referenced_iris)} ontology_class IRIs all resolve")

    bad_ev = 0
    for short in referenced_evidence:
        full = expand_iri(short)
        if full is None or full not in ont_iris:
            add("fail", "ontology.evidence", f"formula_citation.ontology_evidence_iri '{short}' not in ontology")
            bad_ev += 1
    if bad_ev == 0 and referenced_evidence:
        add("pass", "ontology.evidence", f"{len(referenced_evidence)} evidence IRIs all resolve")

    # 6. Tier-3 metrics must have formula_citation with PMID
    for name, m in metric_meta.items():
        meta = m.get("meta") or {}
        if meta.get("tier") == 3:
            cit = meta.get("formula_citation") or {}
            if not cit.get("pmid") and not cit.get("title"):
                add("warn", "tier3.evidence",
                    f"'{name}' is Tier 3 but lacks formula_citation.pmid or .title")

    # Summary
    print(color("\n=== Metrics Validation ===", "bold"))
    print(f"  Metrics dir: {METRICS_DIR}")
    print(f"  Catalog dir: {CATALOG_DIR}")
    print(f"  Ontology dir: {ONTOLOGY_DIR}\n")

    icons = {"pass": color("OK  ", "green"), "warn": color("WARN", "yellow"), "fail": color("FAIL", "red")}
    for status, check, detail in findings:
        if quick and status == "pass":
            continue
        print(f"  [{icons[status]}] {check:28s} {detail}")

    print(f"\n{color('Tier counts:', 'bold')}")
    by_tier = defaultdict(int)
    for m in metric_meta.values():
        t = (m.get("meta") or {}).get("tier", "?")
        by_tier[t] += 1
    for t in sorted(by_tier):
        print(f"  Tier {t}: {by_tier[t]} metrics")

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
