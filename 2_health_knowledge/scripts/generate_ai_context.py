"""
ai_context generator for OSI v2 semantic model.

Builds the natural-language briefing block for the LLM agent by aggregating
authoritative content from the underlying layers:

  - Layer 1 (ontology/)  → domain summaries, condition definitions, evidence-based
                            mechanistic axioms with PMIDs
  - Layer 2 (catalog/)   → table inventory + grain + freshness rules
  - Layer 3 (metrics/)   → metric inventory grouped by tier with formulas

Output is plain text suitable for embedding inside the OSI YAML's
`semantic_model.ai_context.instructions` field. The generator is deterministic
so re-runs on unchanged inputs produce identical output (good for diffs).

Usage:
    python generate_ai_context.py                    # write to stdout
    python generate_ai_context.py --update-osi       # also rewrite the OSI YAML's ai_context block
    python generate_ai_context.py --output FILE      # write to a specific file
"""
import sys
import os
import glob
import json
import yaml
from datetime import datetime
from collections import defaultdict
from rdflib import Graph, RDFS, RDF, OWL, Namespace, URIRef

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ONT_DIR = os.path.join(ROOT, "ontology")
CAT_DIR = os.path.join(ROOT, "catalog")
MET_DIR = os.path.join(ROOT, "metrics")
EV_DIR  = os.path.join(ROOT, "evidence")
OSI_FILE = os.path.join(ROOT, "osi_semantic_model.yaml")

CRV = Namespace("https://crivelli.health/ontology/core#")

DOMAIN_LABELS = {
    "core": "Core upper ontology",
    "anthropometric": "Anthropometric (body composition)",
    "metabolic": "Metabolic (glucose, insulin, lipids)",
    "endocrine": "Endocrine (thyroid, sex steroids, GH/IGF-1)",
    "sleep": "Sleep (OSA, polysomnography, CPAP)",
    "cardiovascular": "Cardiovascular (CV risk markers, imaging)",
    "renal_hepatic": "Renal & Hepatic (kidney + liver function)",
    "hematologic": "Hematology (CBC, iron, coagulation, vitamins)",
    "musculoskeletal": "Musculoskeletal (sarcopenia, joints, exercise)",
    "bridges": "Cross-domain bridges",
}


# ════════════════════════════════════════════════════════════════
# LOADERS
# ════════════════════════════════════════════════════════════════

def load_full_ontology():
    """Load all .ttl files into a single rdflib Graph."""
    g = Graph()
    g.bind("crv", CRV)
    for f in (glob.glob(os.path.join(ONT_DIR, "*.ttl"))
              + glob.glob(os.path.join(ONT_DIR, "domains", "*.ttl"))):
        g.parse(f, format="turtle")
    return g


def load_catalog():
    """Return list of (file, parsed_yaml) for every catalog file."""
    out = []
    for f in (glob.glob(os.path.join(CAT_DIR, "sources", "*.yml"))
              + glob.glob(os.path.join(CAT_DIR, "tables", "*.yml"))):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                out.append((f, yaml.safe_load(fh)))
        except Exception as e:
            print(f"WARN: catalog parse {f}: {e}", file=sys.stderr)
    return out


def load_metrics():
    """Return list of (file, parsed_yaml) for every metric file."""
    out = []
    for f in glob.glob(os.path.join(MET_DIR, "**", "*.yml"), recursive=True):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                out.append((f, yaml.safe_load(fh)))
        except Exception as e:
            print(f"WARN: metric parse {f}: {e}", file=sys.stderr)
    return out


def load_evidence():
    p = os.path.join(EV_DIR, "citations.json")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


# ════════════════════════════════════════════════════════════════
# RENDERERS
# ════════════════════════════════════════════════════════════════

def render_header():
    return [
        "PATIENT CONTEXT",
        "Eduardo Crivelli, male, age ~51, São Paulo (Brazil). Active goals:",
        "weight loss, cardiometabolic risk reduction, and sarcopenia prevention.",
        "Recently diagnosed with moderate obstructive sleep apnea (AHI 18.1) — CPAP",
        "therapy resumed 2026-03-31. Right and left knee arthroscopic toilette",
        "procedures performed Sep 1, 2025 and Oct 13, 2025 for bilateral",
        "femoropatellar chondropathy.",
        "",
        "PHYSICIAN: Dra. Mariza Matheus Crivelli (CRM 182370 SP) — integrative",
        "medicine and weight management specialist.",
        "",
        "INTERPRETIVE LENS",
        "Apply men-50+ reference frames: optimal testosterone 500-800 ng/dL,",
        "prefer SMI ≥7.0 kg/m² (EWGSOP2 sarcopenia threshold for men), favor",
        "Mediterranean dietary patterns and combined aerobic + resistance training.",
        "Hedge claims when data is missing (no BP measurements, no waist",
        "circumference, no grip strength) — surface those gaps explicitly.",
        "",
    ]


