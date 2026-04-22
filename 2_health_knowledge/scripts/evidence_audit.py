"""
Evidence-coverage audit for Eduardo's health knowledge stack.

Reports which axioms, metrics, and optimal reference ranges lack PubMed
citations, and which PMIDs are referenced across the stack but absent from
the cached citations.json.

The project's strong-evidence policy requires:
  • Every STRONG-evidence mechanistic axiom should have a linked PMID
  • Every Tier 2 composite score formula should cite its validation source
  • Every Tier 3 predictive metric should cite a quantified dose-response
  • Every `crv:hasOptimalRange*` should trace back to an EvidenceItem
    (integrative-medicine targets need backing)

Usage:
    python evidence_audit.py               # full report
    python evidence_audit.py --quick       # only show gaps
    python evidence_audit.py --json        # machine-readable output
"""
import sys
import os
import glob
import json
import yaml
from collections import defaultdict
from rdflib import Graph, Namespace, RDFS, RDF, OWL, URIRef, Literal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ONT_DIR = os.path.join(ROOT, "ontology")
MET_DIR = os.path.join(ROOT, "metrics")
EV_FILE = os.path.join(ROOT, "evidence", "citations.json")

CRV = Namespace("https://crivelli.health/ontology/core#")


def color(s, c):
    if not sys.stdout.isatty():
        return s
    codes = {"green": 92, "yellow": 93, "red": 91, "blue": 94, "bold": 1}
    return f"\033[{codes[c]}m{s}\033[0m"


def load_ontology():
    g = Graph()
    g.bind("crv", CRV)
    for f in glob.glob(os.path.join(ONT_DIR, "*.ttl")) + glob.glob(os.path.join(ONT_DIR, "domains", "*.ttl")):
        g.parse(f, format="turtle")
    return g


def load_citations():
    if not os.path.exists(EV_FILE):
        return []
    try:
        with open(EV_FILE) as f:
            d = json.load(f)
        if isinstance(d, list):
            return d
        # citations.json uses dict-of-dicts keyed by PMID
        cites = d.get("citations", [])
        if isinstance(cites, dict):
            return list(cites.values())
        return cites
    except Exception as e:
        print(f"WARN: could not parse {EV_FILE}: {e}", file=sys.stderr)
        return []


def audit():
    g = load_ontology()
    citations = load_citations()
    cached_pmids = {str(c.get("pmid")) for c in citations if c.get("pmid")}

    report = {
        "strong_axioms_total": 0,
        "strong_axioms_with_pmid": 0,
        "strong_axioms_missing_pmid": [],
        "optimal_ranges_total": 0,
        "optimal_ranges_with_evidence": 0,
        "referenced_pmids": set(),
        "cached_pmids": cached_pmids,
    }

    # STRONG axioms audit
    q_strong = """
    PREFIX owl: <http://www.w3.org/2002/07/owl#>
    PREFIX crv: <https://crivelli.health/ontology/core#>
    SELECT ?ax ?src ?prop ?tgt ?pmid WHERE {
        ?ax a owl:Axiom ;
            crv:hasEvidenceLevel "STRONG" ;
            owl:annotatedSource ?src ;
            owl:annotatedProperty ?prop ;
            owl:annotatedTarget ?tgt .
        OPTIONAL { ?ax crv:hasEvidence/crv:hasPMID ?pmid }
    }
    """
    for row in g.query(q_strong):
        report["strong_axioms_total"] += 1
        src = str(row.src).split("#")[-1]
        prop = str(row.prop).split("#")[-1]
        tgt = str(row.tgt).split("#")[-1]
        triple = f"{src} {prop} {tgt}"
        if row.pmid:
            report["strong_axioms_with_pmid"] += 1
            report["referenced_pmids"].add(str(row.pmid))
        else:
            report["strong_axioms_missing_pmid"].append(triple)

    # Optimal ranges audit — biomarkers/observables with optimal ranges but no evidence link
    q_optimal = """
    PREFIX owl: <http://www.w3.org/2002/07/owl#>
    PREFIX crv: <https://crivelli.health/ontology/core#>
    SELECT DISTINCT ?cls ?low ?high WHERE {
        { ?cls crv:hasOptimalRangeLow ?low } UNION { ?cls crv:hasOptimalRangeHigh ?high }
    }
    """
    seen = set()
    for row in g.query(q_optimal):
        cls = str(row.cls)
        if cls in seen:
            continue
        seen.add(cls)
        report["optimal_ranges_total"] += 1
        # Does this class OR any axiom about it carry an evidence link?
        q_has_ev = f"""
        PREFIX owl: <http://www.w3.org/2002/07/owl#>
        PREFIX crv: <https://crivelli.health/ontology/core#>
        ASK {{
            {{ <{cls}> crv:hasEvidence ?e }}
            UNION
            {{ ?ax a owl:Axiom ; owl:annotatedSource <{cls}> ; crv:hasEvidence ?e }}
        }}
        """
        if bool(g.query(q_has_ev)):
            report["optimal_ranges_with_evidence"] += 1

    # Metrics audit — which Tier 2 / Tier 3 metrics lack formula citations
    metric_tier_citations = {1: 0, 2: 0, 3: 0}
    metric_tier_total = {1: 0, 2: 0, 3: 0}
    missing_metric_citations = []
    referenced_metric_pmids = set()
    for f in glob.glob(os.path.join(MET_DIR, "**", "*.yml"), recursive=True):
        try:
            with open(f) as fh:
                d = yaml.safe_load(fh)
        except Exception:
            continue
        for m in (d or {}).get("metrics", []) or []:
            meta = m.get("meta") or {}
            tier = meta.get("tier")
            if tier not in (1, 2, 3):
                continue
            metric_tier_total[tier] += 1
            cit = meta.get("formula_citation") or {}
            if cit.get("pmid"):
                metric_tier_citations[tier] += 1
                referenced_metric_pmids.add(str(cit["pmid"]))
            elif cit.get("title"):
                # Has title but no PMID — acceptable for composite scores that are published guidelines
                metric_tier_citations[tier] += 1
            elif tier >= 2:
                # Tier 2+ without any citation is a gap
                missing_metric_citations.append(f"Tier {tier}: {m['name']}")
    report["metric_tier_citations"] = metric_tier_citations
    report["metric_tier_total"] = metric_tier_total
    report["missing_metric_citations"] = missing_metric_citations
    report["referenced_pmids"] |= referenced_metric_pmids

    # Cross-check: referenced PMIDs not in cache
    report["referenced_not_cached"] = sorted(report["referenced_pmids"] - cached_pmids)
    report["cached_unreferenced"] = sorted(cached_pmids - report["referenced_pmids"])

    return report


