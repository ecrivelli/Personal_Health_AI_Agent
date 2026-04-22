# Tool Usage Guide

When you give an LLM access to multiple tools, it needs guidance on which tool to use for which type of question. This document serves as a decision tree -- a structured reference that helps the agent select the right tool based on the user's intent. It is kept separate from the system prompt intentionally: the system prompt defines the reasoning workflow (how to think), while this guide defines the tool selection logic (what to query). This separation of concerns makes both documents easier to maintain. If you add a new tool, you update this guide without touching the reasoning workflow. If you change the reasoning steps, you update the system prompt without touching the tool definitions. In practice, both documents are included in the system message sent to Claude, but keeping them as separate files makes the prompt engineering process more modular.

When to use each tool and what to expect.

## Decision Tree

```
What is the question about?
│
├─ Patient context, goals, diagnoses
│  └─ get_patient_context
│
├─ Body composition (weight, fat, muscle)
│  ├─ Trend over time → get_body_composition_trend
│  └─ Latest snapshot → query_health_db ("SELECT * FROM body_composition ORDER BY date DESC LIMIT 1")
│
├─ Lab results
│  ├─ All out-of-range → get_flagged_labs
│  ├─ Latest values with deltas → get_latest_labs
│  ├─ One biomarker over time → get_biomarker_history
│  └─ Category deep-dive → get_latest_labs (with category filter)
│
├─ Activity and exercise
│  └─ get_activity_summary
│
├─ Weekly overview (cross-domain)
│  └─ get_weekly_overview
│
├─ Sleep study (polysomnography)
│  └─ get_sleep_study_results
│
├─ Physiological reasoning
│  ├─ "What affects X?" → get_knowledge_graph_neighbors
│  └─ "Do the data confirm this?" → get_correlations
│
├─ Evidence search
│  └─ PubMed MCP tools (search_articles, get_full_text_article)
│
└─ Anything else
   └─ query_health_db (ad-hoc SQL, read-only)
```

## Tool Details

### get_patient_context
Returns the OSI semantic model's ai_context block — a comprehensive clinical briefing including goals, active diagnoses, physiological relationships, empirical correlations, and reference ranges. Call this first in any new conversation.

### query_health_db
Executes a read-only SQL query against health.db. Returns JSON rows (max 500). Use this for ad-hoc questions when no named tool fits. Available tables and views are documented in 1_health_data/docs/data_dictionary.md.

### get_body_composition_trend
Parameters: days (default 30)
Returns: date, weight_kg, body_fat_pct, visceral_fat, muscle_mass_kg, bmr_kcal

### get_latest_labs
Parameters: category (optional — e.g., "hormones", "lipids", "metabolic")
Returns: biomarker, value, unit, reference_range, flag, category, latest_date, previous_value, previous_date

### get_flagged_labs
No parameters. Returns all lab results where flag is high, low, or below_detection.

### get_biomarker_history
Parameters: biomarker_name (exact Portuguese name, e.g., "Testosterona Total")
Returns: date, value, unit, flag — full history across all test dates.

### get_weekly_overview
Parameters: weeks (default 4)
Returns: weekly data combining steps, stress, sleep score, sleep duration, floors climbed, and body composition averages.

### get_activity_summary
Parameters: months (default 3)
Returns: monthly activity counts by type.

### get_sleep_study_results
No parameters. Returns all polysomnography records with AHI, SpO2, sleep architecture, microarousals.

### get_knowledge_graph_neighbors
Parameters: node (e.g., "visceral_fat", "testosterone", "osa")
Returns: all connected nodes with relationship type, direction of effect, strength, mechanism, and evidence level.

### get_correlations
No parameters. Returns all 29 empirical Pearson correlations computed from Eduardo's data, including r value, sample size, and variable names.
