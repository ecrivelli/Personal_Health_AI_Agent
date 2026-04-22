"""
Knowledge graph tools for the Health MCP Server.

Tools:
  - get_knowledge_graph_neighbors: physiological connections for a node
  - get_correlations: empirical Pearson correlations from Eduardo's data
"""

import json
import os


def _knowledge_graph_dir():
    """Resolve path to knowledge_graph/ directory relative to project root."""
    mcp_server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(os.path.dirname(mcp_server_dir))
    return os.path.join(project_root, "2_health_knowledge", "knowledge_graph")


def _load_graph():
    """Load the knowledge graph JSON."""
    graph_path = os.path.join(_knowledge_graph_dir(), "graph.json")
    if not os.path.exists(graph_path):
        raise FileNotFoundError("Knowledge graph not found at " + graph_path)
    with open(graph_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_knowledge_graph_neighbors(node):
    """
    Find all nodes connected to the given node in the physiological
    knowledge graph, with relationship type, direction of effect,
    strength, mechanism, and evidence level.
    """
    try:
        graph = _load_graph()
    except Exception as e:
        return {"error": str(e)}

    # Nodes is a dict keyed by node ID
    raw_nodes = graph.get("nodes")
    if raw_nodes is None:
        raw_nodes = {}

    if isinstance(raw_nodes, dict):
        node_id_set = set(raw_nodes.keys())
    else:
        # fallback for list format
        node_id_set = set()
        for n in raw_nodes:
            if isinstance(n, dict):
                node_id_set.add(n.get("id", ""))
            else:
                node_id_set.add(str(n))

    if node not in node_id_set:
        suggestions = sorted([nid for nid in node_id_set if node.lower() in nid.lower()])
        return {
            "error": "Node '" + node + "' not found in knowledge graph.",
            "available_nodes_matching": suggestions[:10],
            "total_nodes": len(node_id_set),
        }

    neighbors = []
    for edge in graph.get("edges", []):
        neighbor_entry = None
        if edge["source"] == node:
            neighbor_entry = {
                "node": edge["target"],
                "relationship": edge.get("relationship"),
                "direction": edge.get("direction_of_effect"),
                "strength": edge.get("prior_strength"),
                "mechanism": edge.get("mechanism"),
                "evidence_level": edge.get("evidence_level"),
            }
        elif edge["target"] == node:
            neighbor_entry = {
                "node": edge["source"],
                "relationship": edge.get("relationship"),
                "direction": edge.get("direction_of_effect"),
                "strength": edge.get("prior_strength"),
                "mechanism": edge.get("mechanism"),
                "evidence_level": edge.get("evidence_level"),
            }

        if neighbor_entry:
            neighbors.append(neighbor_entry)

    return {
        "node": node,
        "neighbors": neighbors,
        "neighbor_count": len(neighbors),
    }


def get_correlations():
    """
    Return all empirical Pearson correlations computed from Eduardo's data.
    """
    corr_path = os.path.join(_knowledge_graph_dir(), "correlations.json")
    if not os.path.exists(corr_path):
        return {"error": "Correlations file not found at " + corr_path}

    with open(corr_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    correlations = []
    for label, data in raw.items():
        correlations.append({
            "label": label,
            "r": data.get("r"),
            "n": data.get("n"),
            "variables": data.get("variables", []),
        })

    correlations.sort(key=lambda x: abs(x["r"] or 0), reverse=True)

    strongest_pos = None
    strongest_neg = None
    if correlations:
        strongest_pos = max(correlations, key=lambda x: x["r"] or 0)
        strongest_neg = min(correlations, key=lambda x: x["r"] or 0)

    return {
        "correlations": correlations,
        "count": len(correlations),
        "strongest_positive": {"label": strongest_pos["label"], "r": strongest_pos["r"]} if strongest_pos else None,
        "strongest_negative": {"label": strongest_neg["label"], "r": strongest_neg["r"]} if strongest_neg else None,
    }
