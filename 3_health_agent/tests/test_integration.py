#!/usr/bin/env python3
"""
Integration Test Suite for the Health MCP Server.

Tests all 13 tools end-to-end against the real database and knowledge
graph. Does NOT require an API key — tests the tool layer directly.

Usage:
    python test_integration.py              # Run all tests
    python test_integration.py -v           # Verbose output
    python test_integration.py TestName     # Run specific test

Exit codes:
    0 — all tests passed
    1 — failures present
"""

import json
import os
import sys
import unittest

# Add mcp_server to path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
AGENT_ROOT = os.path.dirname(SCRIPT_DIR)
MCP_DIR = os.path.join(AGENT_ROOT, "mcp_server")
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
from tools.lab_tools import (
    get_latest_labs,
    get_flagged_labs,
    get_biomarker_history,
)
from tools.knowledge_graph import (
    get_knowledge_graph_neighbors,
    get_correlations,
)
from tools.evidence import search_and_cache_evidence


class TestToolReturnsJSON(unittest.TestCase):
    """Every tool must return a dict that is JSON-serializable."""

    def _assert_json_dict(self, result, tool_name):
        self.assertIsInstance(result, dict, f"{tool_name} did not return dict")
        try:
            json.dumps(result, default=str, ensure_ascii=False)
        except (TypeError, ValueError) as e:
            self.fail(f"{tool_name} returned non-JSON-serializable data: {e}")

    def test_get_patient_context(self):
        r = get_patient_context()
        self._assert_json_dict(r, "get_patient_context")
        # Should have status key
        self.assertIn("status", r)

    def test_query_health_db_select(self):
        r = query_health_db("SELECT COUNT(*) as n FROM body_composition")
        self._assert_json_dict(r, "query_health_db")
        self.assertIn("rows", r)
        self.assertGreater(r["row_count"], 0)

    def test_query_health_db_rejects_drop(self):
        r = query_health_db("DROP TABLE body_composition")
        self.assertIn("error", r)
        self.assertIn("read-only", r["error"].lower())

    def test_query_health_db_rejects_insert(self):
        r = query_health_db("INSERT INTO body_composition VALUES (1)")
        self.assertIn("error", r)

    def test_query_health_db_rejects_delete(self):
        r = query_health_db("DELETE FROM body_composition")
        self.assertIn("error", r)

    def test_query_health_db_rejects_update(self):
        r = query_health_db("UPDATE body_composition SET weight_kg = 0")
        self.assertIn("error", r)

    def test_get_body_composition_trend(self):
        r = get_body_composition_trend(30)
        self._assert_json_dict(r, "get_body_composition_trend")
        self.assertIn("rows", r)
        # Should have expected columns in each row
        if r["row_count"] > 0:
            row = r["rows"][0]
            for col in ["date", "weight_kg", "body_fat_pct", "visceral_fat", "muscle_mass_kg"]:
                self.assertIn(col, row, f"Missing column {col}")

    def test_get_cpap_summary(self):
        r = get_cpap_summary(30)
        self._assert_json_dict(r, "get_cpap_summary")
        self.assertIn("rows", r)
        self.assertIn("compliance_pct", r)
        self.assertIn("avg_ahi", r)

    def test_get_latest_labs_all(self):
        r = get_latest_labs()
        self._assert_json_dict(r, "get_latest_labs")
        self.assertIn("rows", r)
        self.assertGreater(r["row_count"], 0, "Expected at least some lab results")

    def test_get_latest_labs_by_category(self):
        r = get_latest_labs(category="metabolic")
        self._assert_json_dict(r, "get_latest_labs(metabolic)")
        self.assertIn("rows", r)

    def test_get_flagged_labs(self):
        r = get_flagged_labs()
        self._assert_json_dict(r, "get_flagged_labs")
        self.assertIn("rows", r)
        # Every flagged result should have a non-normal flag
        for row in r["rows"]:
            self.assertIn(row["flag"], ["high", "low", "below_detection"])

    def test_get_biomarker_history_existing(self):
        r = get_biomarker_history("Glicose")
        self._assert_json_dict(r, "get_biomarker_history")
        if "error" not in r:
            self.assertIn("rows", r)
            self.assertGreater(r["row_count"], 0)
            self.assertIn("min", r)
            self.assertIn("max", r)

    def test_get_biomarker_history_nonexistent(self):
        r = get_biomarker_history("NonexistentBiomarker12345")
        self._assert_json_dict(r, "get_biomarker_history(nonexistent)")
        self.assertIn("error", r)
        self.assertIn("similar_biomarkers", r)

    def test_get_weekly_overview(self):
        r = get_weekly_overview(4)
        self._assert_json_dict(r, "get_weekly_overview")
        self.assertIn("rows", r)

    def test_get_activity_summary(self):
        r = get_activity_summary(3)
        self._assert_json_dict(r, "get_activity_summary")
        self.assertIn("rows", r)

    def test_get_sleep_study_results(self):
        r = get_sleep_study_results()
        self._assert_json_dict(r, "get_sleep_study_results")
        self.assertIn("rows", r)

    def test_get_knowledge_graph_neighbors_existing(self):
        r = get_knowledge_graph_neighbors("visceral_fat")
        self._assert_json_dict(r, "get_knowledge_graph_neighbors")
        self.assertNotIn("error", r)
        self.assertGreater(r["neighbor_count"], 0)
        # Check neighbor structure
        n = r["neighbors"][0]
        for key in ["node", "relationship", "direction", "strength"]:
            self.assertIn(key, n, f"Missing key {key} in neighbor")

    def test_get_knowledge_graph_neighbors_nonexistent(self):
        r = get_knowledge_graph_neighbors("nonexistent_node_xyz")
        self._assert_json_dict(r, "get_knowledge_graph_neighbors(nonexistent)")
        self.assertIn("error", r)
        self.assertIn("total_nodes", r)

    def test_get_correlations(self):
        r = get_correlations()
        self._assert_json_dict(r, "get_correlations")
        self.assertIn("correlations", r)
        self.assertGreater(r["count"], 0)
        self.assertIn("strongest_positive", r)
        self.assertIn("strongest_negative", r)
        # Check correlation structure
        c = r["correlations"][0]
        for key in ["label", "r", "n", "variables"]:
            self.assertIn(key, c)

    def test_search_and_cache_evidence_without_results(self):
        r = search_and_cache_evidence(query="test query")
        self._assert_json_dict(r, "search_and_cache_evidence(no results)")
        self.assertEqual(r.get("action_required"), "search_pubmed_first")


