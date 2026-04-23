# Knowledge Layer in Action

How the agent uses `2_health_knowledge/` to answer complex clinical questions.

> **Guiding question:** *"Is my health improving over time?"*
>
> This is not a simple lookup — it requires the agent to pull data from multiple domains (body composition, labs, sleep, activity), interpret it through physiological mechanisms, compare it against reference ranges, check what the empirical correlations actually show, and back it all up with evidence from the literature. This document walks through exactly how that happens, with real code and data from the project.

---

## The 8-Step Clinical Reasoning Workflow

Everything starts with the system prompt (`3_health_agent/prompts/system_prompt.md`), which defines a mandatory workflow the agent follows for every question:

1. **Orient** — Call `get_patient_context` to understand the patient's profile
2. **Gather** — Query relevant data (body composition, labs, CPAP, activity)
3. **Reason** — Consult the knowledge graph to understand causal mechanisms
4. **Compare** — Check values against reference ranges
5. **Correlate** — See what the empirical data actually shows
6. **Search** — Search PubMed for supporting evidence if needed
7. **Synthesize** — Combine everything into a coherent answer
8. **Caveat** — State confidence level and recommend discussing with a physician

For a question like "Is my health improving?", the agent typically runs 3–4 rounds of tool calls before producing its final synthesis.

---

## Step 1: Orient — The Semantic Model

**File:** `2_health_knowledge/osi_semantic_model.yaml`
**Tool:** `get_patient_context()`

The first thing the agent does is call `get_patient_context()`. This tool reads the `ai_context` block from the OSI semantic model — a structured clinical briefing that tells the agent who the patient is, what their goals are, and how to reason about their data:

```python
# 3_health_agent/mcp_server/tools/patient_context.py

def get_patient_context():
    with open(OSI_PATH, 'r', encoding='utf-8') as f:
        model = yaml.safe_load(f)
    ai_context = model['semantic_model']['ai_context']
    return {"clinical_briefing": ai_context['instructions']}
```

The returned briefing includes the patient's demographics, active goals (weight loss, cardiometabolic risk reduction, sarcopenia prevention), key diagnoses (moderate OSA with AHI 18.1, bilateral knee arthropathy), and — critically — two elements that guide the agent's reasoning:

### Tool mapping

Tells the agent which tools correspond to which clinical domains:

```yaml
# 2_health_knowledge/osi_semantic_model.yaml (excerpt)

ai_context:
  tool_mapping:
    patient_context: get_patient_context
    body_composition: get_body_composition_trend
    lab_results: get_latest_labs, get_flagged_labs, get_biomarker_history
    knowledge_graph: get_knowledge_graph_neighbors
    correlations: get_correlations
```

### Reasoning patterns

Tells the agent what to investigate when it encounters specific clinical patterns:

```yaml
# 2_health_knowledge/osi_semantic_model.yaml (excerpt)

reasoning_patterns:
  - trigger: weight plateau despite caloric deficit
    check:
      - sleep_quality
      - stress_level
      - cortisol
      - thyroid_function
      - cpap_compliance
```

> **Design Decision:** The semantic model acts as a "protocol card" for the agent. Instead of hard-coding clinical logic in Python, the reasoning rules live in a YAML file that can be updated as medical understanding evolves — without touching any code.

---

## Step 2: Gather — Querying the Database

**File:** `1_health_data/database/health.db`
**Tools:** `get_body_composition_trend()`, `get_latest_labs()`, `get_cpap_summary()`, `get_weekly_overview()`

With the clinical context loaded, the agent calls data tools to gather measurements. Each tool queries the SQLite database in read-only mode:

```python
# 3_health_agent/mcp_server/tools/database.py

def get_body_composition_trend(days=30):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    query = """
        SELECT date, weight_kg, body_fat_pct, visceral_fat,
               muscle_mass_kg, bmr_kcal
        FROM body_composition
        WHERE date >= date('now', ?)
        ORDER BY date
    """
    rows = conn.execute(query, [f"-{days} days"]).fetchall()
    return [dict(zip(columns, row)) for row in rows]
```

For a broad question like "Is my health improving?", the agent typically calls several data tools in sequence to build a multi-domain picture:

- `get_body_composition_trend(days=90)` — weight, body fat, visceral fat, muscle mass trends
- `get_latest_labs()` — most recent biomarker values with deltas from previous tests
- `get_cpap_summary(days=30)` — CPAP compliance rate and AHI trends
- `get_weekly_overview(weeks=4)` — cross-domain weekly aggregation (steps, stress, sleep, body composition)

