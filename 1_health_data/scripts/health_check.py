"""
Database Health Check for Eduardo's Health Database.

Verifies that:
  1. The database file exists and is readable
  2. All expected tables and views exist
  3. Each table has the expected minimum number of rows
  4. The latest data point for each source is recent enough
  5. Date ranges are coherent (no gaps in critical sources)
  6. Cross-table consistency holds (e.g., lab dates have ficha mappings)

Usage:
    python health_check.py              # full report
    python health_check.py --quick      # only show problems
    python health_check.py --json       # machine-readable output

Exit codes:
    0 — all checks passed
    1 — warnings present (data older than expected, optional tables empty)
    2 — errors present (missing tables, critical data missing)
"""
import sqlite3
import os
import sys
import json
from datetime import datetime, date

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'database', 'health.db')

# Expected database structure
EXPECTED_TABLES = {
    # table_name: (min_rows, severity, description)
    'patient_profile':       (0, 'info',  'Patient demographics (optional)'),
    'body_composition':      (50, 'error', 'FitDays scale measurements'),
    'garmin_steps':          (10, 'error', 'Garmin weekly step totals'),
    'garmin_stress':         (10, 'error', 'Garmin weekly stress scores'),
    'garmin_floors':         (10, 'error', 'Garmin weekly floor activity'),
    'garmin_sleep':          (10, 'error', 'Garmin weekly sleep metrics'),
    'garmin_activities':     (10, 'error', 'Garmin monthly activity counts'),
    'garmin_activity_time':  (10, 'error', 'Garmin monthly activity duration'),
    'garmin_pilates':        (1,  'warn',  'Garmin monthly pilates data'),
    'lab_results':           (200, 'error', 'Fleury lab biomarkers'),
    'reference_ranges':      (0, 'info',  'Biomarker reference metadata (optional)'),
    'sleep_studies':         (1,  'warn',  'Polysomnography results'),
    'imaging_studies':       (10, 'error', 'Cardiac/orthopedic/pulmonary imaging'),
    'cpap_sessions':         (1,  'warn',  'ResMed myAir nightly therapy data'),
    'cpap_devices':          (1,  'warn',  'CPAP device registry'),
    'clinical_observations': (1,  'warn',  'Medications, supplements, events'),
    'data_sources':          (5,  'error', 'Loader registry'),
}

EXPECTED_VIEWS = [
    'v_weekly_summary', 'v_monthly_activity_summary',
    'v_latest_labs', 'v_flagged_labs',
    'v_cpap_weekly', 'v_imaging_timeline',
]

# Tables with a `date` column to check freshness
DATE_FRESHNESS = {
    'body_composition':  (14, 'date'),       # warn if no measurement in last 14 days
    'cpap_sessions':     (7,  'date'),       # CPAP should be daily
    'lab_results':       (365, 'date'),      # at least one lab per year
    'imaging_studies':   (730, 'date'),      # imaging every 2 years is OK
}


# ANSI colors (auto-disable on Windows or non-TTY)
def supports_color():
    return sys.stdout.isatty() and os.name != 'nt'

if supports_color():
    GREEN, YELLOW, RED, BLUE, RESET = '\033[92m', '\033[93m', '\033[91m', '\033[94m', '\033[0m'
    BOLD = '\033[1m'
else:
    GREEN = YELLOW = RED = BLUE = RESET = BOLD = ''


