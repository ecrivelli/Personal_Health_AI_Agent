"""
Health Agent — Streamlit Chat Interface (v2: Reasoning Transparency)

A conversational chatbot for Eduardo's health data, powered by
Claude and the Health MCP tools. Shows full reasoning chain:
tool calls, inputs/outputs, knowledge graph traversals, and data tables.

Usage:
    streamlit run health_chat.py
"""

import json
import os
import sys
import time
import streamlit as st
import anthropic
import pandas as pd

# ---------------------------------------------------------------------------
# Path setup — make MCP tool modules importable
# ---------------------------------------------------------------------------

APP_DIR = os.path.dirname(os.path.abspath(__file__))
AGENT_ROOT = os.path.dirname(APP_DIR)  # 3_health_agent/
MCP_DIR = os.path.join(AGENT_ROOT, "mcp_server")
PROJECT_ROOT = os.path.dirname(AGENT_ROOT)

sys.path.insert(0, MCP_DIR)

from tools.patient_context import get_patient_context
from tools.database import (
    query_health_db,
    get_body_composition_trend,
    get_cpap_summary,
    get_weekly_overview,
    get_activity_summary,
    get_sleep_study_results,
)
from tools.lab_tools import get_latest_labs, get_flagged_labs, get_biomarker_history
from tools.knowledge_graph import get_knowledge_graph_neighbors, get_correlations
from tools.evidence import search_and_cache_evidence

# ---------------------------------------------------------------------------
# Load .env (API key)
# ---------------------------------------------------------------------------

_env_file = os.path.join(AGENT_ROOT, "agent", ".env")
if os.path.exists(_env_file):
    with open(_env_file, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip())

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT_PATH = os.path.join(AGENT_ROOT, "prompts", "system_prompt.md")


@st.cache_data
def load_system_prompt():
    if os.path.exists(SYSTEM_PROMPT_PATH):
        with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return (
        "You are a clinical health analytics agent for Eduardo Crivelli. "
        "Use the available tools to query his health data and provide "
        "evidence-based clinical reasoning."
    )


# ---------------------------------------------------------------------------
# Tool metadata (icons + friendly names for display)
# ---------------------------------------------------------------------------

TOOL_META = {
    "get_patient_context":          {"icon": "🧑‍⚕️", "label": "Patient Context",        "category": "context"},
    "query_health_db":              {"icon": "🗄️",  "label": "SQL Query",              "category": "database"},
    "get_body_composition_trend":   {"icon": "⚖️",  "label": "Body Composition Trend", "category": "database"},
    "get_cpap_summary":             {"icon": "😴",  "label": "CPAP Summary",           "category": "database"},
    "get_latest_labs":              {"icon": "🧪",  "label": "Latest Labs",            "category": "labs"},
    "get_flagged_labs":             {"icon": "🚩",  "label": "Flagged Labs",           "category": "labs"},
    "get_biomarker_history":        {"icon": "📈",  "label": "Biomarker History",      "category": "labs"},
    "get_weekly_overview":          {"icon": "📊",  "label": "Weekly Overview",        "category": "database"},
    "get_activity_summary":         {"icon": "🏃",  "label": "Activity Summary",       "category": "database"},
    "get_sleep_study_results":      {"icon": "🛏️",  "label": "Sleep Study Results",    "category": "database"},
    "get_knowledge_graph_neighbors":{"icon": "🕸️",  "label": "Knowledge Graph",        "category": "knowledge"},
    "get_correlations":             {"icon": "🔗",  "label": "Correlations",           "category": "knowledge"},
    "search_and_cache_evidence":    {"icon": "📚",  "label": "PubMed Evidence",        "category": "evidence"},
}

# Category colors for the reasoning timeline
CATEGORY_COLORS = {
    "context":   "#6366f1",  # indigo
    "database":  "#0ea5e9",  # sky blue
    "labs":      "#10b981",  # emerald
    "knowledge": "#f59e0b",  # amber
    "evidence":  "#ef4444",  # red
}

