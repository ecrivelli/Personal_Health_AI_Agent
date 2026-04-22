"""
Health MCP Server — Entry Point

Exposes Eduardo's health data warehouse and knowledge layer as
structured MCP tools for any Claude-based agent.

Usage:
    python server.py

The server communicates via stdio transport (stdin/stdout).
"""

import json
import os
import asyncio
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

# ---------------------------------------------------------------------------
# Tool module imports
# ---------------------------------------------------------------------------
from tools.patient_context import get_patient_context
from tools.database import (
    query_health_db,
    get_body_composition_trend,
    get_cpap_summary,
    get_weekly_overview,
    get_activity_summary,
    get_sleep_study_results,
)
from tools.lab_tools import (
    get_latest_labs,
    get_flagged_labs,
    get_biomarker_history,
)
from tools.knowledge_graph import (
    get_knowledge_graph_neighbors,
    get_correlations,
)
from tools.evidence import (
    search_and_cache_evidence,
)

# ---------------------------------------------------------------------------
# Server configuration
# ---------------------------------------------------------------------------
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

with open(CONFIG_PATH, "r", encoding="utf-8") as _f:
    _config = json.load(_f)

server = Server(_config["name"])

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS = [
    Tool(
        name="get_patient_context",
        description=(
            "Returns the OSI semantic model's ai_context block — a comprehensive "
            "clinical briefing including goals, active diagnoses, physiological "
            "relationships, empirical correlations, and reference ranges. "
            "Call this first in any new conversation."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
    Tool(
        name="query_health_db",
        description=(
            "Execute a read-only SQL query against health.db. Returns JSON rows "
            "(max 500). Use for ad-hoc questions when no named tool fits. "
            "Write operations (INSERT, UPDATE, DELETE, DROP) are rejected."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "SQL SELECT query to execute.",
                }
            },
            "required": ["sql"],
        },
    ),
    Tool(
        name="get_body_composition_trend",
        description=(
            "Get body composition trend over the last N days: weight, body fat %, "
            "visceral fat, muscle mass, and BMR."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "description": "Number of days to look back (default 30).",
                    "default": 30,
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="get_cpap_summary",
        description=(
            "Get CPAP therapy summary for the last N days: usage hours, AHI, "
            "sleep score, compliance rate, and average AHI."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "description": "Number of days to look back (default 30).",
                    "default": 30,
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="get_latest_labs",
        description=(
            "Get the latest value for each biomarker, with previous value and delta. "
            "Optionally filter by category (e.g., 'hormones', 'lipids', 'metabolic')."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": (
                        "Optional category filter: hormones, lipids, metabolic, "
                        "hepatic, renal, hematology, inflammatory, thyroid, vitamins, etc."
                    ),
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="get_flagged_labs",
        description=(
            "Get all lab results where the value is out of reference range "
            "(flagged as high, low, or below_detection), ordered by date descending."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
    Tool(
        name="get_knowledge_graph_neighbors",
        description=(
            "Find all nodes connected to the given node in the physiological "
            "knowledge graph, with relationship type, direction of effect, "
            "strength, mechanism, and evidence level. Use snake_case node IDs "
            "(e.g., 'visceral_fat', 'testosterone', 'osa', 'insulin_resistance')."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "node": {
                    "type": "string",
                    "description": "Node identifier in snake_case.",
                }
            },
            "required": ["node"],
        },
    ),
    # --- Phase 1b tools ---
    Tool(
        name="get_biomarker_history",
        description=(
            "Get the full history for a specific biomarker across all test dates. "
            "Use the exact Portuguese name as stored in the database "
            "(e.g., 'Testosterona Total', 'Glicose', 'Colesterol Total'). "
            "Returns all values with dates, units, and flags."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "biomarker_name": {
                    "type": "string",
                    "description": "Exact biomarker name (Portuguese).",
                }
            },
            "required": ["biomarker_name"],
        },
    ),
    Tool(
        name="get_weekly_overview",
        description=(
            "Get a cross-domain weekly summary combining steps, stress, sleep score, "
            "sleep duration, floors climbed, and body composition averages."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "weeks": {
                    "type": "integer",
                    "description": "Number of weeks to look back (default 4).",
                    "default": 4,
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="get_activity_summary",
        description=(
            "Get monthly activity counts by type (walking, strength training, etc.) "
            "for the last N months."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "months": {
                    "type": "integer",
                    "description": "Number of months to look back (default 3).",
                    "default": 3,
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="get_sleep_study_results",
        description=(
            "Get all polysomnography / sleep study results including AHI, SpO2 nadir, "
            "sleep architecture, and microarousal index."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
    Tool(
        name="get_correlations",
        description=(
            "Get all 29 empirical Pearson correlations computed from Eduardo's actual data. "
            "These show what really happened vs. what the knowledge graph predicts should happen. "
            "Sorted by absolute r value. Use to validate or challenge physiological hypotheses."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
    # --- Phase 3: Evidence tool ---
    Tool(
        name="search_and_cache_evidence",
        description=(
            "Cache PubMed search results locally and log the search. "
            "Call this AFTER searching PubMed with the search_articles tool. "
            "Pass the search results as search_results parameter. "
            "If called without search_results, returns instructions for the agent."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The PubMed search query that was used.",
                },
                "clinical_context": {
                    "type": "string",
                    "description": "Why this search was triggered (for the evidence log).",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum articles to cache (default 5).",
                    "default": 5,
                },
                "search_results": {
                    "type": "array",
                    "description": (
                        "Array of article objects from PubMed search, each with: "
                        "pmid, title, journal, year, study_type, key_finding, "
                        "relevance, clinical_topics."
                    ),
                    "items": {"type": "object"},
                },
            },
            "required": ["query"],
        },
    ),
]

# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

TOOL_DISPATCH = {
    "get_patient_context": lambda args: get_patient_context(),
    "query_health_db": lambda args: query_health_db(args["sql"]),
    "get_body_composition_trend": lambda args: get_body_composition_trend(
        days=args.get("days", 30)
    ),
    "get_cpap_summary": lambda args: get_cpap_summary(
        days=args.get("days", 30)
    ),
    "get_latest_labs": lambda args: get_latest_labs(
        category=args.get("category")
    ),
    "get_flagged_labs": lambda args: get_flagged_labs(),
    "get_knowledge_graph_neighbors": lambda args: get_knowledge_graph_neighbors(
        node=args["node"]
    ),
    # Phase 1b
    "get_biomarker_history": lambda args: get_biomarker_history(
        biomarker_name=args["biomarker_name"]
    ),
    "get_weekly_overview": lambda args: get_weekly_overview(
        weeks=args.get("weeks", 4)
    ),
    "get_activity_summary": lambda args: get_activity_summary(
        months=args.get("months", 3)
    ),
    "get_sleep_study_results": lambda args: get_sleep_study_results(),
    "get_correlations": lambda args: get_correlations(),
    # Phase 3
    "search_and_cache_evidence": lambda args: search_and_cache_evidence(
        query=args["query"],
        clinical_context=args.get("clinical_context"),
        max_results=args.get("max_results", 5),
        search_results=args.get("search_results"),
    ),
}


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return all registered tools."""
    return TOOLS


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Dispatch a tool call and return JSON results."""
    handler = TOOL_DISPATCH.get(name)
    if not handler:
        result = {"error": f"Unknown tool: {name}"}
    else:
        try:
            result = handler(arguments or {})
        except Exception as e:
            result = {"error": str(e)}

    return [TextContent(type="text", text=json.dumps(result, default=str, ensure_ascii=False))]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