All database connections are opened in read-only URI mode (`?mode=ro`), and write operations (INSERT, UPDATE, DELETE) are explicitly rejected at the regex level. The agent never modifies the database.

---

## Step 3: Reason — The Knowledge Graph

**File:** `2_health_knowledge/knowledge_graph/graph.json`
**Tool:** `get_knowledge_graph_neighbors(node)`

This is where the knowledge layer adds depth to raw numbers. The knowledge graph encodes **physiological causal relationships** — not just "what" is happening, but "why":

```python
# 3_health_agent/mcp_server/tools/knowledge_graph.py

def get_knowledge_graph_neighbors(node):
    with open(GRAPH_PATH, 'r', encoding='utf-8') as f:
        graph = json.load(f)

    neighbors = []
    for edge in graph['edges']:
        if edge['source'] == node or edge['target'] == node:
            neighbors.append(edge)
    return {"node": node, "neighbors": neighbors}
```

The graph contains ~127 nodes and ~129 edges. Each edge carries a quantified hypothesis about how two variables relate:

```json
{
  "source": "visceral_fat",
  "target": "insulin_resistance",
  "relationship": "upregulates",
  "direction_of_effect": "positive",
  "prior_strength": 0.90,
  "mechanism": "Visceral adipose tissue secretes inflammatory cytokines
                and adipokines (TNF-α, resistin) that impair insulin signaling",
  "evidence_level": "strong",
  "evidence_refs": ["PMID:38908268", "PMID:30342593"]
}
```

### What graph nodes represent

Nodes cover physiological and lifestyle variables across multiple domains:

- **Body composition:** weight, visceral_fat, muscle_mass, body_fat_pct
- **Metabolic:** glucose, hba1c, insulin_resistance, triglycerides
- **Hormonal:** testosterone, cortisol, thyroid
- **Sleep:** sleep_quality, sleep_duration, osa, ahi
- **Activity:** cardio_exercise, resistance_training, pilates
- **Clinical conditions:** metabolic_syndrome, sarcopenia, neuropathy

### What edges encode

Each edge is a directed causal claim with:

- **relationship:** upregulates or downregulates
- **prior_strength:** 0.0–1.0 (how confident we are this relationship holds)
- **mechanism:** the biological explanation
- **evidence_level:** strong, moderate, or weak
- **evidence_refs:** PubMed IDs backing the claim

When the agent asks "what affects visceral fat?", it gets back a neighborhood of mechanistic relationships: OSA upregulates visceral fat (prior 0.85), cardio exercise downregulates it (prior 0.95), and visceral fat in turn upregulates insulin resistance (prior 0.90). This lets the agent trace **causal chains**, not just isolated correlations.

> **Design Decision:** The prior_strength field is key. It represents the *theoretical* confidence in a relationship based on published evidence. The agent then compares this against the *empirical* correlation in the patient's own data (Step 5). When theory and data diverge, that is clinically interesting.

---

## Step 4: Compare — Reference Ranges

**File:** `2_health_knowledge/reference_ranges.json`
**Tools:** `get_latest_labs()`, `get_flagged_labs()`

Lab results are interpreted against reference ranges stored in Portuguese (matching the original lab reports):

```json
{
  "Glicose": {
    "unit": "mg/dL",
    "reference_range": "70-99",
    "category": "metabolic"
  },
  "HOMA-IR": {
    "unit": "",
    "reference_range": "<2.71",
    "category": "metabolic"
  },
  "Testosterona Total": {
    "unit": "ng/dL",
    "reference_range": "249-836",
    "category": "hormones"
  }
}
```

The file contains 150+ biomarkers with units, ranges, and clinical categories. The lab tools use these ranges to flag values that fall outside normal:

```python
# 3_health_agent/mcp_server/tools/lab_tools.py

def get_flagged_labs():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    query = """
        SELECT biomarker, value, unit, reference_range, flag, test_date
        FROM lab_results
        WHERE flag IN ('high', 'low', 'below_detection')
        ORDER BY test_date DESC
    """
    return conn.execute(query).fetchall()
```

For "Is my health improving?", the agent compares the *current* flagged labs against *previous* flagged labs to see if out-of-range values are normalizing over time.

---

## Step 5: Correlate — What the Data Actually Shows