# ---------------------------------------------------------------------------
# Tool definitions for the Anthropic API
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "name": "get_patient_context",
        "description": (
            "Returns the OSI semantic model's ai_context block — a comprehensive "
            "clinical briefing including goals, active diagnoses, physiological "
            "relationships, and reference ranges. Call this first in any new conversation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "query_health_db",
        "description": (
            "Execute a read-only SQL query against health.db. Returns JSON rows "
            "(max 500). Use for ad-hoc questions when no named tool fits."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "SQL SELECT query."}
            },
            "required": ["sql"],
        },
    },
    {
        "name": "get_body_composition_trend",
        "description": "Get body composition trend (weight, body fat %, visceral fat, muscle mass, BMR) over the last N days.",
        "input_schema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "description": "Days to look back (default 30).", "default": 30}
            },
            "required": [],
        },
    },
    {
        "name": "get_cpap_summary",
        "description": "Get CPAP therapy summary: usage hours, AHI, sleep score, compliance rate.",
        "input_schema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "description": "Days to look back (default 30).", "default": 30}
            },
            "required": [],
        },
    },
    {
        "name": "get_latest_labs",
        "description": "Get latest value for each biomarker with previous value and delta. Optionally filter by category.",
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Optional: hormones, lipids, metabolic, hepatic, renal, hematology, inflammatory, thyroid, vitamins.",
                }
            },
            "required": [],
        },
    },
    {
        "name": "get_flagged_labs",
        "description": "Get all lab results flagged as out of reference range (high, low, or below_detection).",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_biomarker_history",
        "description": "Get full history for a specific biomarker. Use exact Portuguese name (e.g., 'Testosterona Total', 'Glicose').",
        "input_schema": {
            "type": "object",
            "properties": {
                "biomarker_name": {"type": "string", "description": "Exact biomarker name (Portuguese)."}
            },
            "required": ["biomarker_name"],
        },
    },
    {
        "name": "get_weekly_overview",
        "description": "Cross-domain weekly summary: steps, stress, sleep, floors, body composition averages.",
        "input_schema": {
            "type": "object",
            "properties": {
                "weeks": {"type": "integer", "description": "Weeks to look back (default 4).", "default": 4}
            },
            "required": [],
        },
    },
    {
        "name": "get_activity_summary",
        "description": "Monthly activity counts by type for the last N months.",
        "input_schema": {
            "type": "object",
            "properties": {
                "months": {"type": "integer", "description": "Months to look back (default 3).", "default": 3}
            },
            "required": [],
        },
    },
    {
        "name": "get_sleep_study_results",
        "description": "Get all polysomnography/sleep study results: AHI, SpO2, sleep architecture, microarousals.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_knowledge_graph_neighbors",
        "description": (
            "Find all nodes connected to a given node in the physiological knowledge graph. "
            "Use snake_case: 'visceral_fat', 'obstructive_sleep_apnea', 'insulin_resistance', 'testosterone'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "node": {"type": "string", "description": "Node ID in snake_case."}
            },
            "required": ["node"],
        },
    },
    {
        "name": "get_correlations",
        "description": "Get all 29 empirical Pearson correlations from Eduardo's data, sorted by strength.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
]

# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

TOOL_DISPATCH = {
    "get_patient_context": lambda args: get_patient_context(),
    "query_health_db": lambda args: query_health_db(args["sql"]),
    "get_body_composition_trend": lambda args: get_body_composition_trend(args.get("days", 30)),
    "get_cpap_summary": lambda args: get_cpap_summary(args.get("days", 30)),
    "get_latest_labs": lambda args: get_latest_labs(args.get("category")),
    "get_flagged_labs": lambda args: get_flagged_labs(),
    "get_biomarker_history": lambda args: get_biomarker_history(args["biomarker_name"]),
    "get_weekly_overview": lambda args: get_weekly_overview(args.get("weeks", 4)),
    "get_activity_summary": lambda args: get_activity_summary(args.get("months", 3)),
    "get_sleep_study_results": lambda args: get_sleep_study_results(),
    "get_knowledge_graph_neighbors": lambda args: get_knowledge_graph_neighbors(args["node"]),
    "get_correlations": lambda args: get_correlations(),
}


def execute_tool(name, args):
    """Execute a tool and return (result_dict, json_string)."""
    handler = TOOL_DISPATCH.get(name)
    if not handler:
        result = {"error": f"Unknown tool: {name}"}
        return result, json.dumps(result)
    try:
        result = handler(args or {})
        return result, json.dumps(result, default=str, ensure_ascii=False)
    except Exception as e:
        result = {"error": str(e)}
        return result, json.dumps(result)