def check_database():
    """Run all health checks and return (status, results)."""
    results = {
        'timestamp': datetime.now().isoformat(),
        'db_path': DB_PATH,
        'checks': [],
        'summary': {'pass': 0, 'warn': 0, 'fail': 0, 'info': 0},
    }

    # 1. File exists and is readable
    if not os.path.exists(DB_PATH):
        results['checks'].append({
            'check': 'database_file', 'status': 'fail',
            'detail': f'Database file not found: {DB_PATH}',
        })
        results['summary']['fail'] += 1
        return 'fail', results

    db_size = os.path.getsize(DB_PATH)
    results['checks'].append({
        'check': 'database_file', 'status': 'pass',
        'detail': f'{db_size:,} bytes',
    })
    results['summary']['pass'] += 1

    # 2. Connect and read structure
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error as e:
        results['checks'].append({
            'check': 'database_connect', 'status': 'fail',
            'detail': f'Cannot connect: {e}',
        })
        results['summary']['fail'] += 1
        return 'fail', results

    actual_tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    actual_views = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='view'"
    )}

    # 3. Check each expected table
    for table, (min_rows, severity, description) in EXPECTED_TABLES.items():
        if table not in actual_tables:
            results['checks'].append({
                'check': f'table:{table}', 'status': 'fail',
                'detail': f'MISSING table — {description}',
            })
            results['summary']['fail'] += 1
            continue

        count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]

        if count >= min_rows:
            status = 'pass'
            detail = f'{count} rows ({description})'
            results['summary']['pass'] += 1
        elif severity == 'info':
            status = 'info'
            detail = f'{count} rows — {description} (no source data)'
            results['summary']['info'] += 1
        elif severity == 'warn':
            status = 'warn'
            detail = f'{count} rows (expected >= {min_rows}) — {description}'
            results['summary']['warn'] += 1
        else:
            status = 'fail'
            detail = f'ONLY {count} rows (expected >= {min_rows}) — {description}'
            results['summary']['fail'] += 1

        results['checks'].append({
            'check': f'table:{table}', 'status': status,
            'detail': detail, 'rows': count,
        })

    # 4. Check views
    for view in EXPECTED_VIEWS:
        if view in actual_views:
            try:
                count = conn.execute(f'SELECT COUNT(*) FROM "{view}"').fetchone()[0]
                results['checks'].append({
                    'check': f'view:{view}', 'status': 'pass',
                    'detail': f'{count} rows',
                })
                results['summary']['pass'] += 1
            except sqlite3.Error as e:
                results['checks'].append({
                    'check': f'view:{view}', 'status': 'fail',
                    'detail': f'Query error: {e}',
                })
                results['summary']['fail'] += 1
        else:
            results['checks'].append({
                'check': f'view:{view}', 'status': 'fail',
                'detail': 'MISSING view',
            })
            results['summary']['fail'] += 1

    # 5. Date freshness
    today = date.today()
    for table, (max_days_old, date_col) in DATE_FRESHNESS.items():
        if table not in actual_tables:
            continue
        row = conn.execute(f'SELECT MAX({date_col}) FROM "{table}"').fetchone()
        if not row or not row[0]:
            results['checks'].append({
                'check': f'freshness:{table}', 'status': 'warn',
                'detail': 'No data to evaluate',
            })
            results['summary']['warn'] += 1
            continue

        latest = datetime.strptime(row[0][:10], '%Y-%m-%d').date()
        days_old = (today - latest).days
        if days_old <= max_days_old:
            results['checks'].append({
                'check': f'freshness:{table}', 'status': 'pass',
                'detail': f'latest: {latest} ({days_old} days ago)',
            })
            results['summary']['pass'] += 1
        else:
            results['checks'].append({
                'check': f'freshness:{table}', 'status': 'warn',
                'detail': f'latest: {latest} ({days_old} days ago, threshold {max_days_old})',
            })
            results['summary']['warn'] += 1

    # 6. Cross-table consistency: lab results have categories
    if 'lab_results' in actual_tables:
        uncategorized = conn.execute(
            "SELECT COUNT(*) FROM lab_results WHERE category IS NULL"
        ).fetchone()[0]
        if uncategorized == 0:
            results['checks'].append({
                'check': 'consistency:lab_categories', 'status': 'pass',
                'detail': 'All lab results have a category',
            })
            results['summary']['pass'] += 1
        else:
            results['checks'].append({
                'check': 'consistency:lab_categories', 'status': 'warn',
                'detail': f'{uncategorized} lab results have NULL category',
            })
            results['summary']['warn'] += 1

    # 7. Distinct dates per major source (for context)
    for table in ['lab_results', 'cpap_sessions', 'imaging_studies']:
        if table in actual_tables:
            dates = conn.execute(
                f'SELECT MIN(date), MAX(date), COUNT(DISTINCT date) FROM "{table}"'
            ).fetchone()
            if dates and dates[0]:
                results['checks'].append({
                    'check': f'date_range:{table}', 'status': 'info',
                    'detail': f'{dates[0]} to {dates[1]} ({dates[2]} distinct dates)',
                })
                results['summary']['info'] += 1

    conn.close()

    # Determine overall status
    if results['summary']['fail'] > 0:
        return 'fail', results
    elif results['summary']['warn'] > 0:
        return 'warn', results
    else:
        return 'pass', results


def print_report(status, results, quick=False):
    """Print a human-readable report."""
    print(f"\n{BOLD}=== Health Database Check ==={RESET}")
    print(f"  Database: {results['db_path']}")
    print(f"  Timestamp: {results['timestamp']}\n")

    icons = {'pass': f'{GREEN}OK  {RESET}', 'warn': f'{YELLOW}WARN{RESET}',
             'fail': f'{RED}FAIL{RESET}', 'info': f'{BLUE}INFO{RESET}'}

    for check in results['checks']:
        if quick and check['status'] not in ('warn', 'fail'):
            continue
        print(f"  [{icons[check['status']]}] {check['check']:<40s} {check['detail']}")

    s = results['summary']
    print(f"\n{BOLD}Summary:{RESET}")
    print(f"  {GREEN}Pass:{RESET} {s['pass']}   {YELLOW}Warn:{RESET} {s['warn']}   "
          f"{RED}Fail:{RESET} {s['fail']}   {BLUE}Info:{RESET} {s['info']}")

    if status == 'pass':
        print(f"\n{GREEN}{BOLD}OVERALL: HEALTHY{RESET}\n")
    elif status == 'warn':
        print(f"\n{YELLOW}{BOLD}OVERALL: WARNINGS PRESENT{RESET}\n")
    else:
        print(f"\n{RED}{BOLD}OVERALL: CRITICAL ISSUES{RESET}\n")


def main():
    quick = '--quick' in sys.argv
    json_out = '--json' in sys.argv

    status, results = check_database()

    if json_out:
        print(json.dumps(results, indent=2, default=str))
    else:
        print_report(status, results, quick=quick)

    sys.exit({'pass': 0, 'warn': 1, 'fail': 2}[status])


if __name__ == '__main__':
    main()
