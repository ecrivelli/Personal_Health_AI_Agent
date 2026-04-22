"""
Query helpers for Eduardo's Health Database.
Usage: These functions can be imported or run standalone.
"""
import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'health.db')

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ============================================================
# BODY COMPOSITION QUERIES
# ============================================================

def weight_trend(days=30):
    """Get weight trend over the last N days."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, weight_kg, body_fat_pct, visceral_fat, muscle_mass_kg, bmr_kcal
        FROM body_composition
        WHERE date >= date('now', ? || ' days')
        ORDER BY date
    """, (f'-{days}',)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def body_composition_summary():
    """Get latest vs earliest measurements for overall change."""
    conn = get_connection()
    latest = conn.execute("SELECT * FROM body_composition ORDER BY date DESC LIMIT 1").fetchone()
    earliest = conn.execute("SELECT * FROM body_composition ORDER BY date ASC LIMIT 1").fetchone()
    conn.close()

    changes = {}
    for key in ['weight_kg', 'body_fat_pct', 'visceral_fat', 'muscle_mass_kg', 'bmr_kcal']:
        if latest[key] and earliest[key]:
            changes[key] = {
                'earliest': earliest[key],
                'latest': latest[key],
                'change': round(latest[key] - earliest[key], 2),
                'earliest_date': earliest['date'],
                'latest_date': latest['date']
            }
    return changes

def monthly_averages():
    """Get monthly average body composition metrics."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT strftime('%Y-%m', date) as month,
               ROUND(AVG(weight_kg), 1) as avg_weight,
               ROUND(AVG(body_fat_pct), 1) as avg_body_fat,
               ROUND(AVG(visceral_fat), 1) as avg_visceral_fat,
               ROUND(AVG(muscle_mass_kg), 1) as avg_muscle_mass,
               ROUND(AVG(bmr_kcal), 0) as avg_bmr,
               COUNT(*) as measurements
        FROM body_composition
        GROUP BY month
        ORDER BY month
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ============================================================
# LAB RESULT QUERIES
# ============================================================

def flagged_labs():
    """Get all out-of-range lab results."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, biomarker, value, unit, reference_range, flag, category
        FROM lab_results
        WHERE flag IN ('high', 'low', 'below_detection')
        ORDER BY date DESC, category
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def biomarker_history(biomarker_name):
    """Get full history for a specific biomarker."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, value, unit, flag
        FROM lab_results
        WHERE biomarker = ?
        ORDER BY date
    """, (biomarker_name,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def latest_labs_by_category(category=None):
    """Get latest lab results, optionally filtered by category."""
    conn = get_connection()
    if category:
        rows = conn.execute("""
            SELECT * FROM v_latest_labs WHERE category = ? ORDER BY biomarker
        """, (category,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM v_latest_labs ORDER BY category, biomarker").fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ============================================================
# ACTIVITY QUERIES
# ============================================================

def activity_summary(months=3):
    """Get activity summary for the last N months."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT month, activity_type, count
        FROM garmin_activities
        WHERE month >= strftime('%Y-%m', date('now', ? || ' months'))
        ORDER BY month, activity_type
    """, (f'-{months}',)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def weekly_overview(weeks=4):
    """Get weekly overview combining steps, stress, sleep, and body comp."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM v_weekly_summary
        ORDER BY week_ending_date DESC
        LIMIT ?
    """, (weeks,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ============================================================
# CPAP THERAPY QUERIES
# ============================================================

def cpap_summary(days=30):
    """Get CPAP therapy summary for the last N days."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, usage_hours, ahi, sleep_score,
               CASE WHEN usage_hours >= 4.0 THEN 1 ELSE 0 END as compliant
        FROM cpap_sessions
        WHERE date >= date('now', ? || ' days')
        ORDER BY date
    """, (f'-{days}',)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def cpap_weekly():
    """Get CPAP weekly compliance summary."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM v_cpap_weekly").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def imaging_timeline():
    """Get all imaging studies with findings summary."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM v_imaging_timeline").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def clinical_timeline():
    """Get all clinical observations ordered by date."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, type, description, active
        FROM clinical_observations
        ORDER BY date
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ============================================================
# CROSS-DOMAIN ANALYSIS
# ============================================================

def correlations():
    """Load computed correlations."""
    corr_path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                              'knowledge_graph', 'correlations.json')
    with open(corr_path) as f:
        return json.load(f)

def knowledge_graph_neighbors(node):
    """Find all connected nodes in the knowledge graph."""
    graph_path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                               'knowledge_graph', 'graph.json')
    with open(graph_path) as f:
        graph = json.load(f)

    neighbors = []
    for edge in graph['edges']:
        if edge['source'] == node:
            neighbors.append({
                'node': edge['target'],
                'relationship': edge['relationship'],
                'direction': edge['direction_of_effect'],
                'strength': edge['prior_strength'],
                'mechanism': edge['mechanism']
            })
        elif edge['target'] == node:
            neighbors.append({
                'node': edge['source'],
                'relationship': edge['relationship'],
                'direction': edge['direction_of_effect'],
                'strength': edge['prior_strength'],
                'mechanism': edge['mechanism']
            })
    return neighbors


if __name__ == '__main__':
    print("=== Body Composition Changes ===")
    changes = body_composition_summary()
    for metric, data in changes.items():
        print(f"  {metric}: {data['earliest']} → {data['latest']} (Δ {data['change']:+.1f})")

    print("\n=== Flagged Labs ===")
    for lab in flagged_labs():
        print(f"  [{lab['date']}] {lab['biomarker']}: {lab['value']} {lab['unit']} ({lab['flag']})")

    print("\n=== Top Correlations ===")
    corr = correlations()
    sorted_corr = sorted(corr.items(), key=lambda x: abs(x[1]['r']), reverse=True)
    for label, data in sorted_corr[:10]:
        print(f"  {label}: r={data['r']:.4f}")