# ---------------------------------------------------------------------------
# Rendering helpers for tool results
# ---------------------------------------------------------------------------

def render_tool_call(tool_name, tool_input, tool_result, elapsed_ms):
    """Render a single tool call as an expander with structured data."""
    meta = TOOL_META.get(tool_name, {"icon": "🔧", "label": tool_name, "category": "database"})
    cat_color = CATEGORY_COLORS.get(meta["category"], "#6b7280")

    header = f"{meta['icon']} **{meta['label']}** — {elapsed_ms:.0f}ms"

    with st.expander(header, expanded=False):
        # Show input parameters
        if tool_input:
            st.markdown("**Input:**")
            st.code(json.dumps(tool_input, indent=2, ensure_ascii=False), language="json")

        # Category badge
        st.markdown(
            f'<span style="background-color:{cat_color};color:white;padding:2px 8px;'
            f'border-radius:10px;font-size:0.75em;">{meta["category"].upper()}</span>',
            unsafe_allow_html=True,
        )

        # Render result based on tool type
        if isinstance(tool_result, dict) and "error" in tool_result:
            st.error(f"Error: {tool_result['error']}")
        elif tool_name == "get_knowledge_graph_neighbors":
            _render_knowledge_graph(tool_result)
        elif tool_name == "get_correlations":
            _render_correlations(tool_result)
        elif tool_name == "get_patient_context":
            _render_patient_context(tool_result)
        elif tool_name in ("get_latest_labs", "get_flagged_labs", "get_biomarker_history"):
            _render_lab_data(tool_name, tool_result)
        elif tool_name == "get_body_composition_trend":
            _render_body_composition(tool_result)
        elif tool_name == "get_cpap_summary":
            _render_cpap(tool_result)
        elif tool_name == "get_weekly_overview":
            _render_weekly_overview(tool_result)
        elif tool_name == "get_activity_summary":
            _render_activity(tool_result)
        elif tool_name == "query_health_db":
            _render_sql_result(tool_input, tool_result)
        else:
            # Fallback: raw JSON
            st.json(tool_result)


def _render_knowledge_graph(result):
    """Render knowledge graph neighbors as a visual network."""
    st.markdown("##### Knowledge Graph Traversal")

    if isinstance(result, dict):
        node = result.get("node", "?")
        neighbors = result.get("neighbors", [])

        if not neighbors:
            st.info(f"No neighbors found for node: **{node}**")
            return

        # Show as a table with relationship details
        rows = []
        for n in neighbors:
            row = {
                "Neighbor": n.get("neighbor", n.get("id", "?")),
                "Relationship": n.get("relationship", n.get("predicate", "—")),
                "Direction": n.get("direction", "—"),
            }
            # Include data_support if present
            if "data_support" in n:
                ds = n["data_support"]
                if isinstance(ds, dict):
                    row["Pearson r"] = ds.get("pearson_r", "—")
                    row["Confirmed"] = "Yes" if ds.get("confirmed") else "No"
            if "lag_weeks" in n:
                row["Lag (weeks)"] = n["lag_weeks"]
            rows.append(row)

        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True, hide_index=True)

        # Visual representation using a simple node diagram
        center = node.replace("_", " ").title()
        mermaid = f"graph LR\n    CENTER[{center}]\n"
        for i, n in enumerate(neighbors[:15]):  # limit to 15 for readability
            neighbor_name = n.get("neighbor", n.get("id", f"n{i}"))
            label = neighbor_name.replace("_", " ").title()
            rel = n.get("relationship", n.get("predicate", ""))
            mermaid += f'    CENTER -->|{rel}| N{i}[{label}]\n'

        st.markdown(f"```mermaid\n{mermaid}```")


def _render_correlations(result):
    """Render correlations as a colored table."""
    st.markdown("##### Empirical Correlations (Pearson)")

    if isinstance(result, list) and len(result) > 0:
        df = pd.DataFrame(result)
        # Highlight strong correlations
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.caption(f"{len(result)} correlations from Eduardo's data")
    elif isinstance(result, dict) and "correlations" in result:
        df = pd.DataFrame(result["correlations"])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.json(result)


