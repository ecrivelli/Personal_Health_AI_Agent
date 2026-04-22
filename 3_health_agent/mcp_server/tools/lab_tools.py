"""
Lab result tools for the Health MCP Server.

Tools:
  - get_latest_labs: latest biomarker values with deltas
  - get_flagged_labs: all out-of-range results
"""

import sqlite3
import os
from typing import Optional


def _db_path() -> str:
    """Resolve path to health.db relative to project root."""
    mcp_server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(os.path.dirname(mcp_server_dir))
    return os.path.join(project_root, "1_health_data", "database", "health.db")


def _get_readonly_connection() -> sqlite3.Connection:
    """Open a read-only connection to health.db."""
    db = _db_path()
    if not os.path.exists(db):
        raise FileNotFoundError(f"Database not found at {db}")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_latest_labs(category: Optional[str] = None) -> dict:
    """
    Get the latest value for each biomarker, with previous value and delta.

    Uses the v_latest_labs view which computes deltas automatically.

    Parameters:
        category: Optional filter (e.g., "hormones", "lipids", "metabolic").
                  If None, returns all categories.

    Returns:
        {"rows": [{biomarker, value, unit, reference_range, flag, category,
                    latest_date, previous_value, previous_date}, ...],
         "row_count": int}
    """
    try:
        conn = _get_readonly_connection()
        if category:
            rows = conn.execute(
                "SELECT * FROM v_latest_labs WHERE category = ? ORDER BY biomarker",
                (category,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM v_latest_labs ORDER BY category, biomarker"
            ).fetchall()
        conn.close()
        result = [dict(r) for r in rows]
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_flagged_labs() -> dict:
    """
    Get all lab results where the value is out of reference range.

    Returns results flagged as 'high', 'low', or 'below_detection',
    ordered by date descending then by category.

    Returns:
        {"rows": [{date, biomarker, value, unit, reference_range, flag,
                    category}, ...], "row_count": int}
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT date, biomarker, value, unit, reference_range, flag, category
            FROM lab_results
            WHERE flag IN ('high', 'low', 'below_detection')
            ORDER BY date DESC, category
            """
        ).fetchall()
        conn.close()
        result = [dict(r) for r in rows]
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_biomarker_history(biomarker_name: str) -> dict:
    """
    Get the full history for a specific biomarker across all test dates.

    Parameters:
        biomarker_name: Exact biomarker name as stored in the database
                        (Portuguese, e.g., "Testosterona Total", "Glicose",
                        "Colesterol Total").

    Returns:
        {"biomarker": str, "rows": [{date, value, unit, flag}, ...],
         "row_count": int, "min": float, "max": float}
        or {"error": "message"} if no records found.
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT date, value, unit, flag
            FROM lab_results
            WHERE biomarker = ?
            ORDER BY date
            """,
            (biomarker_name,),
        ).fetchall()
        conn.close()

        result = [dict(r) for r in rows]

        if not result:
            conn = _get_readonly_connection()
            all_names = conn.execute(
                "SELECT DISTINCT biomarker FROM lab_results ORDER BY biomarker"
            ).fetchall()
            conn.close()
            suggestions = [
                r["biomarker"]
                for r in all_names
                if biomarker_name.lower() in r["biomarker"].lower()
            ]
            return {
                "error": f"No records found for biomarker '{biomarker_name}'.",
                "similar_biomarkers": suggestions[:10],
            }

        values = [r["value"] for r in result if r["value"] is not None]
        return {
            "biomarker": biomarker_name,
            "rows": result,
            "row_count": len(result),
            "min": min(values) if values else None,
            "max": max(values) if values else None,
        }
    except Exception as e:
        return {"error": str(e)}
