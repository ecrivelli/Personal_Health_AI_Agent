# How to Access Your Health Data

This guide walks you through the practical ways to explore the data layer of this project. Whether you want to browse tables visually, run ad-hoc SQL queries, write Python analysis scripts, or pipe quick answers through the command line, there is a path here for you. Start with whichever method feels most comfortable — you can always graduate to a more powerful one later.

> **Design Decision:** Why offer three access methods (GUI, Python, CLI) instead of just one? Different tasks call for different tools. A GUI like DB Browser is unbeatable for initial exploration — you can click through tables, eyeball distributions, and build intuition without writing a line of code. Python is where you go for reproducible analysis, charting, and integration with pandas or the agent layer. And the sqlite3 CLI is perfect for quick one-off queries in a terminal session or a shell script. Having all three documented means newcomers can start where they are comfortable and grow from there.

## 1. The SQLite Database (health.db)

### Option A: DB Browser for SQLite (easiest, no coding)
1. Download **DB Browser for SQLite** — free, works on Windows/Mac/Linux
   - https://sqlitebrowser.org/dl/
2. Open the file: `1_health_data/database/health.db`
3. Click "Browse Data" to see any table
4. Click "Execute SQL" to run queries like:

```sql
-- See your weight trend by month
SELECT strftime('%Y-%m', date) as month,
       ROUND(AVG(weight_kg), 1) as avg_weight,
       ROUND(AVG(body_fat_pct), 1) as avg_body_fat
FROM body_composition
GROUP BY month ORDER BY month;

-- See all out-of-range lab results
SELECT * FROM v_flagged_labs;

-- See weekly summary (activity + body comp combined)
SELECT * FROM v_weekly_summary ORDER BY week_ending_date DESC LIMIT 10;

-- CPAP therapy compliance and AHI trends
SELECT * FROM v_cpap_weekly;

-- Imaging studies timeline
SELECT * FROM v_imaging_timeline;
```

### Option B: Python (more powerful)
```python
import sqlite3
conn = sqlite3.connect('1_health_data/database/health.db')
conn.row_factory = sqlite3.Row

# Example: get latest body composition
row = conn.execute("SELECT * FROM body_composition ORDER BY date DESC LIMIT 1").fetchone()
print(f"Weight: {row['weight_kg']} kg, Body Fat: {row['body_fat_pct']}%")

# Example: get flagged labs
for r in conn.execute("SELECT * FROM v_flagged_labs"):
    print(f"{r['biomarker']}: {r['value']} {r['unit']} ({r['flag']})")

# Example: CPAP therapy summary
for r in conn.execute("SELECT * FROM v_cpap_weekly"):
    print(f"Week {r['week']}: {r['avg_usage_hours']}h avg, AHI {r['avg_ahi']}, {r['compliance_pct']}% compliant")
```

### Option C: Command line (if you have sqlite3 installed)
```bash
sqlite3 1_health_data/database/health.db
.tables
.headers on
.mode column
SELECT * FROM v_weekly_summary ORDER BY week_ending_date DESC LIMIT 5;
```

## 2. Reloading Data

After adding new raw exports or updating CSVs:

```bash
# Incremental upsert (safe to re-run, won't duplicate)
python 1_health_data/scripts/load_csv.py

# Full rebuild from scratch
python 1_health_data/scripts/load_csv.py --full
```

The loader reads all 14 cleaned CSVs and updates the database. Data sources are registered in the `data_sources` table automatically.

---

## 3. The Knowledge Graph (graph.json)

### Option A: Read the JSON directly
The file `2_health_knowledge/knowledge_graph/graph.json` is human-readable. Open it in any text editor or VS Code to see all 127 nodes and 129 edges with their physiological mechanisms.

### Option B: Python with NetworkX
```python
import networkx as nx

# Load the graph
G = nx.read_graphml('2_health_knowledge/knowledge_graph/graph.graphml')

# What factors affect testosterone?
for u, v, data in G.in_edges('testosterone', data=True):
    print(f"{u} → testosterone: {data['relationship']} ({data['mechanism']})")

# What does visceral fat influence?
for u, v, data in G.out_edges('visceral_fat', data=True):
    print(f"visceral_fat → {v}: {data['relationship']} ({data['mechanism']})")
```

### Option C: Visualize with graph tools
The graph.graphml file can be opened in Gephi (https://gephi.org), yEd (https://www.yworks.com/products/yed), or Cytoscape (https://cytoscape.org).

---

## 4. Quick Reference: Useful SQL Queries

```sql
-- Body fat trend over time
SELECT date, body_fat_pct, visceral_fat, muscle_mass_kg
FROM body_composition ORDER BY date;

-- Compare months where you exercised more vs less
SELECT * FROM v_monthly_activity_summary;

-- All testosterone readings over time
SELECT date, value FROM lab_results
WHERE biomarker = 'Testosterona Total' ORDER BY date;

-- CPAP nightly details
SELECT date, usage_hours, ahi, sleep_score
FROM cpap_sessions ORDER BY date;

-- Weeks with best sleep vs worst sleep and their body comp
SELECT * FROM v_weekly_summary
WHERE avg_sleep_score IS NOT NULL
ORDER BY avg_sleep_score DESC;

-- All biomarkers in a specific category
SELECT * FROM lab_results
WHERE category = 'hormones' AND date = '2026-01-30';

-- Clinical timeline (surgeries, supplements, events)
SELECT date, type, description FROM clinical_observations ORDER BY date;
```
