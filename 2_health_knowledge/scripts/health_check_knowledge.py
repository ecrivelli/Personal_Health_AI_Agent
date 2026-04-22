"""
Unified health check for the 2_health_knowledge module.

Runs all four layer validators + the evidence audit in sequence and emits
a consolidated status. Analogous to 1_health_data/scripts/health_check.py.

Layers checked:
  1. Ontology      — parses all .ttl, counts classes/properties/axioms
  2. Data Catalog  — validate_catalog.py cross-checks vs DB and ontology
  3. Metrics       — validate_metrics.py cross-checks vs catalog and ontology
  4. OSI Semantic  — validate_osi.py cross-checks vs layers 1-3
  5. Evidence      — evidence_audit.py for PMID coverage

Usage:
    python health_check_knowledge.py              # full report
    python health_check_knowledge.py --quick      # only show problems
    python health_check_knowledge.py --json       # machine-readable

Exit codes:
    0 — all layers healthy
    1 — warnings present
    2 — errors present
"""
import sys
import os
import subprocess
import glob
import json
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def color(s, c):
    if not sys.stdout.isatty():
        return s
    codes = {"green": 92, "yellow": 93, "red": 91, "blue": 94, "bold": 1}
    return f"\033[{codes[c]}m{s}\033[0m"


def run_check(label, script, args=None):
    """Run a sub-validator; return (exit_code, summary_text)."""
    cmd = [sys.executable, os.path.join(SCRIPTS, script)]
    if args:
        cmd += args
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr
    except Exception as e:
        return 2, f"ERROR invoking {script}: {e}"


def quick_ontology_stats():
    """Quick parse+count check on ontology files."""
    try:
        from rdflib import Graph, OWL, RDF
    except ImportError:
        return None, "rdflib not installed"

    g = Graph()
    errors = []
    for f in (glob.glob(os.path.join(ROOT, "ontology", "*.ttl"))
              + glob.glob(os.path.join(ROOT, "ontology", "domains", "*.ttl"))):
        try:
            g.parse(f, format="turtle")
        except Exception as e:
            errors.append(f"{os.path.basename(f)}: {e}")

    stats = {
        "triples": len(g),
        "classes": len(set(g.subjects(RDF.type, OWL.Class))),
        "object_props": len(set(g.subjects(RDF.type, OWL.ObjectProperty))),
        "data_props": len(set(g.subjects(RDF.type, OWL.DatatypeProperty))),
        "axioms": len(set(g.subjects(RDF.type, OWL.Axiom))),
    }
    return stats, errors


def main():
    quick = "--quick" in sys.argv
    as_json = "--json" in sys.argv

    print(color("\n╔══════════════════════════════════════════════════╗", "bold"))
    print(color("║  Knowledge Layer Health Check (Module 2)        ║", "bold"))
    print(color("╚══════════════════════════════════════════════════╝", "bold"))
    print(f"\n  Module root: {ROOT}\n")

    results = []

    # 1. Ontology quick check
    stats, errors = quick_ontology_stats()
    if stats:
        if errors:
            status = "fail"
            summary = f"{len(errors)} parse errors"
        else:
            status = "pass"
            summary = (f"{stats['triples']} triples, {stats['classes']} classes, "
                       f"{stats['object_props']} object properties, "
                       f"{stats['data_props']} data properties, "
                       f"{stats['axioms']} axioms")
        results.append(("Layer 1 — Ontology", status, summary))
        if errors:
            for e in errors:
                print(f"  {color('FAIL', 'red')} {e}")
    else:
        results.append(("Layer 1 — Ontology", "warn", errors or "skipped"))

    # 2. Catalog validator
    code, out = run_check("Catalog", "validate_catalog.py", ["--quick"])
    status = ["pass", "warn", "fail"][min(code, 2)]
    # pull summary line
    summary_line = ""
    for line in out.splitlines()[::-1]:
        if "Pass:" in line and "Warn:" in line:
            summary_line = line.strip()
            break
    results.append(("Layer 2 — Catalog", status, summary_line or "ran"))

    # 3. Metrics validator
    code, out = run_check("Metrics", "validate_metrics.py", ["--quick"])
    status = ["pass", "warn", "fail"][min(code, 2)]
    summary_line = ""
    for line in out.splitlines()[::-1]:
        if "Pass:" in line and "Warn:" in line:
            summary_line = line.strip()
            break
    results.append(("Layer 3 — Metrics", status, summary_line or "ran"))

    # 4. OSI validator
    code, out = run_check("OSI", "validate_osi.py", ["--quick"])
    status = ["pass", "warn", "fail"][min(code, 2)]
    summary_line = ""
    for line in out.splitlines()[::-1]:
        if "Pass:" in line and "Warn:" in line:
            summary_line = line.strip()
            break
    results.append(("Layer 4 — OSI Semantic", status, summary_line or "ran"))

    # 5. Evidence audit
    code, out = run_check("Evidence", "evidence_audit.py", ["--quick"])
    status = ["pass", "warn", "fail"][min(code, 2)]
    summary_line = ""
    for line in out.splitlines():
        if "Critical gaps:" in line or "Evidence coverage is complete" in line or "evidence gaps to close" in line:
            summary_line = line.strip()
            break
    results.append(("Layer 5 — Evidence", status, summary_line or "ran"))

    # Render
    if as_json:
        print(json.dumps([{"layer": l, "status": s, "summary": su} for l, s, su in results], indent=2))
        total_fail = sum(1 for _, s, _ in results if s == "fail")
        total_warn = sum(1 for _, s, _ in results if s == "warn")
        sys.exit(2 if total_fail else 1 if total_warn else 0)

    print(color("\n━━ Layer Status ━━", "bold"))
    icons = {"pass": color("OK  ", "green"), "warn": color("WARN", "yellow"), "fail": color("FAIL", "red")}
    for layer, status, summary in results:
        print(f"  [{icons[status]}] {layer:30s} {summary}")

    total_fail = sum(1 for _, s, _ in results if s == "fail")
    total_warn = sum(1 for _, s, _ in results if s == "warn")

    print(f"\n{color('Overall:', 'bold')}")
    if total_fail == 0 and total_warn == 0:
        print(color(f"  All 5 layers HEALTHY\n", "green"))
        sys.exit(0)
    elif total_fail == 0:
        print(color(f"  {total_warn} layer(s) with warnings\n", "yellow"))
        print("  Run individual validators for details:")
        print("    python scripts/validate_catalog.py --quick")
        print("    python scripts/validate_metrics.py --quick")
        print("    python scripts/validate_osi.py --quick")
        print("    python scripts/evidence_audit.py --quick")
        print()
        sys.exit(1)
    else:
        print(color(f"  {total_fail} layer(s) with CRITICAL issues, {total_warn} with warnings\n", "red"))
        sys.exit(2)


if __name__ == "__main__":
    main()