**File:** `2_health_knowledge/knowledge_graph/correlations.json`
**Tool:** `get_correlations()`

This is the empirical counterpart to the knowledge graph. While the graph encodes what *should* happen based on medical literature, the correlations file shows what *actually happened* in the patient's data:

```python
# 3_health_agent/mcp_server/tools/knowledge_graph.py

def get_correlations():
    with open(CORR_PATH, 'r', encoding='utf-8') as f:
        correlations = json.load(f)

    sorted_corrs = sorted(
        correlations.items(),
        key=lambda x: abs(x[1]['r']),
        reverse=True
    )
    return {
        "total": len(correlations),
        "strongest_positive": ...,
        "strongest_negative": ...,
        "all_correlations": sorted_corrs
    }
```

The file contains 29 empirical Pearson correlations computed from the patient's own measurements:

```json
{
  "weight_vs_body_fat": {
    "r": 0.7266,
    "n": 106,
    "variables": ["weight_kg", "body_fat_pct"]
  },
  "stress_vs_bmr": {
    "r": -0.5717,
    "n": 43,
    "variables": ["avg_stress_score", "avg_bmr"]
  },
  "stress_vs_weight": {
    "r": -0.4015,
    "n": 43,
    "variables": ["avg_stress_score", "avg_weight"]
  },
  "steps_vs_weight": {
    "r": 0.3324,
    "n": 43,
    "variables": ["weekly_steps", "avg_weight"]
  }
}
```

### Theory vs. reality

The power of this design emerges when the agent compares graph priors against empirical correlations:

| Relationship | Graph says (prior) | Data shows (r) | Interpretation |
|---|---|---|---|
| weight ↔ body_fat | upregulates (0.90) | r = 0.73 | Confirmed — they move together |
| stress → weight | upregulates (0.85) | r = −0.40 | Divergence — worth investigating |
| stress → BMR | downregulates (0.80) | r = −0.57 | Confirmed — stress suppresses metabolism |

When the graph predicts a relationship that the data contradicts (or vice versa), the agent is instructed to highlight these divergences — they often point to something clinically meaningful, like a confounding variable or an intervention that is working.

> **Design Decision:** Keeping theoretical and empirical correlations as separate files forces the agent to explicitly compare them. This avoids confirmation bias: the agent cannot simply assert that "stress increases weight" if the patient's own data shows the opposite.

---

## Step 6: Evidence — PubMed Cache

**File:** `2_health_knowledge/evidence/citations.json`
**Tool:** `search_and_cache_evidence(query, clinical_context, search_results)`

When the local knowledge layer cannot fully answer a question, the agent searches PubMed and caches the results locally:

```python
# 3_health_agent/mcp_server/tools/evidence.py

def search_and_cache_evidence(query, clinical_context=None, search_results=None):
    if search_results is None:
        return {"instructions": "Search PubMed first, then pass results here"}

    with open(CITATIONS_PATH, 'r', encoding='utf-8') as f:
        cache = json.load(f)

    for article in search_results:
        cache['citations'][article['pmid']] = {
            "pmid": article['pmid'],
            "title": article['title'],
            "journal": article['journal'],
            "year": article['year'],
            "study_type": article['study_type'],
            "key_finding": article['key_finding'],
            "relevance": article['relevance'],
            "clinical_topics": article['clinical_topics'],
            "cached_at": datetime.now().isoformat(),
        }

    with open(CITATIONS_PATH, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)
```

The cache currently holds 40+ articles, each with structured metadata:

```json
{
  "38908268": {
    "title": "Weight reduction and the impact on apnea-hypopnea index:
              A systematic meta-analysis",
    "journal": "Sleep Medicine Reviews",
    "year": 2024,
    "study_type": "systematic-review-meta-analysis",
    "key_finding": "Weight reduction significantly decreases AHI.
                    Greater weight loss leads to proportionally greater
                    AHI improvement.",
    "relevance": "Quantifies AHI improvement Eduardo can expect
                  from weight loss.",
    "clinical_topics": ["osa", "weight_loss"]
  }
}
```

This is the **only write-capable tool** in the entire system. It only appends to the evidence directory — never modifies health data. This creates an audit trail of which questions triggered which literature searches.

---

## The Tool-Use Loop

All of the above is orchestrated by a tool-use loop. In the Streamlit interface (`3_health_agent/app/health_chat.py`), it works like this:

