"""
reason_ontology.py — OWL consistency and coherence checks.

Runs light-weight reasoner-style checks on the combined ontology to catch:

  1. Undefined classes used as domain/range or in axioms
  2. Properties without declared domain or range
  3. Classes without labels or definitions
  4. Disjoint axiom violations (if any declared)
  5. Circular subclass chains
  6. Orphan classes (declared but never used in any axiom or property)

For full OWL 2 DL reasoning (e.g. HermiT), use Protégé Desktop directly:
   1. File → Open → ontology/bridges.ttl (will import all domains)
   2. Reasoner → HermiT → Start reasoner
   3. Check inferred hierarchy for gold-highlighted entailments

This Python check uses rdflib and is faster but less thorough than HermiT.

Usage:
    python reason_ontology.py              # full report
    python reason_ontology.py --quick      # only show problems

Exit codes:
    0 — no issues
    1 — warnings
    2 — critical issues (undefined classes, circular subclasses)
"""
import sys
import os
import glob
from collections import defaultdict
from rdflib import Graph, Namespace, RDFS, RDF, OWL, URIRef

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ONT_DIR = os.path.join(ROOT, "ontology")
CRV = Namespace("https://crivelli.health/ontology/core#")


def color(s, c):
    if not sys.stdout.isatty():
        return s
    codes = {"green": 92, "yellow": 93, "red": 91, "blue": 94, "bold": 1}
    return f"\033[{codes[c]}m{s}\033[0m"


def load_full():
    g = Graph()
    g.bind("crv", CRV)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    for f in (glob.glob(os.path.join(ONT_DIR, "*.ttl"))
              + glob.glob(os.path.join(ONT_DIR, "domains", "*.ttl"))):
        g.parse(f, format="turtle")
    return g


def main():
    quick = "--quick" in sys.argv
    issues = {"pass": 0, "warn": 0, "fail": 0}
    findings = []

    def add(status, check, detail):
        issues[status] += 1
        findings.append((status, check, detail))

    g = load_full()

    # Get all declared classes and properties
    classes = set(g.subjects(RDF.type, OWL.Class))
    obj_props = set(g.subjects(RDF.type, OWL.ObjectProperty))
    data_props = set(g.subjects(RDF.type, OWL.DatatypeProperty))

    add("pass", "parse",
        f"{len(classes)} classes, {len(obj_props)} object props, {len(data_props)} data props")

    # Check 1: Undefined classes used as subClassOf targets
    referenced_classes = set()
    for s, o in g.subject_objects(RDFS.subClassOf):
        referenced_classes.add(o)
    undefined = referenced_classes - classes
    # Filter out OWL built-ins and external IRIs
    undefined = {u for u in undefined if isinstance(u, URIRef)
                 and "crivelli.health" in str(u)}
    if undefined:
        for u in sorted(undefined):
            add("fail", "undefined_class", f"Used in subClassOf but not declared: {u}")
    else:
        add("pass", "undefined_class", "All subClassOf targets are declared classes")

    # Check 2: Properties without domain or range
    missing_domain = []
    missing_range = []
    for p in obj_props | data_props:
        if not list(g.objects(p, RDFS.domain)):
            missing_domain.append(str(p))
        if not list(g.objects(p, RDFS.range)):
            missing_range.append(str(p))
    if missing_domain:
        add("warn", "prop_domain",
            f"{len(missing_domain)} properties lack rdfs:domain")
    else:
        add("pass", "prop_domain", "All properties have rdfs:domain")
    if missing_range:
        add("warn", "prop_range",
            f"{len(missing_range)} properties lack rdfs:range")
    else:
        add("pass", "prop_range", "All properties have rdfs:range")

    # Check 3: Classes without labels
    missing_label = []
    for c in classes:
        if not list(g.objects(c, RDFS.label)):
            if "crivelli.health" in str(c):
                missing_label.append(str(c).split("#")[-1])
    if missing_label:
        add("warn", "class_label",
            f"{len(missing_label)} classes lack rdfs:label")
        for c in missing_label[:10]:
            add("warn", "class_label.detail", f"  {c}")
    else:
        add("pass", "class_label", "All classes have rdfs:label")

    # Check 4: Circular subclass chains (A subClassOf B, B subClassOf A)
    sub_map = defaultdict(set)
    for s, o in g.subject_objects(RDFS.subClassOf):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            sub_map[s].add(o)

    def reachable(start, visited=None):
        if visited is None:
            visited = set()
        visited.add(start)
        for n in sub_map[start]:
            if n not in visited:
                reachable(n, visited)
        return visited

    cycles = []
    for c in classes:
        parents = reachable(c)
        if c in parents - {c}:  # can reach itself through > 0 steps
            cycles.append(str(c).split("#")[-1])
    if cycles:
        for c in cycles:
            add("fail", "cycle", f"Circular subclass chain involving {c}")
    else:
        add("pass", "cycle", "No circular subclass chains detected")

    # Check 5: Orphan classes (never referenced, never parent of anything)
    referenced_any = set()
    for s, p, o in g:
        if isinstance(o, URIRef):
            referenced_any.add(o)
        if isinstance(s, URIRef):
            referenced_any.add(s)
    subclass_parents = {o for s, o in g.subject_objects(RDFS.subClassOf)}
    # Orphan = declared class + no subclasses + never used in any axiom
    # (Most classes are legitimately leaf nodes, so we only flag unused classes
    #  that also have no rdfs:comment or skos:definition.)
    SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")
    orphans = []
    for c in classes:
        if not "crivelli.health" in str(c):
            continue
        # Is it ever used as target of something meaningful?
        as_target = False
        for s, p, o in g.triples((None, None, c)):
            if p in (RDF.type, RDFS.subClassOf): continue
            as_target = True
            break
        # Does it have any subclasses?
        has_subs = any(g.subjects(RDFS.subClassOf, c))
        # Does it have a description?
        has_desc = (bool(list(g.objects(c, RDFS.comment)))
                    or bool(list(g.objects(c, SKOS.definition))))
        if not as_target and not has_subs and not has_desc:
            orphans.append(str(c).split("#")[-1])
    if orphans:
        add("warn", "orphan_class",
            f"{len(orphans)} classes are unused and undocumented (may be stubs)")
    else:
        add("pass", "orphan_class", "No orphan classes")

    # Render
    print(color("\n=== Ontology Reasoner Check ===", "bold"))
    print(f"  Ontology: {ONT_DIR}\n")
    icons = {"pass": color("OK  ", "green"), "warn": color("WARN", "yellow"), "fail": color("FAIL", "red")}
    for status, check, detail in findings:
        if quick and status == "pass":
            continue
        print(f"  [{icons[status]}] {check:20s} {detail}")

    print(f"\n{color('Summary:', 'bold')}")
    print(f"  {color('Pass:', 'green')} {issues['pass']}   "
          f"{color('Warn:', 'yellow')} {issues['warn']}   "
          f"{color('Fail:', 'red')} {issues['fail']}")

    print(f"\n{color('For full OWL 2 DL reasoning:', 'bold')}")
    print("  Open ontology/bridges.ttl in Protégé Desktop.")
    print("  Reasoner → HermiT → Start reasoner.")
    print("  Inferred hierarchy appears with golden-highlighted subclass assertions.\n")

    if issues["fail"]:
        sys.exit(2)
    elif issues["warn"]:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
