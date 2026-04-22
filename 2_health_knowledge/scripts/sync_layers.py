"""
sync_layers.py — Keep the four-layer health knowledge stack in sync.

Replaces the v1 sync_osi_graph.py (which synced graph.json ↔ OSI YAML and is
now obsolete with the v2 architecture). This script:

  1. Regenerates the ai_context block in osi_semantic_model.yaml by calling
     generate_ai_context.py (pulls from ontology + catalog + metrics)
  2. Runs the full health check to confirm cross-references still resolve
  3. Optionally commits the generation timestamp into the OSI YAML

Usage:
    python sync_layers.py                  # dry-run: show what would change
    python sync_layers.py --apply          # regenerate ai_context and write to OSI
    python sync_layers.py --check-only     # run health check but don't regen
    python sync_layers.py --verbose        # show full generator output

Run this whenever the underlying layers change:
  - New ontology class/axiom → updates ai_context automatically
  - New catalog table → surfaces in ai_context domain summary
  - New metric → listed in the generated Tier summaries
  - New citation → cross-checked against referenced PMIDs
"""
import sys
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def run(cmd, capture=True):
    return subprocess.run(cmd, capture_output=capture, text=True, timeout=120)


def main():
    apply = "--apply" in sys.argv
    check_only = "--check-only" in sys.argv
    verbose = "--verbose" in sys.argv

    print("=== sync_layers.py — v2 multi-layer orchestration sync ===\n")

    # Step 1: Generate ai_context (either preview or apply)
    if not check_only:
        print("Step 1: Regenerating ai_context from layers 1-3...")
        gen_args = [sys.executable, os.path.join(SCRIPTS, "generate_ai_context.py")]
        if apply:
            gen_args.append("--update-osi")
            r = run(gen_args)
            if r.returncode == 0:
                print(f"  ✓ ai_context embedded into osi_semantic_model.yaml")
            else:
                print(f"  ✗ ai_context generation failed:\n{r.stderr}")
                sys.exit(1)
        else:
            # Dry run: write to side file
            gen_args += ["--output", os.path.join(ROOT, "ai_context_generated.txt")]
            r = run(gen_args)
            if r.returncode == 0:
                print(f"  ✓ ai_context preview written to ai_context_generated.txt "
                      f"(not applied — use --apply to embed)")
            else:
                print(f"  ✗ ai_context generation failed:\n{r.stderr}")
                sys.exit(1)
        if verbose:
            print(r.stdout)
        print()

    # Step 2: Run the unified health check
    print("Step 2: Running unified health check...")
    r = run([sys.executable, os.path.join(SCRIPTS, "health_check_knowledge.py"),
             "--quick" if not verbose else "--json" if False else "--quick"])
    print(r.stdout)
    if r.returncode == 2:
        print("  ✗ Critical issues in the knowledge layers — investigate above")
        sys.exit(2)
    elif r.returncode == 1:
        print("  ⚠  Warnings present — re-run individual validators for details")
    else:
        print("  ✓ All layers healthy")

    if not apply and not check_only:
        print("\nThis was a DRY-RUN. To apply changes, re-run with --apply.")


if __name__ == "__main__":
    main()
