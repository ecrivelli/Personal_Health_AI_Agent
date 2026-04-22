# Evidence Log

An evidence log is a chronological audit trail that links clinical decisions and analytical reasoning to published research. Each entry records the clinical context at the time a question arose, the search strategy used to find relevant studies, the key findings from those studies, and how those findings informed the interpretation of the patient's data. Think of it as a lab notebook for clinical reasoning -- it captures not just what was concluded, but the evidence chain that led to that conclusion.

For any AI system that operates in a health domain, an evidence log is not optional -- it is a foundational requirement for trust. It provides auditability, so a physician reviewing the agent's reasoning can trace every claim back to a specific PubMed citation. It provides transparency, so the patient can understand why a particular intervention was prioritized. And it provides reproducibility, so future analyses can build on prior evidence searches rather than repeating them. In this project, the evidence log feeds directly into the knowledge graph (where citations become `hasEvidence` edges linking concepts to PubMed IDs) and into the agent's reasoning (where cached citations allow the agent to cite sources without re-searching). Together, these connections form a closed loop: data raises a clinical question, the evidence log records the answer from the literature, the knowledge graph encodes that answer as a structured relationship, and the agent uses that relationship to reason about the next question.

Chronological record of evidence searches and clinical reasoning. Each entry links Eduardo's clinical data to the studies that inform interpretation and recommendations.

---

## 2026-04-12 — Comprehensive evidence search across all clinical domains

**Trigger:** Systematic review of all datapoints in 1_health_data to build an evidence base for clinical reasoning.

**Patient context at time of search:**
- Male, 51y, 102.2 kg, BMI ~27, body fat 20.4%, visceral fat 7, muscle mass 75.9 kg
- Moderate OSA (AHI 18.1, SpO2 min 83%, N3 sleep 8.4%, Epworth 13)
- HOMA-IR 3.3 (elevated), insulin 14 mU/L (elevated)
- LDL 178, HDL 39, total cholesterol 235, triglycerides 156
- ALT 41 (borderline, trending down from 110), CK 1182 (exercise-related)
- DHEA below detection, bioavailable testosterone slightly elevated (289.7)
- Exercise: 10-11 gym sessions/month + cycling + swimming + pilates

**Search strategy:** PubMed, systematic reviews and meta-analyses preferred, 2020 or later. 27 articles selected across 10 clinical domains.

### Clinical topic 1: OSA and weight loss (6 studies)

Eduardo's moderate OSA (AHI 18.1) sits at the threshold where weight loss may normalize or significantly reduce AHI. The evidence shows a clear dose-response relationship between weight reduction and AHI improvement (PMID 38908268). GLP-1RAs have emerged as a pharmacological option that addresses both obesity and OSA simultaneously, with tirzepatide showing -21.86 events/hr AHI reduction (PMID 39626095, 39978242). OSA and obesity form a bidirectional vicious cycle where fragmented sleep promotes insulin resistance and weight gain (PMID 40180826), and OSA is independently associated with metabolic syndrome components (PMID 36863747). Eduardo's METS-IR profile confirms insulin resistance as a mediator (PMID 39994225).

**Key PMIDs:** 39626095, 38908268, 39978242, 40180826, 36863747, 39994225

### Clinical topic 2: Body composition and visceral fat (4 studies)

Resistance training alone significantly reduces visceral fat (PMID 34536199). Combined aerobic + resistance exercise shows the strongest visceral fat reduction effects (PMID 38031812), and concurrent training is superior to either modality alone for body composition and cardiometabolic health (PMID 40218073). The most prescriptive finding: exercise + intermittent fasting at 45-60 min/session, 4x/week, for 14-30 weeks optimally reduces visceral fat, HOMA-IR, and lipids (PMID 41883415).

**Key PMIDs:** 34536199, 38031812, 40218073, 41883415

### Clinical topic 3: Testosterone and hormones in obesity (3 studies)

