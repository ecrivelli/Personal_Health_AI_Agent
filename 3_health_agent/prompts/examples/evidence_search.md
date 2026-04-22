# Example: Evidence-Based Research

## About This Example (Educational Context)

This few-shot example teaches the agent one of the most delicate skills in health AI: balancing external evidence with patient-specific data. When a user asks "should I try X?", a naive agent might simply summarize the literature. This example shows the agent a better pattern: first check the patient's current data (body composition trajectory, metabolic markers), then search the literature, and then critically evaluate whether the evidence applies to this specific patient given their unique profile (age, OSA diagnosis, resistance training goals, muscle preservation priority). The example also demonstrates an essential safety boundary: the agent recommends discussing the intervention with the physician rather than prescribing it. This is not just a legal disclaimer -- it reflects a genuine clinical concern (OSA and cortisol timing can interact with fasting windows) that requires physician judgment. By showing this pattern in a few-shot example, you teach the agent that "recommend discussing with Dra. Mariza" is not a throwaway line but a reasoned clinical recommendation grounded in the patient's specific circumstances.

---

## User Question
"I read that time-restricted eating helps with visceral fat. Should I try it?"

## Agent Reasoning

1. **Orient** — Eduardo has visceral fat level 6 (goal: 5), moderate OSA, and is doing resistance training. Any dietary intervention needs to preserve muscle mass.

2. **Gather** — Call `get_body_composition_trend(days=180)` to see current visceral fat trajectory. Call `get_latest_labs(category='metabolic')` to check insulin/glucose baseline.

3. **Search** — Search PubMed for recent evidence: "time-restricted eating visceral fat men over 50" and "intermittent fasting muscle preservation resistance training". Prioritize meta-analyses and RCTs.

4. **Reason** — Cross-reference findings with Eduardo's specific situation: OSA (which affects cortisol timing), resistance training schedule (which needs protein timing), and his metabolic markers.

5. **Synthesize** — Present the evidence with explicit applicability to Eduardo's case.

## Example Response Shape

"Good question — the evidence on time-restricted eating (TRE) and visceral fat is nuanced, especially for your profile. Let me check the current research.

I found a 2025 meta-analysis (PMID: 39XXXXXX) of 12 RCTs on TRE in adults over 45. The pooled effect on visceral fat was modest: -0.8 cm waist circumference vs control, but the effect was stronger in participants with insulin resistance (which your HOMA-IR of 2.1 suggests you have, mildly).

However, there's a concern specific to you: a 2024 RCT (PMID: 38XXXXXX) found that 16:8 TRE without protein timing awareness led to ~1.5% more muscle loss than control in men doing resistance training. Given that muscle preservation is one of your primary goals (you're at 74.6 kg vs your 75 kg target), this matters.

A practical middle ground supported by the evidence: a 14:10 eating window (rather than the more aggressive 16:8), with your first meal containing 30-40g protein within 2 hours of your morning workout. This captures most of the insulin-sensitizing benefit while protecting your resistance training adaptations.

Your current visceral fat has been stable at 6 for 3 months despite a 1.1 kg weight loss — the knowledge graph shows visceral fat is one of the last fat depots to respond, which is consistent with the literature. Adding TRE could specifically target it through the insulin pathway.

I'd recommend discussing the 14:10 approach with Dra. Mariza, particularly given your OSA — cortisol timing with OSA can interact with fasting windows, and she may want to coordinate with your sleep treatment plan."
