"""
Database tools for the Health MCP Server.

Tools:
  - query_health_db: ad-hoc read-only SQL
  - get_body_composition_trend: weight/fat/muscle time series
  - get_cpap_summary: CPAP therapy compliance and AHI
"""

import sqlite3
import re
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


# Patterns that indicate a write operation
_WRITE_PATTERNS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|ATTACH|DETACH|PRAGMA\s+\w+\s*=)\b",
    re.IGNORECASE,
)

ROW_LIMIT = 500


def query_health_db(sql: str) -> dict:
    """
    Execute a read-only SQL query against health.db.

    Parameters:
        sql: SQL query string. Must be SELECT only.

    Returns:
        {"rows": [...], "row_count": int} or {"error": "message"}
    """
    # Reject write operations at the string level (defense in depth —
    # the connection is already read-only, but this gives a clear error)
    if _WRITE_PATTERNS.search(sql):
        return {
            "error": "Write operations are not allowed. This server is read-only.",
            "rejected_sql": sql,
        }

    try:
        conn = _get_readonly_connection()
        rows = conn.execute(sql).fetchmany(ROW_LIMIT)
        result = [dict(r) for r in rows]
        conn.close()
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_body_composition_trend(days: int = 30) -> dict:
    """
    Get body composition trend over the last N days.

    Parameters:
        days: Number of days to look back (default 30).

    Returns:
        {"rows": [{date, weight_kg, body_fat_pct, visceral_fat,
                    muscle_mass_kg, bmr_kcal}, ...], "row_count": int}
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT date, weight_kg, body_fat_pct, visceral_fat,
                   muscle_mass_kg, bmr_kcal
            FROM body_composition
            WHERE date >= date('now', ? || ' days')
            ORDER BY date
            """,
            (f"-{days}",),
        ).fetchall()
        conn.close()
        result = [dict(r) for r in rows]
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_cpap_summary(days: int = 30) -> dict:
    """
    Get CPAP therapy summary for the last N days.

    Parameters:
        days: Number of days to look back (default 30).

    Returns:
        {"rows": [{date, usage_hours, ahi, sleep_score, compliant}, ...],
         "row_count": int, "compliance_pct": float, "avg_ahi": float}
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT date, usage_hours, ahi, sleep_score,
                   CASE WHEN usage_hours >= 4.0 THEN 1 ELSE 0 END as compliant
            FROM cpap_sessions
            WHERE date >= date('now', ? || ' days')
            ORDER BY date
            """,
            (f"-{days}",),
        ).fetchall()
        conn.close()

        result = [dict(r) for r in rows]

        # Compute summary statistics
        if result:
            compliant_count = sum(1 for r in result if r["compliant"])
            compliance_pct = round(compliant_count / len(result) * 100, 1)
            ahi_values = [r["ahi"] for r in result if r["ahi"] is not None]
            avg_ahi = round(sum(ahi_values) / len(ahi_values), 1) if ahi_values else None
        else:
            compliance_pct = None
            avg_ahi = None

        return {
            "rows": result,
            "row_count": len(result),
            "compliance_pct": compliance_pct,
            "avg_ahi": avg_ahi,
        }
    except Exception as e:
        return {"error": str(e)}


def get_weekly_overview(weeks: int = 4) -> dict:
    """
    Get a cross-domain weekly summary combining steps, stress, sleep,
    floors climbed, and body composition averages.

    Parameters:
        weeks: Number of weeks to look back (default 4).

    Returns:
        {"rows": [{week_ending_date, ...}, ...], "row_count": int}
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT * FROM v_weekly_summary
            ORDER BY week_ending_date DESC
            LIMIT ?
            """,
            (weeks,),
        ).fetchall()
        conn.close()
        result = [dict(r) for r in rows]
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_activity_summary(months: int = 3) -> dict:
    """
    Get monthly activity counts by type for the last N months.

    Parameters:
        months: Number of months to look back (default 3).

    Returns:
        {"rows": [{month, activity_type, count}, ...], "row_count": int}
    """
    try:
        conn = _get_readonly_connection()
        rows = conn.execute(
            """
            SELECT month, activity_type, count
            FROM garmin_activities
            WHERE month >= strftime('%Y-%m', date('now', ? || ' months'))
            ORDER BY month, activity_type
            """,
            (f"-{months}",),
        ).fetchall()
        conn.close()
        result = [dict(r) for r in rows]
        return {"rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": str(e)}


def get_sleep_study_results() -> dict:
    """
    Get all polysomnography / sleep study results.

    Returns data from both sleep_studies and imaging_studies tables
    where relevant, including AHI, SpO2 nadir, sleep architecture,
    and microarousal index.

    Returns:
        {"rows": [{date, study_type, ...}, ...], "row_count": int}
    """
    try:
        conn = _get_readonly_connection()

        # Try sleep_studies table first
        try:
            rows = conn.execute(
                """
                SELECT *
                FROM sleep_studies
                ORDER BY date DESC
                """
            ).fetchall()
            result = [dict(r) for r in rows]
        except sqlite3.OperationalError:
            # Table may not exist — fall back to imaging_studies
            result = []

        # Also check imaging_studies for polysomnography records
        try:
            imaging_rows = conn.execute(
                """
                SELECT date, study_type, description as findings
                FROM imaging_studies
                WHERE LOWER(study_type) LIKE '%polissonografia%'
                   OR LOWER(study_type) LIKE '%polysomnography%'
                   OR LOWER(study_type) LIKE '%sleep%'
                ORDER BY date DESC
                """
            ).fetchall()
            imaging_result = [dict(r) for r in imaging_rows]
        except sqlite3.OperationalError:
            imaging_result = []

        conn.close()

        combined = result + imaging_result
        return {"rows": combined, "row_count": len(combined)}
    except Exception as e:
        return {"error": str(e)}