def _render_patient_context(result):
    """Render patient context as structured sections."""
    st.markdown("##### Clinical Briefing")

    if isinstance(result, dict):
        # Show key sections
        for key in ["goals", "active_diagnoses", "medications", "reference_ranges", "instructions"]:
            if key in result:
                with st.expander(f"📋 {key.replace('_', ' ').title()}", expanded=(key == "goals")):
                    val = result[key]
                    if isinstance(val, (list, dict)):
                        st.json(val)
                    else:
                        st.markdown(str(val))
        # Show anything else as raw JSON
        other_keys = [k for k in result if k not in ["goals", "active_diagnoses", "medications", "reference_ranges", "instructions"]]
        if other_keys:
            with st.expander("📄 Other Context"):
                st.json({k: result[k] for k in other_keys})
    else:
        st.json(result)


def _render_lab_data(tool_name, result):
    """Render lab results as a data table."""
    st.markdown("##### Lab Results")

    data = result
    if isinstance(result, dict):
        # Some tools return {"results": [...]}
        data = result.get("results", result.get("labs", result.get("history", result)))

    if isinstance(data, list) and len(data) > 0:
        df = pd.DataFrame(data)
        # Highlight flagged values
        if "flag" in df.columns:
            def highlight_flags(row):
                if row.get("flag") in ("high", "low", "below_detection"):
                    return ["background-color: #fef2f2"] * len(row)
                return [""] * len(row)
            styled = df.style.apply(highlight_flags, axis=1)
            st.dataframe(styled, use_container_width=True, hide_index=True)
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

        st.caption(f"{len(data)} result(s)")
    elif isinstance(data, dict):
        st.json(data)
    else:
        st.info("No lab data returned.")


def _render_body_composition(result):
    """Render body composition as a trend chart + table."""
    st.markdown("##### Body Composition Trend")

    data = result if isinstance(result, list) else result.get("trend", result.get("data", []))

    if isinstance(data, list) and len(data) > 0:
        df = pd.DataFrame(data)

        # Try to plot weight trend
        if "date" in df.columns and "weight_kg" in df.columns:
            chart_df = df[["date", "weight_kg"]].copy()
            chart_df["date"] = pd.to_datetime(chart_df["date"])
            chart_df = chart_df.set_index("date")
            st.line_chart(chart_df)

        st.dataframe(df, use_container_width=True, hide_index=True)
        st.caption(f"{len(data)} measurement(s)")
    else:
        st.json(result)


def _render_cpap(result):
    """Render CPAP summary with key metrics."""
    st.markdown("##### CPAP Therapy Summary")

    if isinstance(result, dict):
        # Show key metrics as columns
        cols = st.columns(4)
        metrics = [
            ("avg_usage_hours", "Avg Usage (hrs)"),
            ("avg_ahi", "Avg AHI"),
            ("compliance_pct", "Compliance %"),
            ("avg_sleep_score", "Sleep Score"),
        ]
        for i, (key, label) in enumerate(metrics):
            if key in result:
                cols[i % 4].metric(label, f"{result[key]:.1f}" if isinstance(result[key], float) else str(result[key]))

        # Show daily data if present
        daily = result.get("daily", result.get("data", []))
        if isinstance(daily, list) and len(daily) > 0:
            st.dataframe(pd.DataFrame(daily), use_container_width=True, hide_index=True)
    elif isinstance(result, list):
        st.dataframe(pd.DataFrame(result), use_container_width=True, hide_index=True)
    else:
        st.json(result)