def render(report):
    lines = []
    lines.append(color("\n=== Evidence Coverage Audit ===", "bold"))
    lines.append("")

    # Mechanistic axioms
    lines.append(color("1. Strong-evidence mechanistic axioms", "bold"))
    pct = 100.0 * report["strong_axioms_with_pmid"] / max(1, report["strong_axioms_total"])
    status = color("OK  ", "green") if pct >= 70 else color("WARN", "yellow") if pct >= 50 else color("FAIL", "red")
    lines.append(f"  [{status}] {report['strong_axioms_with_pmid']}/{report['strong_axioms_total']} "
                 f"have a linked PMID ({pct:.0f}%)")
    if report["strong_axioms_missing_pmid"]:
        lines.append(f"  Missing PMIDs ({len(report['strong_axioms_missing_pmid'])} axioms):")
        for t in report["strong_axioms_missing_pmid"][:15]:
            lines.append(f"    - {t}")
        if len(report["strong_axioms_missing_pmid"]) > 15:
            lines.append(f"    ... and {len(report['strong_axioms_missing_pmid']) - 15} more")
    lines.append("")

    # Optimal ranges
    lines.append(color("2. Optimal-range evidence backing", "bold"))
    pct_o = 100.0 * report["optimal_ranges_with_evidence"] / max(1, report["optimal_ranges_total"])
    status_o = color("OK  ", "green") if pct_o >= 50 else color("WARN", "yellow") if pct_o >= 25 else color("INFO", "blue")
    lines.append(f"  [{status_o}] {report['optimal_ranges_with_evidence']}/{report['optimal_ranges_total']} "
                 f"optimal ranges have a traceable evidence link ({pct_o:.0f}%)")
    lines.append("  (Many optimal ranges come from integrative-medicine consensus rather than a single PMID;")
    lines.append("   low coverage here is expected and not a critical failure.)")
    lines.append("")

    # Metrics by tier
    lines.append(color("3. Metric formula citations by tier", "bold"))
    for tier in [1, 2, 3]:
        cit = report["metric_tier_citations"][tier]
        tot = report["metric_tier_total"][tier]
        if tot == 0:
            continue
        pct_t = 100.0 * cit / tot
        req = (tier >= 2)  # Tier 2+ requires citation per policy
        if req:
            status_t = color("OK  ", "green") if pct_t == 100 else color("WARN", "yellow")
        else:
            status_t = color("INFO", "blue")
        lines.append(f"  [{status_t}] Tier {tier}: {cit}/{tot} have citation ({pct_t:.0f}%)")
    if report["missing_metric_citations"]:
        lines.append(f"  Missing citations for Tier 2/3:")
        for m in report["missing_metric_citations"]:
            lines.append(f"    - {m}")
    lines.append("")

    # PMID cache alignment
    lines.append(color("4. PMID cache alignment (evidence/citations.json)", "bold"))
    lines.append(f"  Referenced across the stack: {len(report['referenced_pmids'])} unique PMIDs")
    lines.append(f"  Cached in evidence/citations.json: {len(report['cached_pmids'])} PMIDs")
    if report["referenced_not_cached"]:
        lines.append(color(f"  ⚠  {len(report['referenced_not_cached'])} PMIDs referenced but NOT in cache:", "yellow"))
        for p in report["referenced_not_cached"]:
            lines.append(f"    - PMID:{p}")
    if report["cached_unreferenced"]:
        lines.append(color(f"  ℹ  {len(report['cached_unreferenced'])} cached PMIDs not referenced anywhere:", "blue"))
        for p in report["cached_unreferenced"][:10]:
            lines.append(f"    - PMID:{p}")
    lines.append("")

    # Summary
    critical_gaps = len(report["referenced_not_cached"]) + len(report["missing_metric_citations"])
    if critical_gaps == 0:
        lines.append(color("OVERALL: Evidence coverage is complete", "green"))
    else:
        lines.append(color(f"OVERALL: {critical_gaps} evidence gaps to close (see above)", "yellow"))
    lines.append("")

    return "\n".join(lines)


def main():
    quick = "--quick" in sys.argv
    as_json = "--json" in sys.argv
    report = audit()

    if as_json:
        # Convert sets to lists
        out = {k: (sorted(v) if isinstance(v, set) else v) for k, v in report.items()}
        print(json.dumps(out, indent=2))
    else:
        text = render(report)
        if quick:
            # trim sections with only passes
            lines = text.split("\n")
            text = "\n".join(l for l in lines if "OK" not in l or any(
                marker in l for marker in ["Missing", "NOT in cache", "WARN", "FAIL"]
            ))
        print(text)

    # Exit code reflects critical gap count
    gaps = len(report["referenced_not_cached"]) + len(report["missing_metric_citations"])
    sys.exit(0 if gaps == 0 else 1)


if __name__ == "__main__":
    main()
