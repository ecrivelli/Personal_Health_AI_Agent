"""
Tool: get_patient_context

Reads the OSI semantic model's ai_context block — a comprehensive clinical
briefing including goals, active diagnoses, physiological relationships,
empirical correlations, and reference ranges.

Call this first in any new conversation.
"""

import yaml
import os


def _osi_path() -> str:
    """Resolve path to osi_semantic_model.yaml relative to project root."""
    mcp_server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(os.path.dirname(mcp_server_dir))
    return os.path.join(project_root, "2_health_knowledge", "osi_semantic_model.yaml")


def get_patient_context() -> dict:
    """
    Return the ai_context block from the OSI semantic model.

    If the ai_context block hasn't been generated yet (placeholder text),
    falls back to returning the model's top-level description and metadata.
    """
    osi_path = _osi_path()

    if not os.path.exists(osi_path):
        return {"error": f"OSI semantic model not found at {osi_path}"}

    with open(osi_path, "r", encoding="utf-8") as f:
        model = yaml.safe_load(f)

    semantic_model = model.get("semantic_model", {})
    ai_context = semantic_model.get("ai_context", {})

    instructions = ai_context.get("instructions", "")
    is_placeholder = instructions and "populated by the generator" in instructions

    if is_placeholder or not instructions:
        # ai_context not yet generated — return a useful fallback
        return {
            "status": "ai_context_not_generated",
            "note": "Run: python 2_health_knowledge/scripts/generate_ai_context.py --update-osi",
            "model_name": semantic_model.get("name"),
            "model_version": semantic_model.get("version"),
            "description": semantic_model.get("description"),
            "generated_at": ai_context.get("generated_at"),
        }

    return {
        "status": "ok",
        "generated_at": ai_context.get("generated_at"),
        "instructions": instructions,
    }