def _render_weekly_overview(result):
    """Render weekly overview as a multi-metric table."""
    st.markdown("##### Weekly Overview")

    data = result if isinstance(result, list) else result.get("weeks", result.get("data", []))
    if isinstance(data, list) and len(data) > 0:
        df = pd.DataFrame(data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.json(result)


def _render_activity(result):
    """Render activity summary."""
    st.markdown("##### Activity Summary")

    data = result if isinstance(result, list) else result.get("months", result.get("data", []))
    if isinstance(data, list) and len(data) > 0:
        df = pd.DataFrame(data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.json(result)


def _render_sql_result(tool_input, result):
    """Render SQL query result."""
    st.markdown("##### SQL Query")
    st.code(tool_input.get("sql", ""), language="sql")

    data = result if isinstance(result, list) else result.get("rows", result.get("results", []))
    if isinstance(data, list) and len(data) > 0:
        df = pd.DataFrame(data)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.caption(f"{len(data)} row(s)")
    elif isinstance(data, dict):
        st.json(data)
    else:
        st.info("Query returned no rows.")


# ---------------------------------------------------------------------------
# Chat with Claude (tool-use loop with reasoning capture)
# ---------------------------------------------------------------------------

def chat_with_claude(client, messages, system_prompt, response_container):
    """
    Send messages to Claude, handle tool calls in a loop,
    render reasoning steps inline, and return final text.
    """
    working_messages = [dict(m) for m in messages]
    tool_trace = []  # collect all tool calls for the summary
    loop_iteration = 0

    while True:
        loop_iteration += 1

        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=system_prompt,
            tools=TOOL_DEFINITIONS,
            messages=working_messages,
        )

        assistant_content = response.content
        working_messages.append({"role": "assistant", "content": assistant_content})

        if response.stop_reason == "tool_use":
            tool_results = []

            # Show "thinking" text blocks if Claude wrote any before tool calls
            for block in assistant_content:
                if hasattr(block, "text") and block.text.strip():
                    response_container.markdown(
                        f"*💭 {block.text.strip()}*"
                    )

            # Process each tool call
            for block in assistant_content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input

                    # Execute with timing
                    t0 = time.time()
                    result_obj, result_text = execute_tool(tool_name, tool_input)
                    elapsed_ms = (time.time() - t0) * 1000

                    # Record for trace
                    tool_trace.append({
                        "step": len(tool_trace) + 1,
                        "tool": tool_name,
                        "input": tool_input,
                        "elapsed_ms": elapsed_ms,
                        "result_preview": str(result_text)[:200],
                    })

                    # Render the tool call inline
                    with response_container:
                        render_tool_call(tool_name, tool_input, result_obj, elapsed_ms)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                    })

            working_messages.append({"role": "user", "content": tool_results})
            continue

        # No more tool calls — extract final text
        final_text = ""
        for block in assistant_content:
            if hasattr(block, "text"):
                final_text += block.text

        return final_text, tool_trace


# ---------------------------------------------------------------------------
# Sidebar: Reasoning Timeline
# ---------------------------------------------------------------------------

def render_reasoning_timeline(tool_trace):
    """Render a compact timeline of tool calls in the sidebar."""
    if not tool_trace:
        return

    st.sidebar.markdown("---")
    st.sidebar.subheader("Reasoning Chain")

    total_ms = sum(t["elapsed_ms"] for t in tool_trace)
    st.sidebar.caption(f"{len(tool_trace)} tool call(s) — {total_ms:.0f}ms total")

    for step in tool_trace:
        meta = TOOL_META.get(step["tool"], {"icon": "🔧", "label": step["tool"], "category": "database"})
        cat_color = CATEGORY_COLORS.get(meta["category"], "#6b7280")

        st.sidebar.markdown(
            f'{step["step"]}. {meta["icon"]} **{meta["label"]}** '
            f'<span style="color:{cat_color};font-size:0.8em;">({step["elapsed_ms"]:.0f}ms)</span>',
            unsafe_allow_html=True,
        )

        # Show brief input summary
        if step["input"]:
            brief = json.dumps(step["input"], ensure_ascii=False)
            if len(brief) > 60:
                brief = brief[:57] + "..."
            st.sidebar.caption(f"  → {brief}")


