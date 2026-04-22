"""
Evidence caching tool for the Health MCP Server.

Tools:
  - search_and_cache_evidence: Searches PubMed via external MCP, caches
    results in citations.json, and logs searches to evidence_log.md.

Design note: This is the one write-capable tool in the server. It only
writes to 2_health_knowledge/evidence/ (append-only), never to health.db.
"""

import json
import os
from datetime import datetime


def _evidence_dir():
    """Resolve path to evidence/ directory relative to project root."""
    mcp_server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(os.path.dirname(mcp_server_dir))
    return os.path.join(project_root, "2_health_knowledge", "evidence")


def _load_citations():
    """Load the citations cache."""
    citations_path = os.path.join(_evidence_dir(), "citations.json")
    if not os.path.exists(citations_path):
        return {
            "_schema_version": "1.0",
            "_description": "Cache of PubMed articles cited in agent recommendations.",
            "_last_updated": None,
            "_total_articles": 0,
            "citations": {},
        }
    with open(citations_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_citations(data):
    """Save the citations cache."""
    citations_path = os.path.join(_evidence_dir(), "citations.json")
    os.makedirs(os.path.dirname(citations_path), exist_ok=True)
    data["_last_updated"] = datetime.utcnow().strftime("%Y-%m-%d")
    data["_total_articles"] = len(data.get("citations", {}))
    with open(citations_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _append_evidence_log(query, context, results):
    """Append a timestamped entry to evidence_log.md."""
    log_path = os.path.join(_evidence_dir(), "evidence_log.md")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    entry = [
        "",
        "---",
        "",
        f"## {datetime.utcnow().strftime('%Y-%m-%d')} — Agent-triggered search",
        "",
        f"**Timestamp:** {timestamp}",
        f"**Query:** {query}",
    ]
    if context:
        entry.append(f"**Clinical context:** {context}")
    entry.append("")

    if results:
        entry.append(f"**Results:** {len(results)} articles found")
        entry.append("")
        for r in results:
            pmid = r.get("pmid", "?")
            title = r.get("title", "Unknown")
            entry.append(f"- PMID:{pmid} — {title}")
    else:
        entry.append("**Results:** No new articles found")

    entry.append("")

    with open(log_path, "a", encoding="utf-8") as f:
        f.write("\n".join(entry))


def search_and_cache_evidence(
    query,
    clinical_context=None,
    max_results=5,
    search_results=None,
):
    """
    Cache PubMed search results and log the search.

    This tool is designed to work in two modes:

    1. **Standalone mode** (when the MCP server has access to PubMed tools):
       The agent calls PubMed search first, then passes the results here
       for caching via the `search_results` parameter.

    2. **Passthrough mode** (when called directly):
       Returns instructions for the agent to perform the search and call
       back with results.

    Parameters:
        query: PubMed search query string.
        clinical_context: Optional description of why this search was
                          triggered (for the evidence log).
        max_results: Maximum number of articles to cache (default 5).
        search_results: List of article dicts from a PubMed search,
                        each with keys: pmid, title, journal, year,
                        study_type, key_finding, relevance,
                        clinical_topics. If None, returns instructions.

    Returns:
        {"cached": int, "already_known": int, "new_citations": [...]}
        or {"action_required": "..."} if search_results is None.
    """
    if search_results is None:
        return {
            "action_required": "search_pubmed_first",
            "instructions": (
                "This tool caches PubMed results but does not search directly. "
                "Please: (1) Search PubMed using the search_articles tool with "
                f"query '{query}', max_results={max_results}. "
                "(2) For each result, extract: pmid, title, journal, year, "
                "study_type, key_finding, relevance, clinical_topics. "
                "(3) Call search_and_cache_evidence again with search_results "
                "containing the extracted articles."
            ),
            "query": query,
            "max_results": max_results,
        }

    # Load existing cache
    data = _load_citations()
    citations = data.get("citations", {})

    new_articles = []
    already_known = 0

    for article in search_results[:max_results]:
        pmid = str(article.get("pmid", ""))
        if not pmid:
            continue

        if pmid in citations:
            already_known += 1
            continue

        # Add new citation
        citation_entry = {
            "pmid": pmid,
            "doi": article.get("doi", ""),
            "title": article.get("title", ""),
            "journal": article.get("journal", ""),
            "year": article.get("year"),
            "study_type": article.get("study_type", ""),
            "key_finding": article.get("key_finding", ""),
            "relevance": article.get("relevance", ""),
            "clinical_topics": article.get("clinical_topics", []),
            "cached_at": datetime.utcnow().isoformat() + "Z",
            "cached_via": "search_and_cache_evidence",
        }
        citations[pmid] = citation_entry
        new_articles.append(citation_entry)

    # Save if we added anything
    if new_articles:
        data["citations"] = citations
        _save_citations(data)

    # Log the search
    _append_evidence_log(query, clinical_context, new_articles)

    return {
        "cached": len(new_articles),
        "already_known": already_known,
        "total_in_cache": len(citations),
        "new_citations": [
            {"pmid": a["pmid"], "title": a["title"], "year": a.get("year")}
            for a in new_articles
        ],
    }