def render_ontology_summary(g):
    """Per-domain class/axiom counts and the strongest mechanistic axioms."""
    out = ["ONTOLOGY (Layer 1) — domain summary"]
    out.append(f"Total: {len(set(g.subjects(RDF.type, OWL.Class)))} classes, "
               f"{len(set(g.subjects(RDF.type, OWL.Axiom)))} mechanistic axioms")
    out.append("")
    # Per-domain counts via prefix match
    domains = defaultdict(int)
    for s in g.subjects(RDF.type, OWL.Class):
        s_str = str(s)
        for dom in DOMAIN_LABELS:
            if dom == "core":
                if s_str.startswith("https://crivelli.health/ontology/core#"):
                    domains[dom] += 1
                    break
            elif dom == "bridges":
                if "bridges#" in s_str:
                    domains[dom] += 1
                    break
            elif f"/{dom}#" in s_str:
                domains[dom] += 1
                break
    for dom, n in sorted(domains.items(), key=lambda x: -x[1]):
        if n > 0:
            out.append(f"  • {DOMAIN_LABELS[dom]}: {n} classes")
    out.append("")

    # Strongest axioms (evidence_level=STRONG, prior_strength >= 0.85)
    out.append("KEY MECHANISTIC RELATIONSHIPS (evidence: STRONG, prior ≥ 0.85)")
    q = """
    PREFIX owl: <http://www.w3.org/2002/07/owl#>
    PREFIX crv: <https://crivelli.health/ontology/core#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT ?src ?prop ?tgt ?pri ?ev ?pmid WHERE {
        ?ax a owl:Axiom ;
            owl:annotatedSource ?src ;
            owl:annotatedProperty ?prop ;
            owl:annotatedTarget ?tgt ;
            crv:hasEvidenceLevel "STRONG" ;
            crv:hasPriorStrength ?pri .
        FILTER (?pri >= 0.85)
        OPTIONAL { ?ax crv:hasEvidence ?ev . ?ev crv:hasPMID ?pmid }
    } ORDER BY DESC(?pri)
    """
    rendered = set()
    for row in g.query(q):
        src = str(row.src).split("#")[-1] or str(row.src).split("/")[-1]
        prop = str(row.prop).split("#")[-1]
        tgt = str(row.tgt).split("#")[-1] or str(row.tgt).split("/")[-1]
        pri = float(row.pri)
        pmid_str = f" [PMID:{row.pmid}]" if row.pmid else ""
        line = f"  • {src} {prop} {tgt} (prior={pri:.2f}){pmid_str}"
        if line not in rendered:
            rendered.add(line)
            out.append(line)
    out.append("")
    return out


def render_catalog_summary(catalog):
    """Inventory of available data: tables, grains, freshness."""
    out = ["DATA CATALOG (Layer 2) — what data is available"]
    sources = []
    models = []
    for f, d in catalog:
        if not d:
            continue
        sources += d.get("sources", []) or []
        models += d.get("models", []) or []
    out.append(f"Total: {len(sources)} raw sources, {len(models)} cleaned tables")
    out.append("")
    out.append("Tables (by domain):")
    by_domain = defaultdict(list)
    for m in models:
        dom = (m.get("meta") or {}).get("ontology_domain", "uncategorized")
        by_domain[dom].append(m["name"])
    for dom in sorted(by_domain):
        out.append(f"  {dom}:")
        for tname in sorted(by_domain[dom]):
            out.append(f"    - {tname}")
    out.append("")
    return out


def render_metrics_summary(metrics):
    """Tier-grouped inventory of metrics with brief descriptions."""
    out = ["METRICS (Layer 3) — what we compute"]
    by_tier = defaultdict(list)
    for f, d in metrics:
        if not d:
            continue
        for m in d.get("metrics", []) or []:
            tier = (m.get("meta") or {}).get("tier", "?")
            by_tier[tier].append(m)
    out.append(f"Total: {sum(len(v) for v in by_tier.values())} metrics "
               f"({len(by_tier.get(1, []))} Tier 1, "
               f"{len(by_tier.get(2, []))} Tier 2, "
               f"{len(by_tier.get(3, []))} Tier 3)")
    out.append("")

    tier_titles = {
        1: "TIER 1 — DESCRIPTIVE (averages, latest values, flags):",
        2: "TIER 2 — COMPOSITE CLINICAL SCORES (NCEP ATP III, EWGSOP2, etc.):",
        3: "TIER 3 — PREDICTIVE (evidence-backed projections):",
    }
    for tier in [2, 3]:  # Tier 2 and 3 named individually; Tier 1 is too long
        if tier not in by_tier:
            continue
        out.append(tier_titles[tier])
        for m in by_tier[tier]:
            label = m.get("label", m["name"])
            cit = (m.get("meta") or {}).get("formula_citation") or {}
            pmid = cit.get("pmid")
            tag = f" [PMID:{pmid}]" if pmid else ""
            out.append(f"  • {m['name']} — {label}{tag}")
        out.append("")

    # For Tier 1, just list unique catalog tables it covers
    if 1 in by_tier:
        out.append("TIER 1 — DESCRIPTIVE METRICS BY DOMAIN:")
        by_table = defaultdict(int)
        for m in by_tier[1]:
            t = (m.get("meta") or {}).get("catalog_table", "uncategorized")
            by_table[t] += 1
        for t in sorted(by_table):
            out.append(f"  • {t}: {by_table[t]} metrics")
        out.append("")
    return out