# ---------------------------------------------------------------------------
# Streamlit App
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(
        page_title="Health Agent",
        page_icon="🩺",
        layout="wide",
    )

    # Custom CSS for better reasoning display
    st.markdown("""
    <style>
    /* Tool call expanders */
    .streamlit-expanderHeader {
        background-color: #f8fafc;
        border-left: 3px solid #6366f1;
        font-size: 0.9em;
    }
    /* Reasoning chain in sidebar */
    .sidebar .element-container {
        margin-bottom: 0.2rem;
    }
    </style>
    """, unsafe_allow_html=True)

    # --- Sidebar ---
    with st.sidebar:
        st.title("🩺 Health Agent")
        st.caption("Clinical analytics for Eduardo Crivelli")
        st.divider()

        # API key handling
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            api_key = st.text_input("Anthropic API Key", type="password")
            if not api_key:
                st.warning("Enter your API key to start chatting.")
                st.stop()

        physician_mode = st.toggle("Physician mode", value=False,
                                    help="Technical language, raw values, PMID citations")

        show_raw_json = st.toggle("Show raw JSON", value=False,
                                   help="Show raw API responses alongside formatted data")

        st.divider()

        if st.button("Clear conversation"):
            st.session_state.messages = []
            st.session_state.traces = []
            st.rerun()

        st.divider()
        st.caption("Available tools: 12 health data tools")
        with st.expander("Tool list"):
            for td in TOOL_DEFINITIONS:
                meta = TOOL_META.get(td["name"], {"icon": "🔧", "label": td["name"], "category": "database"})
                cat_color = CATEGORY_COLORS.get(meta["category"], "#6b7280")
                st.markdown(
                    f'{meta["icon"]} **{td["name"]}** '
                    f'<span style="background-color:{cat_color};color:white;padding:1px 6px;'
                    f'border-radius:8px;font-size:0.7em;">{meta["category"]}</span>',
                    unsafe_allow_html=True,
                )
                st.caption(td["description"][:100] + ("..." if len(td["description"]) > 100 else ""))

    # --- System prompt ---
    system_prompt = load_system_prompt()
    if physician_mode:
        system_prompt += (
            "\n\n## Physician Mode (active)\n"
            "Use technical medical language. Include raw values with SI units. "
            "Reference PMIDs inline. Show knowledge graph paths. "
            "Structure: Assessment → Data → Mechanism → Evidence → Recommendation. "
            "Output for Dra. Mariza Matheus Crivelli's review."
        )

    # --- Chat history ---
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "traces" not in st.session_state:
        st.session_state.traces = []

    # Display chat history
    for i, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            # If this is an assistant message with tool trace, render the trace first
            if msg["role"] == "assistant" and i < len(st.session_state.traces) * 2 + 1:
                trace_idx = i // 2  # approximate mapping
                if trace_idx < len(st.session_state.traces):
                    trace = st.session_state.traces[trace_idx]
                    if trace:
                        for step in trace:
                            meta = TOOL_META.get(step["tool"], {"icon": "🔧", "label": step["tool"]})
                            st.markdown(
                                f'<small>{meta["icon"]} <b>{meta["label"]}</b> ({step["elapsed_ms"]:.0f}ms)</small>',
                                unsafe_allow_html=True,
                            )
            st.markdown(msg["display"])

    # Show last reasoning timeline in sidebar
    if st.session_state.traces:
        last_trace = st.session_state.traces[-1]
        render_reasoning_timeline(last_trace)

    # --- Chat input ---
    if prompt := st.chat_input("Ask about your health data..."):
        # Show user message
        st.session_state.messages.append({"role": "user", "display": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Build API messages
        api_messages = []
        for msg in st.session_state.messages:
            api_messages.append({
                "role": msg["role"],
                "content": msg["display"],
            })

        # Get Claude's response
        client = anthropic.Anthropic(api_key=api_key)

        with st.chat_message("assistant"):
            response_container = st.container()

            with st.spinner("Thinking..."):
                try:
                    response_text, tool_trace = chat_with_claude(
                        client, api_messages, system_prompt, response_container
                    )

                    # Render final response
                    if tool_trace:
                        response_container.markdown("---")
                    response_container.markdown(response_text)

                    # Store message and trace
                    st.session_state.messages.append({
                        "role": "assistant",
                        "display": response_text,
                    })
                    st.session_state.traces.append(tool_trace)

                    # Update sidebar with reasoning timeline
                    render_reasoning_timeline(tool_trace)

                except anthropic.AuthenticationError:
                    st.error("Invalid API key. Please check your key and try again.")
                except anthropic.RateLimitError:
                    st.error("Rate limit reached. Please wait a moment and try again.")
                except Exception as e:
                    st.error(f"Error: {e}")


if __name__ == "__main__":
    main()