```python
# 3_health_agent/app/health_chat.py (simplified)

def chat_with_claude(client, messages, system_prompt, response_container):
    working_messages = [...]
    tool_trace = []

    while True:
        # 1. Send question + available tools to Claude
        response = client.messages.create(
            model="claude-sonnet-4-6",
            system=system_prompt,        # 8-step workflow
            tools=TOOL_DEFINITIONS,      # 13 tools available
            messages=working_messages,
        )

        # 2. If Claude wants to call tools, execute them
        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,   # JSON string
                    })

            # 3. Send tool results back to Claude
            working_messages.append({"role": "user", "content": tool_results})
            continue   # Claude decides if it needs more tools

        # 4. No more tool calls — extract the final answer
        break
```

Claude decides on its own how many iterations it needs. The Streamlit app renders each tool call in an expandable section with inputs, outputs, and execution time — making the agent's reasoning fully transparent.

The standalone CLI agent (`3_health_agent/agent/standalone_agent.py`) uses the same tools via the MCP server over stdio transport, with the Claude Agent SDK handling the tool-use loop automatically.

---

## Putting It All Together

For "Is my health improving over time?", the agent crosses **five knowledge sources** from the `2_health_knowledge/` layer:

| Resource | File | What it provides |
|---|---|---|
| Semantic model | `osi_semantic_model.yaml` | Clinical profile, goals, which tools to use, reasoning patterns |
| Knowledge graph | `knowledge_graph/graph.json` | Theoretical causal relationships with prior probabilities and mechanisms |
| Correlations | `knowledge_graph/correlations.json` | Empirical correlations from the patient's actual data |
| Reference ranges | `reference_ranges.json` | Whether a lab value is normal, high, or low |
| Evidence cache | `evidence/citations.json` | PubMed literature backing clinical claims |

The final answer is not a simple "yes" or "no." It is a multi-domain synthesis that shows **where** health is improving (e.g., weight trending down, labs normalizing), **where** it is stagnating (e.g., visceral fat plateauing), **why** that might be happening (mechanisms from the knowledge graph), **whether** the patient's own data supports those mechanisms (empirical correlations), and **what the evidence says** about next steps (PubMed citations).

---

## Architecture Diagram

```
User Question: "Is my health improving over time?"
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│  System Prompt (8-step clinical reasoning workflow)      │
│  3_health_agent/prompts/system_prompt.md                │
└─────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────┐
│  Claude sees tool definitions + patient's question       │
│  Decides which tools to call based on the workflow       │
└─────────────────────┬───────────────────────────────────┘
                      │
          ┌───────────┼───────────────────────┐
          ▼           ▼                       ▼
   ┌────────────┐ ┌──────────────┐  ┌─────────────────┐
   │  Orient    │ │   Gather     │  │    Reason        │
   │            │ │              │  │                  │
   │  get_      │ │  get_body_   │  │  get_knowledge_  │
   │  patient_  │ │  composition │  │  graph_neighbors │
   │  context   │ │  _trend      │  │                  │
   │            │ │              │  │  get_             │
   │     │      │ │  get_latest  │  │  correlations     │
   │     ▼      │ │  _labs       │  │                  │
   │  osi_      │ │              │  │     │      │     │
   │  semantic  │ │  get_cpap_   │  │     ▼      ▼     │
   │  _model    │ │  summary     │  │  graph   corr    │
   │  .yaml     │ │              │  │  .json   .json   │
   │            │ │     │        │  │                  │
   └────────────┘ │     ▼        │  └─────────────────┘
                  │  health.db   │
                  └──────────────┘
          │           │                       │
          └───────────┼───────────────────────┘
                      ▼
   ┌──────────────────────────────────────────┐
   │  Compare + Evidence                       │
   │                                           │
   │  reference_ranges.json  citations.json    │
   │  (150+ biomarkers)      (40+ articles)    │
   └──────────────────┬───────────────────────┘
                      │
                      ▼
   ┌──────────────────────────────────────────┐
   │  Claude synthesizes all tool results      │
   │  into a multi-domain clinical answer      │
   └──────────────────────────────────────────┘
```

---

## Key Takeaway

The knowledge layer (`2_health_knowledge/`) is what turns a chatbot into a clinical reasoning agent. Without it, the agent could only report numbers. With it, the agent can explain *why* those numbers matter, *how* they connect to each other through physiological mechanisms, *whether* the patient's own data supports or contradicts the expected relationships, and *what the medical literature says* about it — all grounded in structured, auditable sources.
