# Results log

## Phase 4: Data and labels
- ClaimBuster: 22,501 sentences → 1,564 claims after conversion (check-worthy + contains a digit). About 1 in 5 borderline (e.g. promises).
- Indian news: 1,394 sentences from 47 articles, 32 outlets. Gemini (gemini-3.5-flash-lite) labelled 623 claims / 771 not.
- Hand check: 300 sentences labelled blind. Agreement with Gemini 97.3%. Gemini's errors: dates, time spans and survey definitions counted as claims.
- Gold set: 100 claims, 15 articles, 15 outlets. Verdicts: 44 Missing context, 38 Verified, 9 Misleading framing, 9 Can't verify. Includes real arithmetic errors and internal contradictions.

## Phase 5: Claim detector
- Training data: 23,502 sentences (2,053 claims, 9%). Test: my 300 hand-labelled sentences (122 claims).

| Model | Precision | Recall | F1 (claims) |
| --- | --- | --- | --- |
| TF-IDF + logistic regression | 0.665 | 0.943 | 0.780 |
| DistilBERT (fine-tuned, 3 epochs, weighted loss) | 0.917 | 0.992 | 0.953 |

- DistilBERT: best at epoch 2 (validation F1 0.886); validation loss rose in epoch 3 (early overfitting), so the best checkpoint was kept automatically. Training took about 3 minutes on a T4 GPU.
- Test F1 is higher than validation F1 because validation is mostly ClaimBuster (noisy heuristic labels), while the test set uses clean hand labels.
- Error analysis (12 errors / 300): 11 false positives, mostly dates, years and time spans ("since 2014", "in 1990", "next 20 years") and survey definitions ("30-day recall period", "$1.90 poverty line"). 1 false negative: a fraction written in words ("two-thirds of the population").
- Cause: the model partly learned a "has a digit → claim" shortcut from the ClaimBuster heuristic labels, the same edge cases Gemini got wrong.
- Planned fixes: a date-only filter with spaCy in Phase 6; relabel ClaimBuster with Gemini in v2.

- Decided not to try DeBERTa: the errors come from training-label noise (the digit shortcut), not model capacity. Better labels are the fix (v2).

