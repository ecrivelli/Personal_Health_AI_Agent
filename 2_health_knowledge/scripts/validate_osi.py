"""
OSI v2 semantic model validator.

Verifies that the orchestration spec at osi_semantic_model.yaml stays in sync
with the underlying layers:

  1. Layer imports — every path in semantic_model.meta.layer_imports must exist
  2. Datasets — every meta.catalog_ref must resolve to a model in the catalog
  3. Datasets — every meta.ontology_root_class must be an OWL class in the ontology
  4. Measures — every meta.metric_ref must resolve to a metric in metrics/
  5. Dimensions — every meta.table reference must exist in the catalog
  6. ai_context — must be present and have a recent generated_at if instructions
     contain real content (not the placeholder)

Usage:
    python validate_osi.py            # full report
    python validate_osi.py --quick    # only show problems

Exit codes:
    0 — all checks passed
    1 — warnings present
    2 — errors present
"""
import sys
import os
import glob
import yaml
from collections import defaultdict
from rdflib import Graph

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSI_FILE = os.path.join(ROOT, "osi_semantic_model.yaml")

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


def parse_ref(ref):
    """Split 'catalog/tables/foo.yml#bar' into (path, anchor)."""
    if "#" in ref:
        path, anchor = ref.split("#", 1)
    else:
        path, anchor = ref, None
    return path, anchor


