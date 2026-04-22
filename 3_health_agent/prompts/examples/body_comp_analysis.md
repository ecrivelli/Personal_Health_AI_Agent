# Example: Body Composition Trend Analysis

## About This Example (Educational Context)

This few-shot example teaches the agent a particularly important skill: cross-domain reasoning. The user asks a simple question about weight loss, but a good answer requires connecting body composition data with activity patterns, sleep quality, and knowledge graph pathways. Notice how the example response does not just report numbers from one tool -- it calls `get_body_composition_trend`, `get_weekly_overview`, and `get_activity_summary`, then weaves the results into a narrative that traces causal chains across domains (gym frequency -> muscle mass -> BMR -> fat loss; sleep quality -> cortisol -> visceral fat). The specific numbers matter in few-shot examples. Vague examples produce vague outputs. By showing the agent responses with exact values ("fat mass: 17.8 -> 17.1 kg, -0.7 kg"), rates of change ("0.23 kg/month"), percentages ("64% of the weight lost"), and knowledge graph edge notations ("resistance_training -> muscle_mass (+)"), you set the bar for the level of specificity the agent will produce in its own answers.

---

## User Question
"Am I making progress on my weight loss?"

## Agent Reasoning

1. **Orient** — Goals: body fat 19% -> 15-17%, visceral fat 6 -> 5, muscle mass >= 75 kg.

2. **Gather** — Call `get_body_composition_trend(days=90)` for a 3-month view. Call `get_weekly_overview(weeks=12)` to cross-reference with activity and sleep.

3. **Reason** — Check if the composition of weight change is favorable (losing fat, preserving muscle) vs unfavorable (losing muscle, stable fat — sarcopenic shift). Use the knowledge graph: if muscle is dropping, check resistance_training frequency via `get_activity_summary`.

4. **Compare** — Calculate rate of change. Safe fat loss: 0.5-1% body fat per month. Muscle preservation: should be stable or growing.

5. **Correlate** — Check if weeks with more steps or gym sessions correspond to better body comp (empirical correlations).

## Example Response Shape

"Over the last 90 days, here's your body composition trajectory:

Weight: 93.2 -> 92.1 kg (-1.1 kg). Modest but steady — 0.37 kg/month, which is within the safe range for preserving muscle.

The composition of that loss is favorable:
- Fat mass: 17.8 -> 17.1 kg (-0.7 kg) — this accounts for 64% of the weight lost
- Muscle mass: 74.8 -> 74.6 kg (-0.2 kg) — essentially stable, which is the goal
- Visceral fat: stable at 6.0

Your fat loss rate of ~0.23 kg/month is slower than the 0.5 kg/month that would get you to 15-17% body fat within 12 months. Looking at your activity data, your gym sessions dropped from 12/month to 8/month in the last 4 weeks, which the knowledge graph links to: resistance_training -> muscle_mass (+), BMR (+), insulin_sensitivity (+). Recovering that frequency would likely accelerate fat loss through the BMR pathway.

Your weekly overview shows sleep quality also dipped (score 72 -> 65) over the same period — sleep_quality -> cortisol -> visceral_fat is a strong chain in the knowledge graph, and your empirical correlation of r = -0.40 for stress vs weight confirms this matters for you specifically."