## Phase 6 – claim structuring
- spaCy date-only filter: "The survey ran from 2022 to 2023" -> dropped; "Unemployment rose to 17.2% in 2025" -> kept; "two-thirds" (no digits) -> left alone. Fixes the detector's main false-positive pattern without retraining.
- Gemini kept only one number when a sentence had both a rate and a level ("rose 7.8% to Rs 74.03 lakh crore") -> added a `change` field.
- Gemini trimmed and rewrote sentences -> added `claim_id` so the code restores the exact original sentence (needed for highlighting, and so the grounding check doesn't compare Gemini with itself).
- spaCy glued subheadings onto sentences and kept \xa0 spaces -> split at line breaks first and clean whitespace.
- Test (Business Today GDP article): 16 claims -> 30+ records, 0 ungrounded numbers; real vs nominal correctly read from "constant/current prices".

## Phase 7 – red flags and context score
- 8 red-flag rules, 12 unit tests, all passing. Fixes vs the roadmap: ₹ counts as money (`\b` before a symbol never matches); "nominal_money" fires only when real vs nominal is unclear.
- Fact Check Tools API: 4,089 claims -> 1,916 with numbers and a clear rating (1,473 problem / 443 fine). Dropped sentence-long verdicts (Full Fact style): keyword-labelling them was unreliable.
- Gemini structuring of all 1,916 claims: ~2% ungrounded numbers (Gemini's extraction error rate). Hit repeated 503s -> retries with growing waits; resumable script.
- AUC: logistic 0.623, XGBoost 0.601, 5-fold CV 0.599 ± 0.04. Modest because fact-checkers rate truth, and the flags measure context.
- SHAP: claims WITH a named source were scored riskier (false viral claims cite fake authorities). Fixed with XGBoost monotonic constraints (flags can only raise risk): CV AUC 0.584 ± 0.03, no real loss, and all explanations sensible.
- Strongest risk signals: crediting a cause, no time period. In the app, red flags are the main output and the score is a secondary hint.
- scorer.py uses XGBoost's built-in SHAP (pred_contribs) -> the app doesn't need the shap library.


## Phase 8 – source checking
- Only 0/15 gold articles linked their actual source report (3 raw "hits" were junk: footer links, homepages, the outlet's own PDFs). Indian economic news almost never links sources -> the app checks against official data first; document checking is the second route.
- NLI (nli-deberta-v3-small) catches contradictions well (35%: 0.88, 496 million: 0.97) but won't confirm numeric claims (says "not settled" even for near-verbatim matches). Fix: if NLI can't decide, every number matches and similarity >= 0.6 -> "likely supported (numbers match)".
- Joining single line breaks (PDF line-wraps) before splitting raised contradiction confidence from ~0.7 to ~0.9.
- MoSPI MCP server (mcp.mospi.gov.in): no auth, 34 datasets. NAS indicator 22 = GDP growth, 21 = GVA growth; quarterly rows give constant_price (real) and current_price (nominal). Q2 FY27: GDP 7.9% real / 12.5% nominal; GVA total 7.8%.
- Bug caught: GVA returns one row per industry; the first row (agriculture, 2.1%) was used instead of "Total Gross Value Added". Fixed with pick_row (sector row if named, else total).
- World Bank API: annual only; quarterly claims shown as context, not compared.
- India's GDP base year changed to 2022-23 (Feb 2026): older articles may quote old-series growth rates -> context card in 8.5.

## Phase 8.5 – context cards and drivers
- 11 context cards (3 tests). Rule: every caveat true whichever party is in power.
- MoSPI CPI (base 2024): rows include the inflation rate; keep only top-level rows (group is None). Base 2024 has no inflation for 2025 months -> inflation base-effect line skipped rather than mixing series.
- MoSPI PLFS monthly: indicators 1 LFPR, 2 WPR, 3 UR; one indicator per call; state 99 = All India; age 1 = 15+, 2 = 15-29.
- Live results: deflator 4.6% vs CPI 4.94% (Q2 FY27); youth unemployment 14.0% vs 4.7%; Oct->Nov 2026 unemployment fell with participation and WPR both rising (genuine improvement); GST +27.2% nominal = ~19.8% real.

## Phase 9 – charts and screenshots
- One Gemini vision call (ImageReading: kind + text + optional ChartReading) handles both screenshots and charts.
- Checkpoint hit: y-axis from 90, bars 92 vs 96 -> lie factor 2.88, truncated-axis flag.
- 22 synthetic labelled charts: 100% on truncated, dual axis, 3D, uneven x, source. Synthetic = clean; real-world accuracy still to measure (real screenshots stay in data/raw, not committed).
- Misviz (48 sampled, 47 scored): v1 truncated recall 8% (chart_type "horizontal bar"/"column" never matched "bar"), uneven precision 42% (Gemini's yes/no). v2: any bar/column counts as bar, value-axis clarified for horizontal bars, uneven computed from tick labels, None answers raise and retry. v2: dual 100/89, 3D 100/83, uneven 83/45, truncated 67/33 (bars only 50% recall; 4 of 8 misses are line charts, skipped by design). Synthetic still 100%.

## Phase 10 – Streamlit app
- app.py: 4 inputs (link, text, PDF, image), optional source PDF, example button, About, 10 runs/session limit, st.cache_data (1 day), friendly errors.
- src/pipeline.py: find_claims -> drop_date_only -> structure_claims -> per figure: red flags, official check (MoSPI then World Bank), drivers, context card -> source check -> score -> sentence verdict = most serious figure.
- First real run (Business Today GDP): 15 claims. Bugs fixed: sector groups (primary/secondary/tertiary) fell back to total GVA -> false "doesn't match"; Gemini "null" strings shown as values; chart-only images ran claim analysis on axis labels; read_image returning None crashed.
- Caught: the article's current-price growth for mining (22.3%) and electricity (9.7%) differs from MoSPI's (17.8%, 12.5%).
- Display label "Doesn't match the data" instead of "Misleading framing" (internal label kept for evaluation).

## Phase 11 – evaluation on gold set
- Run 1: coverage 88/100, agreement 32%. App "Verified" required official confirmation; my "Verified" = context complete. Source flag 36% (sentence-only vs article-level).
- Derived verdict rules from my labels (no flags -> Verified 38/39). Ceiling with perfect flags: 77%.
- Run 2: 38%. New fields (period_from_article, is_estimate), base = earlier level OR rate, GDP/GVA removed from definition flag, MONEY = ₹/Rs/$ only, causal = policy/person/org only, calculation check. "Can't verify" overpredicted (estimate flag, per-claim source).
- Run 3: 55%. Article-level source, estimate -> CV only without source, no official check for estimates, official checks use the article period, time words count as period. Flags: source 88, period 85, base 61.
- ThePrint shows a bot check -> app now says "site blocked, use Paste text". Coverage 88/92 readable (96%).
- Caveat: tuned on the gold set -> optimistic. A fresh hold-out set gives the fair number.

## Hold-out test (30 unseen claims, 5 new articles)
- Labelled blind by me before running the app; rules not changed afterwards
- Coverage 30/30 (100%); verdict agreement 47% (vs 55% on the 100-claim tuning set)
- When the app says Verified, I agree 86% of the time; the app is stricter than me (11 of my 24 Verified -> Missing context)
- Flag agreement: source 97%, period 73%, base value 70%

## Phase 12: deployed (24 Dec)
- Live at https://stat-context-checker.streamlit.app/ (Streamlit Community Cloud, Python 3.13, CPU-only torch)
- Live checks: example article OK; test text in 22 s (calculation error caught); truncated chart in 6 s (lie factor 2.88); cached re-run instant

## Phase 12.5a: denominator flags (24 Dec)
- New flags: unclear_share (a share with no "of what") and mixed_share (an article mixes shares by count, e.g. tariff lines, with shares by value, e.g. trade value)
- Fix: "about"/"nearly"/"around" no longer counts as an estimate
- Canada CEPA test text: the 97.77%-of-tariff-lines claim gets the mixed_share question; the sentence giving both bases (84% of lines, 96.6% of value) doesn't
- Gold set re-run: agreement 56% (was 55%), coverage 96/100; 24 tests pass

## Phase 12.5b: scale check + plans count as estimates (25 Dec)
- New: "For scale" line for money figures of $1 bn+ a year, compared with India's GDP, total imports or total exports (World Bank, current US$; rupees converted at the official rate). Context only, never changes a verdict
- Test: "$500 bn of US goods over five years" -> about $100 bn a year, 10.5% of India's total imports (2025); Rs 9.54 lakh crore fiscal deficit -> 2.8% of GDP
- Fix: targets, pledges and stated plans now count as estimates (the $500 bn intention was wrongly Verified; now Can't verify)
- Gold re-run: agreement 57% (was 56%); 27 tests pass

## Phase 12.5c: "A sceptic might ask" (25 Dec)
- One extra Gemini call per article writes up to 2 neutral questions under each claim (verified ones too: accurate numbers can still be framed)
- Guardrails in code: questions must end in "?", stay under 25 words, and contain no number that isn't in the claim; captioned as AI-written prompts, not findings; skipped if the call fails
- eval_gold.py skips the call (verdicts unchanged; gold stays 57%)
- CEPA/trade test questions: "share of trade value?" (97.77% of lines), "eliminated vs merely reduced?" (84%), "new money or redirected? loans vs grants?" (EUR 500 m), "legally binding or projections?" ($500 bn)
- 30 tests pass

## Phase 12.5d: demo test on the official CEPA release (25 Dec)
- Input: PIB release of 13 Dec 2026 (India-Canada CEPA); compared with an Indian Express column critiquing the deal
- Fixes found by the demo: official releases count as their own source (pib/rbi/mospi/ministries, any .gov.in/.nic.in), targets and plans still Can't verify; scale check only for India's own figures (not "Canada's import market"); deal terms are not causal credit or estimates
- Result: 1 Verified, 7 Missing context, 1 Can't verify (the CAD 70 bn 2030 target)
- Against the column's 4 substantive Canada critiques: raised 2 on its own (already duty-free goods; India's share of the market), correctly didn't flag lines-vs-value because the release gives both, missed undisclosed pulses quotas and the asymmetry argument
- Gold re-run: 55% (run-to-run range today 55-57%); 32 tests pass