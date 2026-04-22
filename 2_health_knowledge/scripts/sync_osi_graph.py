#!/usr/bin/env python3
"""
sync_osi_graph.py — DEPRECATED.

This v1 script synced the old knowledge_graph/graph.json with the v1 OSI YAML
via sentinel-marked autogen regions. With the v2 architecture (see
docs/architecture_v2.md), the semantic layer is now built on top of:

  ontology/   → OWL Turtle (Layer 1)
  catalog/    → dbt-style YAML (Layer 2)
  metrics/    → MetricFlow YAML (Layer 3)
  osi_semantic_model.yaml → thin orchestration spec (Layer 4)

The graph.json → OSI sync is replaced by scripts/sync_layers.py, which
regenerates the ai_context block from layers 1-3 (ontology + catalog + metrics)
and runs the unified health check.

The v1 graph.json and correlations.json remain in knowledge_graph/ as read-only
historical references. They are no longer the source of truth.

Use instead:
    python scripts/sync_layers.py              # dry-run
    python scripts/sync_layers.py --apply      # regenerate ai_context + validate

Or the individual tools:
    python scripts/generate_ai_context.py --update-osi
    python scripts/validate_osi.py
    python scripts/health_check_knowledge.py
"""
import sys
import os

BANNER = r"""
╔══════════════════════════════════════════════════════════════════╗
║  sync_osi_graph.py is DEPRECATED (retired in architecture v2)   ║
║                                                                  ║
║  This script synced the v1 knowledge_graph/graph.json with the  ║
║  legacy OSI YAML. The v2 architecture replaces that pattern     ║
║  with a four-layer stack (ontology / catalog / metrics / OSI).  ║
║                                                                  ║
║  Use:  python scripts/sync_layers.py --apply                    ║
║                                                                  ║
║  See docs/architecture_v2.md for the full migration rationale.  ║
╚══════════════════════════════════════════════════════════════════╝
"""


def main():
    print(BANNER)
    if "--i-know-what-im-doing" in sys.argv:
        print("Legacy mode requested — would attempt v1 sync, but the v1 autogen regions")
        print("no longer exist in the v2 OSI YAML. This will produce no-op output.")
        print("If you need to reconstruct v1 behavior, restore from archive/osi_semantic_model_v1.yaml.")
    sys.exit(0)


if __name__ == "__main__":
    main()