Eduardo's testosterone profile (slightly elevated bioavailable T, DHEA below detection) is best understood through the lens of obesity-related pseudo-hypogonadism (PMID 40052430). Obesity reduces SHBG, which lowers measured total testosterone while bioavailable T remains adequate. Weight loss reverses this (PMID 40052430). In aging men, obesity and insulin resistance independently suppress testosterone through HPA axis disruption and increased aromatase (PMID 35834069). TRT is not indicated when the primary driver is obesity — lifestyle intervention is first-line (PMID 34738915).

**Key PMIDs:** 40052430, 35834069, 34738915

### Clinical topic 4: Dyslipidemia management (2 studies)

Eduardo's lipid panel (LDL 178, HDL 39, TC 235) requires both dietary and exercise intervention. Medical nutrition therapy can achieve 10-15% LDL reduction (PMID 35821005). Combined exercise modalities show the most consistent improvements in all lipid fractions (PMID 37478257).

**Key PMIDs:** 35821005, 37478257

### Clinical topic 5: Insulin resistance and cardiometabolic risk (3 studies)

The TyG index integrates Eduardo's triglycerides and glucose into a composite risk marker that predicts cardiovascular events and NAFLD (PMID 39180024). Aerobic fitness independently improves adipose tissue insulin sensitivity (PMID 41263784). HIIT significantly reduces HOMA-IR, fasting insulin, and lipids in the overweight/obese population (PMID 41137077).

**Key PMIDs:** 39180024, 41263784, 41137077

### Clinical topic 6: Sleep and insulin sensitivity (3 studies)

Sleep disruption directly worsens insulin sensitivity (PMID 35189549) — Eduardo's fragmented sleep from OSA is likely a direct contributor to his HOMA-IR 3.3. Moderate aerobic exercise improves slow-wave sleep (N3), which Eduardo critically lacks at 8.4% (PMID 40675043). Evening exercise timing matters: moderate intensity is safe, but high intensity near bedtime can impair sleep onset (PMID 36540196).

**Key PMIDs:** 35189549, 40675043, 36540196

### Clinical topic 7: NAFLD and liver enzymes (2 studies)

Eduardo's ALT history (110→69→52→41) shows a strong improving trend consistent with the evidence that diet + exercise reduces liver enzymes and hepatic fat in NAFLD (PMID 35176096). Mediterranean diet combined with exercise produces the best NAFLD outcomes (PMID 40866968).

**Key PMIDs:** 35176096, 40866968

### Clinical topic 8: Intermittent fasting (4 studies)

IF reduces body weight, fat mass, fasting glucose, insulin, and HOMA-IR while generally preserving lean mass when protein intake is adequate (PMID 38956175). Men show greater body composition and insulin sensitivity improvements from IF than women (PMID 38812084). Longer-term IF (>12 weeks) sustains benefits with better adherence than traditional caloric restriction (PMID 39501676). IF does not negatively affect testosterone in men and may normalize the T-SHBG axis through weight loss (PMID 35684143).

**Key PMIDs:** 38956175, 38812084, 39501676, 35684143

---

### Synthesis: Clinical priority hierarchy

Based on the evidence, Eduardo's interventions should be prioritized:

1. **OSA treatment** (CPAP or mandibular device) — breaks the sleep fragmentation → insulin resistance → weight gain cycle
2. **Combined exercise** (current program is well-aligned) — target 45-60 min, 4x/week per PMID 41883415
3. **Dietary intervention** (Mediterranean diet patterns + consider IF) — addresses dyslipidemia, NAFLD, and insulin resistance simultaneously
4. **Weight loss of 10-15%** — the single intervention most likely to improve OSA, testosterone, lipids, insulin resistance, and liver enzymes

*Next search: schedule follow-up search after next blood work results to track biomarker changes against evidence-based expectations.*

---

## 2026-04-18 — Agent-triggered search

**Timestamp:** 2026-04-18 19:12 UTC
**Query:** test query
**Clinical context:** Integration test of caching tool

**Results:** 1 articles found

- PMID:99999999 — Test Article for Validation