class TestClinicalScenarios(unittest.TestCase):
    """
    Scenario-based tests that verify the tools return enough data
    for the agent to perform clinical reasoning.
    """

    def test_scenario_insulin_sensitivity(self):
        """Scenario 1: How is my insulin sensitivity trending?"""
        # Agent would call get_latest_labs(category="metabolic")
        labs = get_latest_labs(category="metabolic")
        self.assertNotIn("error", labs)
        # Should contain HOMA-IR related biomarkers
        biomarkers = [r["biomarker"] for r in labs["rows"]]
        # At minimum, glucose and insulin should be present
        self.assertTrue(
            any("glico" in b.lower() or "gluco" in b.lower() or "glicose" in b.lower()
                for b in biomarkers),
            f"No glucose marker found in metabolic labs: {biomarkers}"
        )

    def test_scenario_body_composition_trends(self):
        """Scenario 3: Body composition trends for 90 days."""
        r = get_body_composition_trend(days=90)
        self.assertNotIn("error", r)
        # Should have data points
        self.assertGreater(r["row_count"], 0)

    def test_scenario_mechanism_question(self):
        """Scenario 4: Why does sleep apnea affect insulin resistance?"""
        # Agent traces: OSA -> insulin_resistance
        osa = get_knowledge_graph_neighbors("obstructive_sleep_apnea")
        self.assertNotIn("error", osa)
        # Should find insulin_resistance as a neighbor
        neighbor_nodes = [n["node"] for n in osa["neighbors"]]
        self.assertIn("insulin_resistance", neighbor_nodes,
                       "Expected insulin_resistance as neighbor of OSA")

    def test_scenario_cross_domain_reasoning(self):
        """Scenario 6: Cross-domain data available for synthesis."""
        # Agent needs data from multiple domains
        labs = get_latest_labs()
        body = get_body_composition_trend(30)
        cpap = get_cpap_summary(30)
        corr = get_correlations()

        # All should return data without errors
        for name, r in [("labs", labs), ("body", body), ("cpap", cpap), ("corr", corr)]:
            self.assertNotIn("error", r, f"{name} returned error: {r.get('error')}")

    def test_scenario_knowledge_graph_enrichment(self):
        """Verify graph edges have data_support and lag_weeks."""
        # Load graph directly to check enrichment
        graph_path = os.path.join(
            AGENT_ROOT, "..", "2_health_knowledge", "knowledge_graph", "graph.json"
        )
        with open(graph_path) as f:
            graph = json.load(f)

        edges_with_data_support = sum(
            1 for e in graph["edges"] if "data_support" in e
        )
        edges_with_lag = sum(
            1 for e in graph["edges"] if "lag_weeks" in e
        )
        self.assertGreater(edges_with_data_support, 0,
                           "No edges have data_support")
        self.assertGreater(edges_with_lag, 0,
                           "No edges have lag_weeks")

    def test_scenario_osi_ai_context_populated(self):
        """Verify the OSI ai_context has real content."""
        import yaml
        osi_path = os.path.join(
            AGENT_ROOT, "..", "2_health_knowledge", "osi_semantic_model.yaml"
        )
        with open(osi_path) as f:
            d = yaml.safe_load(f)
        ai = d["semantic_model"]["ai_context"]

        self.assertIsNotNone(ai.get("generated_at"))
        self.assertIn("tool_mapping", ai)
        self.assertIn("reasoning_patterns", ai)
        self.assertGreater(len(ai["reasoning_patterns"]), 8)
        self.assertIn("PATIENT CONTEXT", ai.get("instructions", ""))


if __name__ == "__main__":
    unittest.main()
