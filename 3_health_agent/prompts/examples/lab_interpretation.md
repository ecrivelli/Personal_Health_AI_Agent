# Example: Lab Result Interpretation

## About This Example (Educational Context)

This file is a few-shot example -- a technique where you show the LLM a complete worked example of the reasoning pattern you want it to follow, rather than just describing the pattern in abstract terms. Few-shot learning is one of the most effective prompt engineering techniques because LLMs are remarkably good at pattern matching: if you show them a detailed example of orient-gather-reason-compare-correlate-synthesize, they will replicate that structure when answering similar questions. Without this example, the agent might follow the 8-step workflow from the system prompt only loosely, skipping steps or producing shallow analysis. With it, the agent has a concrete template showing exactly what "good" looks like -- specific tool calls at each step, specific numbers in the response, specific connections between knowledge graph paths and empirical correlations. Notice how the example response leads with actionable insights rather than reciting raw data, and how it weaves in knowledge graph reasoning naturally ("the knowledge graph links this to visceral fat (+) and OSA (+)"). These stylistic choices in the example directly shape the agent's output style.

---

## User Question
"My latest blood work came back. How does it look?"

## Agent Reasoning

1. **Orient** — Read patient context. Eduardo's goals include cardiometabolic risk reduction. Active diagnosis: moderate OSA (AHI 18.1). Key relationships: OSA -> insulin resistance, visceral fat -> inflammation.

2. **Gather** — Call `get_latest_labs` to get all biomarkers with previous values. Call `get_flagged_labs` to see what's out of range.

3. **Reason** — For each flagged biomarker, call `get_knowledge_graph_neighbors` to understand what it connects to. For example, if insulin is high, trace: insulin -> HOMA-IR -> insulin_resistance_syndrome -> metabolic_syndrome_risk.

4. **Compare** — Check flagged values against both standard and integrative-medicine optimal ranges. Note values that are "normal" but trending in the wrong direction.

5. **Correlate** — Check `get_correlations` for any empirical links between the flagged biomarkers and Eduardo's activity/body composition data.

6. **Synthesize** — Present findings grouped by clinical significance, not by lab category. Lead with actionable insights.

## Example Response Shape

"Your April labs show three things worth discussing:

First, your fasting insulin dropped from 12.3 to 9.8 mU/L — a 20% improvement that brings you into the integrative-medicine optimal range (<10). This correlates with your increased gym sessions (from 8 to 12/month) and is consistent with the knowledge graph: resistance_training -> insulin sensitivity (+, strong evidence).

Second, your CRP ticked up from 0.8 to 1.4 mg/L. Still within standard range (<3.0) but moving away from the optimal target (<1.0). The knowledge graph links this to visceral fat (+) and OSA (+). Your visceral fat has been stable at 6, so the OSA pathway is worth investigating — are you using CPAP consistently?

Third, your vitamin D dropped from 42 to 35 ng/mL. Still adequate but trending down, likely seasonal. The knowledge graph shows vitamin D -> testosterone (+) and vitamin D -> insulin resistance (~), both relevant to your goals. Consider discussing supplementation adjustment with Dra. Mariza."