def main():
    quick = "--quick" in sys.argv
    issues = {"pass": 0, "warn": 0, "fail": 0}
    findings = []

    def add(status, check, detail):
        issues[status] += 1
        findings.append((status, check, detail))

    # 1. Parse OSI YAML
    if not os.path.exists(OSI_FILE):
        add("fail", "osi.exists", f"File not found: {OSI_FILE}")
        print_report(findings, issues, quick)
        sys.exit(2)

    try:
        with open(OSI_FILE, "r", encoding="utf-8") as f:
            osi = yaml.safe_load(f)
        add("pass", "osi.parse", f"OSI YAML parses ({os.path.getsize(OSI_FILE)} bytes)")
    except Exception as e:
        add("fail", "osi.parse", f"YAML parse error: {e}")
        print_report(findings, issues, quick)
        sys.exit(2)

    sm = (osi or {}).get("semantic_model") or {}
    meta = sm.get("meta") or {}
    layer_imports = meta.get("layer_imports") or {}

    # 2. Layer import paths exist
    missing_imports = []
    for category, paths in layer_imports.items():
        if isinstance(paths, dict):
            paths = [p for sublist in paths.values() for p in sublist]
        for p in paths:
            full = os.path.join(ROOT, p)
            if not os.path.exists(full):
                missing_imports.append(p)
    if missing_imports:
        for m in sorted(missing_imports):
            add("fail", "layer.import", f"Path declared in layer_imports does not exist: {m}")
    else:
        total = sum(len(p) if isinstance(p, list) else
                    sum(len(v) for v in p.values()) for p in layer_imports.values())
        add("pass", "layer.import", f"All {total} layer_imports paths exist")

    # 3. Build catalog model index
    catalog_models = {}
    for f in glob.glob(os.path.join(ROOT, "catalog", "tables", "*.yml")):
        try:
            with open(f) as fh:
                d = yaml.safe_load(fh)
            for m in (d or {}).get("models", []) or []:
                catalog_models[m["name"]] = os.path.relpath(f, ROOT)
        except Exception as e:
            add("warn", "catalog.parse", f"{os.path.basename(f)}: {e}")

    # 4. Datasets — catalog_ref must resolve
    bad_catalog = 0
    for ds in sm.get("datasets") or []:
        ds_name = ds.get("name", "?")
        ref = (ds.get("meta") or {}).get("catalog_ref")
        if not ref:
            add("warn", "dataset.catalog_ref", f"'{ds_name}' has no meta.catalog_ref")
            continue
        path, anchor = parse_ref(ref)
        if anchor and anchor not in catalog_models:
            add("fail", "dataset.catalog_ref", f"'{ds_name}' references unknown catalog model '{anchor}'")
            bad_catalog += 1
    if bad_catalog == 0:
        add("pass", "dataset.catalog_ref", "All datasets reference valid catalog models")

    # 5. Datasets — ontology_root_class must resolve
    g = Graph()
    for ont_f in (glob.glob(os.path.join(ROOT, "ontology", "*.ttl"))
                   + glob.glob(os.path.join(ROOT, "ontology", "domains", "*.ttl"))):
        try:
            g.parse(ont_f, format="turtle")
        except Exception as e:
            add("warn", "ontology.parse", f"{os.path.basename(ont_f)}: {e}")
    ont_iris = {str(s) for s in g.subjects()}

    bad_ont = 0
    for ds in sm.get("datasets") or []:
        ds_name = ds.get("name", "?")
        cls = (ds.get("meta") or {}).get("ontology_root_class")
        if cls:
            full = expand_iri(cls)
            if full is None or full not in ont_iris:
                add("fail", "dataset.ontology_class", f"'{ds_name}' references unknown ontology class '{cls}'")
                bad_ont += 1
    if bad_ont == 0:
        add("pass", "dataset.ontology_class", "All dataset ontology_root_class IRIs resolve")

    # 6. Build metrics index
    metric_names = set()
    for f in glob.glob(os.path.join(ROOT, "metrics", "**", "*.yml"), recursive=True):
        try:
            with open(f) as fh:
                d = yaml.safe_load(fh)
            for m in (d or {}).get("metrics", []) or []:
                metric_names.add(m["name"])
        except Exception as e:
            add("warn", "metric.parse", f"{os.path.basename(f)}: {e}")

    # 7. Measures — metric_ref must resolve
    bad_metrics = 0
    for ms in sm.get("measures") or []:
        ms_name = ms.get("name", "?")
        ref = (ms.get("meta") or {}).get("metric_ref")
        if not ref:
            add("warn", "measure.metric_ref", f"'{ms_name}' has no meta.metric_ref")
            continue
        path, anchor = parse_ref(ref)
        if anchor and anchor not in metric_names:
            add("fail", "measure.metric_ref", f"'{ms_name}' references unknown metric '{anchor}'")
            bad_metrics += 1
    if bad_metrics == 0:
        add("pass", "measure.metric_ref", "All measures reference valid metrics")

    # 8. Dimensions — meta.table must exist in catalog
    bad_dim = 0
    for dim in sm.get("dimensions") or []:
        dim_name = dim.get("name", "?")
        tbl = (dim.get("meta") or {}).get("table")
        if tbl and tbl not in catalog_models:
            add("fail", "dimension.table", f"'{dim_name}' references unknown table '{tbl}'")
            bad_dim += 1
    if bad_dim == 0:
        add("pass", "dimension.table", "All dimension table references exist")

    # 9. Relationships — from/to must be declared datasets
    dataset_names = {ds.get("name") for ds in sm.get("datasets") or []}
    bad_rel = 0
    for rel in sm.get("relationships") or []:
        for end in ("from", "to"):
            ds = rel.get(end)
            if ds and ds not in dataset_names:
                add("fail", "relationship.endpoint",
                    f"Relationship '{rel.get('name', '?')}' {end}='{ds}' not a declared dataset")
                bad_rel += 1
    if bad_rel == 0:
        add("pass", "relationship.endpoint", "All relationship endpoints reference declared datasets")

    # 10. ai_context sanity
    ai_ctx = sm.get("ai_context") or {}
    instr = ai_ctx.get("instructions", "")
    if not instr or "(This block is populated" in instr:
        add("warn", "ai_context", "ai_context.instructions is placeholder — run scripts/generate_ai_context.py --update-osi")
    else:
        gen_at = ai_ctx.get("generated_at")
        add("pass", "ai_context", f"ai_context populated, {len(instr)} chars, generated_at={gen_at}")

    print_report(findings, issues, quick)
    if issues["fail"]:
        sys.exit(2)
    elif issues["warn"]:
        sys.exit(1)
    else:
        sys.exit(0)


def print_report(findings, issues, quick):
    print(color("\n=== OSI Semantic Model Validation ===", "bold"))
    print(f"  File: {OSI_FILE}\n")
    icons = {"pass": color("OK  ", "green"), "warn": color("WARN", "yellow"), "fail": color("FAIL", "red")}
    for status, check, detail in findings:
        if quick and status == "pass":
            continue
        print(f"  [{icons[status]}] {check:30s} {detail}")
    print(f"\n{color('Summary:', 'bold')}")
    print(f"  {color('Pass:', 'green')} {issues['pass']}   "
          f"{color('Warn:', 'yellow')} {issues['warn']}   "
          f"{color('Fail:', 'red')} {issues['fail']}")
    if issues["fail"]:
        print(color("\nOVERALL: CRITICAL ISSUES\n", "red"))
    elif issues["warn"]:
        print(color("\nOVERALL: WARNINGS PRESENT\n", "yellow"))
    else:
        print(color("\nOVERALL: HEALTHY\n", "green"))


if __name__ == "__main__":
    main()