def render_evidence_summary(citations):
    """Summary of cached PubMed evidence."""
    out = ["EVIDENCE (Layer cross-cutting) — cached PubMed references"]
    if not citations:
        out.append("  (no citations file found)")
        out.append("")
        return out
    items = citations if isinstance(citations, list) else citations.get("citations", [])
    out.append(f"Total cached: {len(items)} citations")
    out.append("")
    return out


def render_query_patterns():
    return [
        "QUERY PATTERNS (suggested agent workflow)",
        "  • For diagnostic questions ('how is my X trending?')",
        "    → use Tier 1 metrics from metrics/tier1_descriptive/",
        "  • For risk questions ('do I have metabolic syndrome?')",
        "    → use Tier 2 composite scores from metrics/tier2_composite/",
        "  • For 'what if' questions ('what AHI at 95 kg?')",
        "    → use Tier 3 predictions; communicate confidence + caveats",
        "  • For mechanism questions ('why does visceral fat affect OSA?')",
        "    → traverse ontology (SPARQL): find axioms linking source → target",
        "  • For evidence questions ('is this claim supported?')",
        "    → look up crv:hasPMID via the axiom's crv:hasEvidence link",
        "",
        "AGENT BEHAVIOR REMINDERS",
        "  • Always declare the data window when reporting trends (e.g. 'over the last 30 days')",
        "  • Surface missing-data flags (BP, waist circumference, grip strength)",
        "  • Use the Tier 3 metric's `confidence` and `caveats` to hedge predictions",
        "  • For evidence-based claims, cite the PMID inline (e.g. '[PMID:38908268]')",
        "  • Never fabricate dose-responses; if no evidence exists, say so",
    ]


# ════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════

def build_context():
    g = load_full_ontology()
    catalog = load_catalog()
    metrics = load_metrics()
    citations = load_evidence()

    lines = []
    lines.append(f"# AUTO-GENERATED by scripts/generate_ai_context.py")
    lines.append(f"# Generated: {datetime.utcnow().isoformat()}Z")
    lines.append(f"# Do not edit manually — re-run the generator to refresh.")
    lines.append("")
    lines.extend(render_header())
    lines.extend(render_ontology_summary(g))
    lines.extend(render_catalog_summary(catalog))
    lines.extend(render_metrics_summary(metrics))
    lines.extend(render_evidence_summary(citations))
    lines.extend(render_query_patterns())
    return "\n".join(lines)


def update_osi_yaml(context_text):
    """Replace the ai_context.instructions block in OSI YAML."""
    if not os.path.exists(OSI_FILE):
        print(f"WARN: OSI file not found at {OSI_FILE}; skipping update", file=sys.stderr)
        return
    with open(OSI_FILE, "r", encoding="utf-8") as f:
        d = yaml.safe_load(f)
    sm = d.setdefault("semantic_model", {})
    ai_ctx = sm.setdefault("ai_context", {})
    ai_ctx["generated_at"] = datetime.utcnow().isoformat() + "Z"
    ai_ctx["generator"] = "scripts/generate_ai_context.py"
    ai_ctx["instructions"] = context_text
    with open(OSI_FILE, "w", encoding="utf-8") as f:
        yaml.safe_dump(d, f, sort_keys=False, allow_unicode=True, width=120)
    print(f"Updated {OSI_FILE}", file=sys.stderr)


def main():
    text = build_context()
    if "--update-osi" in sys.argv:
        update_osi_yaml(text)
    elif "--output" in sys.argv:
        i = sys.argv.index("--output")
        if i + 1 < len(sys.argv):
            path = sys.argv[i + 1]
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"Wrote {path}", file=sys.stderr)
        else:
            print("--output requires a filename", file=sys.stderr)
            sys.exit(1)
    else:
        print(text)


if __name__ == "__main__":
    main()
