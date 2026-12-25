# Stat Context Checker

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://stat-context-checker.streamlit.app/)

**Try it live:** https://stat-context-checker.streamlit.app/

**Finds the statistics in Indian news, checks them against official data, and shows the context a reader needs to judge them.** A reading aid, not a fact-check verdict: it asks "compared with what, over what period, according to whom, share of what?" and confirms good news as readily as it flags missing context.

**Tech stack:** Python · PyTorch + Hugging Face (fine-tuned DistilBERT) · Gemini API (structured output with Pydantic, Gemini Vision) · spaCy · sentence-transformers + NLI cross-encoder · XGBoost + SHAP · MoSPI eSankhyiki MCP server · World Bank API · Streamlit · pytest (32 tests)

**How it works**

1. **Find claims:** a fine-tuned DistilBERT model picks out sentences with checkable numbers (F1 0.953).
2. **Structure them:** Gemini fills a strict schema (metric, value, change, base, period, source, share of what…), with a code check that it didn't invent numbers.
3. **Check them:** 12 red-flag rules, official data from MoSPI and the World Bank, an optional source-document check, and "for scale" comparisons with India's GDP and trade.
4. **Explain them:** background caveats, live "what's behind the number" figures, and neutral questions a sceptic would ask.
5. **Charts too:** upload a chart and Gemini Vision reads it; rules compute the lie factor and flag axis tricks.

**Headline results:** 96% of hand-labelled claims found · verdicts agree with my labels on 55% of 100 claims (from 32% after error analysis; 47% on a 30-claim blind hold-out) · when the app says Verified, I agree 86% of the time · 100% precision on dual-axis and 3D charts in a real-world dataset.


## The app

![Stat Context Checker](assets/app_screenshot.png)

Paste a **news link, text, a PDF or a screenshot**. The app finds every statistic, checks it against official data, and shows what a reader should know:

- 🟢 **Verified:** matches official data (MoSPI / World Bank) or the source, with enough context
- 🟠 **Missing context:** may be right, but key context is missing (no starting value, period, source…)
- 🔴 **Doesn't match the data:** differs from the official figure or the source
- ⚪ **Can't verify:** not enough information to check

Each claim opens to show the official-data check, red flags with questions to ask, live "what's behind the number" figures, background caveats, and a context-risk hint.

**Example** (Business Today, GDP Q2 FY27): 15 claims → 5 match MoSPI exactly, 8 lack context that official data can't fill (half-year figures, sector groups), and **2 don't match**: the article's current-price growth for mining (22.3%) and electricity (9.7%) differ from MoSPI's (17.8% and 12.5%).

**Run it locally**

```bash
pip install -r requirements.txt
streamlit run app.py
```

Needs a `GEMINI_API_KEY` in `.env` (see `.env.example`).

## Data

- **ClaimBuster** (US presidential debates): 22,501 sentences. Converted to my label with a heuristic (check-worthy + contains a digit), giving 1,564 claims. Spot checks found roughly 1 in 5 borderline cases (e.g. campaign promises with numbers).
- **Indian economic news**: 1,394 sentences from 47 articles across 32 outlets (poverty, GDP, jobs, inflation, budget, schemes, trade), with a mix of supportive and critical coverage. Raw article text is not redistributed in this repo.

## Label definition

**1 = statistical claim:** a sentence with a specific, checkable quantitative assertion: a number, percentage, amount, count, rank, or a trend with a size.
Example: "Extreme poverty fell from 27.1% to 2.6%."

**0 = not a statistical claim:** opinion, background, or anything without a specific checkable figure.
Example: "The report was released on Thursday."

**Quick test:** delete the dates. If a checkable number is left, it's a 1.

### Edge-case rules

| # | Case | Label | Example |
| --- | --- | --- | --- |
| 1 | Dates or years only | 0 | "…comparability issues between 2011-12 and 2022-23" |
| 2 | Vague quantities ("millions", "record numbers", "a number of", "virtually zero") | 0 | "Millions among them are one shock away from destitution" |
| 3 | Time spans used rhetorically | 0 | "The next 20 years will be different from the last 80" |
| 4 | References, footnotes, citations (incl. footnote markers like "2024.58") | 0 | "[22] Report of the 15th Finance Commission…" |
| 5 | Any part of the row has a checkable figure | 1 | "There are 2.3 crore AAY households… free since January 2023." |
| 6 | Trend with a size | 1 | "Decreased by 0.2 percentage points from 10.9% to 10.7%" |
| 7 | Approximate figures and fractions in words | 1 | "about 800 million", "nearly a fourth of 250 districts", "two-thirds of the population" |
| 8 | Policy rules and entitlements with numbers | 1 | "guaranteed rural jobs for a minimum of 100 days per year" |
| 9 | Survey and method definitions, thresholds, poverty lines, age groups | 0 | "within 5 kilometres of a district headquarters", "recall period of 30 days", "$1.90 poverty line" |
| 10 | Trends or comparisons without a size | 0 | "Export growth outpaced import growth" |

## Label quality

- Gemini (`gemini-3.5-flash-lite`) labelled all 1,394 Indian news sentences: 623 claims, 771 not.
- I hand-labelled a random sample of 300 **without seeing Gemini's labels**.
- **Agreement: 97.3%** (292 of 300).
- **Main disagreement pattern:** in all 8 disagreements, Gemini labelled dates, rhetorical time spans or survey-method definitions as claims (rules 1, 3 and 9).
- My 300 hand labels are held out as the claim detector's test set and never used for training.

## Gold test set
- 100 statistical claims from 15 articles (15 outlets) that are **not** used anywhere in training.
- Each claim is labelled for base value, period, source, red flags and an expected verdict.
- Labels were drafted with AI assistance and reviewed and corrected by hand.
- Includes real errors found in published articles: arithmetic mistakes, internal contradictions and base effects.

## Claim detector

The first step of the app finds which sentences contain a **checkable statistical claim**, so we only fact-check the sentences that matter.

**Model:** fine-tuned DistilBERT, published at [SiddhanthNair01/stat-claim-detector](https://huggingface.co/SiddhanthNair01/stat-claim-detector) (training notebook: `notebooks/train_claim_detector.ipynb`).

**Training:** 23,502 sentences (2,053 claims) from ClaimBuster plus Gemini-labelled Indian news. I used a weighted loss (3× weight on claims) because claims are only about 9% of the data. Trained for 3 epochs on a free Colab T4 GPU (about 3 minutes), keeping the best epoch by validation F1.

**Results** on 300 hand-checked Indian news sentences (122 claims):

| Model | Precision | Recall | F1 |
|---|---|---|---|
| TF-IDF + logistic regression (baseline) | 0.665 | 0.943 | 0.780 |
| **DistilBERT (fine-tuned)** | **0.917** | **0.992** | **0.953** |

The baseline catches claims but flags too many non-claims. DistilBERT cuts false alarms sharply while still missing almost nothing.

**Error analysis (12 / 300 wrong):**
- 11 false positives: sentences with dates, years, time spans or survey definitions. The model learned a "has a number → claim" shortcut, because ClaimBuster's labels (and partly Gemini's) lean that way.
- 1 false negative: a number written in words ("two-thirds").

**Why I didn't try a bigger model (DeBERTa):** the errors come from noisy training labels, not from the model being too small. A bigger model trained on the same labels would learn the same shortcut. The fixes are better labels (relabel ClaimBuster with Gemini in v2) and a simple date-only filter in the app.

## Claim structuring

Each detected claim is turned into a structured record so the red-flag checks can see what's missing:

| Field | Example |
|---|---|
| metric | Real GVA at basic prices |
| value | ₹74.03 lakh crore |
| change | 7.8% |
| base_value | ₹68.67 lakh crore |
| period | Q2 of FY 2026-27 |
| cited_source | MoSPI |
| percent_change_only | false |
| money_nominal_or_real | real |

**How it works** (`src/structure.py`):
- **spaCy** splits the article into sentences (at line breaks first, so subheadings don't merge into sentences).
- **Date-only filter:** spaCy's named-entity recogniser removes "claims" whose only numbers are dates (for example, "The survey ran from 2022 to 2023"). This fixes the claim detector's main false-positive pattern without retraining.
- **Gemini** fills the record using a strict Pydantic schema, with all of an article's claims in one call to stay within free-tier limits. It's told to use `null` rather than guess, because the missing fields are exactly what the red-flag rules look for.
- **Guards against the LLM:** each record carries a `claim_id`, so the code restores the exact original sentence (Gemini tends to trim and rewrite it). A grounding check confirms that every number Gemini extracted actually appears in that sentence.

**Tested on** a Business Today GDP article: 16 claims became 30+ records, with no invented numbers. Gemini correctly told real from nominal values using "constant prices" vs "current prices".

## Red flags and context score

**Red flags** (`src/red_flags.py`): 12 plain rules check each structured claim: a change with no starting value, no time period, no named source, a metric with no definition, money not marked real or nominal, credit given for a change, emotive wording, an estimate or plan presented like a measured figure, **arithmetic that doesn't add up** (the app recomputes % changes), a share that doesn't say what it is a share of, shares by count mixed with shares by value, and a number not found in the sentence. Each rule has a unit test (`tests/test_red_flags.py`).

**Context score** (`src/scorer.py`): a 0–100 "context risk" hint, trained on real fact-checker verdicts.
- **Data:** 4,089 claims from Google's Fact Check Tools API → 1,916 with numbers and a clear rating (1 = false / misleading / missing context, 0 = true). Sentence-long verdicts were dropped because they were too mixed to label reliably.
- **Features:** which red flags fire (via Gemini structuring, with about 2% of extracted numbers failing the grounding check), plus counts (numbers, %, length).

| Model | Test AUC | 5-fold CV AUC |
|---|---|---|
| Logistic regression | 0.623 | – |
| XGBoost | 0.601 | 0.599 ± 0.04 |
| **XGBoost + monotonic constraints (used)** | 0.593 | **0.584 ± 0.03** |

**Why the AUC is modest:** fact-checkers rate whether a claim is *true*, while these flags measure whether it has *context*. They overlap but aren't the same, so the red flags stay the app's main output and the score is a secondary hint.

**What SHAP revealed:** at first, claims *with* a named source were scored as riskier, because false viral claims often cite fake authorities ("WHO says…"). That would have produced nonsense explanations, so I added **monotonic constraints**: every red flag may only raise the risk. Accuracy stayed the same (within noise), and every explanation is now sensible. Crediting a cause and giving no time period are the strongest risk signals.

![SHAP summary](assets/shap_summary.png)

Per-claim reasons use XGBoost's built-in SHAP values (`pred_contribs`), so the deployed app doesn't need the `shap` library.

## Checking numbers against official data and sources

**Finding:** 0 of 15 Indian economic news articles in the gold set linked their actual source report (the 3 raw "hits" were footer links, homepages and the outlet's own PDFs). So the app checks numbers against **official data first**, and checking against a source document is a second route.

**1. MoSPI (official Indian statistics)**, via the government's **eSankhyiki MCP server**, with no key needed (`src/mospi.py`):
- Reads the quarter and fiscal year from the claim ("Q2 of FY 2026-27", "Q2 FY27"), fetches GDP/GVA growth on the **new 2022-23 base year**, and compares with the real or nominal figure.
- Handles **sector claims** (MoSPI returns one row per industry). An early bug compared a total-GVA claim with agriculture's row (2.1% instead of 7.8%), and was caught by testing on real data.
- Adds context: *"Real growth 7.9% vs nominal 12.5%: the gap is roughly inflation."*

**2. World Bank API** (`src/official_data.py`): annual GDP growth, inflation, unemployment and poverty. Quarterly or half-year claims are shown as context only, never compared unfairly with annual data.

**3. Source document check** (`src/verify.py`), used when the user supplies a report or the article links one:
- **Embeddings** (all-MiniLM-L6-v2) find the passage closest in meaning; below 0.35 similarity → "not found in source".
- **NLI** (nli-deberta-v3-small) judges supported / contradicted / not settled.
- **Number check:** lists claim numbers missing from the passage.

| Test claim | Verdict |
|---|---|
| "Rose to 35%" (source: 5.3%) | contradicted (0.88) |
| "496 million moved out of extreme poverty" | contradicted (0.97) |
| "GDP grew 7.9%" (not in source) | not found in source |
| "Fell from 27.1% to 5.3%" (correct) | likely supported (numbers match) |

**What I learned:** the small NLI model catches contradictions well but won't confirm numeric claims ("not settled" even for near-verbatim matches). I checked the label order on known examples, ruled that out, and added a rule: if NLI can't decide, every number matches and similarity is at least 0.6 → "likely supported". Joining PDF line-wraps before splitting raised contradiction confidence from about 0.7 to about 0.9.

## Context cards and driver checks

Each claim gets a **Background** section, so readers can judge the number themselves. The app puts related official figures next to the headline; it never decides which one is "the real story".

**Context cards** (`assets/context_cards.json`): standard caveats and questions for 11 kinds of statistics (GDP, inflation, unemployment, poverty, industrial output, GST, fiscal deficit, trade, FDI, scheme coverage, budgets). One rule for every caveat: **it must be true whichever party is in power**; anything that only works as criticism of one side is rewritten as a neutral question.

**Driver checks** (`src/drivers.py`) are calculated live from MoSPI's official data each time:

| Claim | Example drivers (real output) |
|---|---|
| GDP grew 7.9% (Q2 FY27) | real 7.9% vs nominal 12.5% · GDP deflator 4.6% vs CPI 4.94% (close, so no distortion) · same quarter last year 8.1% (not a base effect) · GDP 7.9% vs GVA 7.8% · fastest: financial services 11.8% |

## Charts and screenshots (computer vision)

Users can upload an **image** instead of a link (`src/charts.py`). One Gemini vision call classifies it and reads it into a structured schema:
- **Screenshot** of an article, post or message → all text copied out exactly, then sent through the normal claim pipeline.
- **Chart** → chart type, y-axis range, values, dual axis, 3D, uneven time gaps and source line, then rule-based checks:

| Check | How |
|---|---|
| Truncated y-axis | Tufte's **lie factor** for bar charts = change as drawn ÷ real change; flagged above 1.5 (bars of 92 vs 96 on an axis starting at 90 → lie factor 2.88) |
| Dual y-axes | where the lines cross is set by the chart maker |
| 3D effect | distorts the size of bars and slices |
| Uneven time gaps | e.g. 2004, 2014, 2020 spaced evenly |
| No source | no data source printed |

Line charts aren't flagged for a non-zero axis: a line shows change, not size, so it doesn't need to start at zero.

**Evaluation**
- **Synthetic** (22 generated charts with known answers): 100% on all five checks. This shows the logic works.
- **Real world:** 47 charts sampled from **Misviz** (Tonglet et al., 2025), a research dataset of real web charts labelled by experts for misleading design:

| Check | Precision | Recall |
|---|---|---|
| Dual axis | 100% | 89% |
| 3D effect | 100% | 83% |
| Uneven tick intervals | 83% | 45% |
| Truncated axis | 67% | 33% (bar charts only: 50%) |

**What I learned:** the first real-world run caught only 8% of truncated axes. Gemini called bars "horizontal bar" or "column", and my code only accepted "bar". Asking Gemini "are the intervals uneven?" was close to guessing (42% precision), so the app now **calculates** it from the tick labels Gemini reads (2004, 2014, 2020 → unequal steps), which raised precision to 83%. Line charts aren't flagged as truncated by design, because a line shows change, not size; they get a gentler note instead. Misviz images aren't included in this repo (not our copyright).


## Evaluation against hand labels

I labelled **100 claims from 15 Indian news articles** (`data/gold/gold_claims.csv`): whether each gives a starting value, a period and a source, its red flags, and a verdict. `notebooks/eval_gold.py` runs the full app pipeline on each article and compares.

**Verdict definitions** (derived from my labels: 38 of the 39 claims with no red flags were Verified):
- 🟢 **Verified:** no context missing (starting point, period, source all given)
- 🟠 **Missing context:** no starting point or period, an undefined metric, or credit claimed for a change
- 🔴 **Misleading framing:** numbers don't add up (the app recomputes % changes), don't match official data or the source, or emotive wording on top of missing context
- ⚪ **Can't verify:** no source anywhere in the article, or an estimate, forecast, target or plan rather than a measured figure (official releases count as their own source)

| Metric | Result |
|---|---|
| Claims found | 88/92 on readable articles (**96%**); 1 site (8 claims) blocks automated reading |
| Verdict agreement with my labels | **55%** (first run: 32%; 55–57% across later re-runs) |
| Flag agreement: source / period / base value | 88% / 85% / 57% |
| Agreement ceiling if every flag matched mine | 77% |

**What moved it from 32% to 55%:** the app's flags measured different things from my labels. It looked for a source only in the sentence (I counted the article's attribution), counted only earlier *levels* as a starting point (I also counted earlier *rates*), and treated official-data matches as automatically verified. Each fix came from reading the disagreements.

**Caveat:** these rules were tuned on the same 100 claims, so 55% is optimistic. The remaining gap is mostly judgement calls (apples-to-oranges comparisons, gross vs net figures) that rules can't capture, plus base-value detection (57%).

**Also caught:** a calculation error in a news article ("920.72 → 894.22 lakh hectares, a decline of 26.50%" is really −2.9%), and two current-price growth figures that differ from MoSPI's data.

### Hold-out test
To check that the rules weren't just fitted to the 100 labelled claims, I hand-labelled 30 new claims from 5 articles I hadn't used before (inflation, jobs, trade, fiscal deficit), without running the app first.

| | Tuning set (100 claims) | Hold-out (30 claims) |
|---|---|---|
| Coverage | 96% of readable claims | 100% |
| Verdict agreement | 55% | 47% |
| Source flag agreement | 88% | 97% |

The app is stricter than my labels: when it says **Verified**, I agree 86% of the time, but it often marks claims "Missing context" that I accepted. With only 30 claims, the hold-out figure is rough (about ±18 points).

## Reading like an analyst: share of what, scale, and a sceptic's questions

Added after studying how an experienced trade negotiator critiqued official numbers. His critiques followed five reusable patterns (what the number measures, the denominator, the starting point, scale, gross vs net), none of them specific to trade.

- **Share of what?** (`unclear_share`, `mixed_share`): "97.77%" is flagged if it doesn't say whether it means tariff *lines* or trade *value*, and an article that mixes shares by count with shares by value gets a warning. A sentence that gives both bases is not flagged, because it is being transparent.
- **For scale** (`src/scale.py`): money figures of $1 billion or more a year are shown against India's GDP, total imports or total exports (World Bank, current US$; rupees converted at the official rate). Example: "$500 billion of US goods over five years" ≈ $100 billion a year, 10.5% of India's total imports. Only India's own figures are compared (not "Canada's import market"), and it never changes a verdict.
- **A sceptic might ask** (`src/sceptic.py`): one extra Gemini call writes up to 2 neutral questions under each claim, including verified ones, since an accurate number can still be framed to look bigger than it is. Guardrails in code: a question is dropped if it isn't a question, runs over 25 words, or contains any number that isn't in the claim, so the AI can't slip in unchecked facts.
- **Official releases** (PIB, RBI, MoSPI, ministries, any `.gov.in` site) count as their own source; their targets and plans still can't be verified.

## Case study: an official release vs an expert's critique
An Indian Express column (24 Dec 2026) took apart the headline numbers in India's December trade deals. I ran the Commerce Ministry's own press release on the India-Canada CEPA through the app to see how many of the columnist's questions it would raise by itself.

| Columnist's critique | App on the official release |
|---|---|
| Tariff lines vs trade value | Correctly not flagged: the release gives both (97.77% of lines = 99.64% of value) |
| Many goods were already duty-free | Raised: "How much of the 99.64 per cent trade value comes from goods that currently have negligible tariff rates anyway?" |
| India supplies a tiny share of Canada's imports | Partly raised: "What proportion of the USD 21.67 billion market is already captured by Indian exporters?" |
| Pulses quotas weren't disclosed | Missed (not in the text) |
| Canada's cuts are notional, India's are real | Missed |

The app raised 2 of the 4 substantive critiques without any outside knowledge, and stayed neutral: it asks the questions, it doesn't adopt the column's conclusions.

## Deployment
The app runs on Streamlit Community Cloud (free tier, Python 3.13). `requirements.txt` pins the main package versions and installs the CPU-only build of PyTorch, since the server has no GPU. The Gemini key is stored in the app's secret settings, never in the repo. There are 32 automated tests (`pytest`). If the app hasn't been used for a while, it may need a minute to wake up and load the models; after that, a short text takes about 20 seconds (a full article longer) and a chart about 6 seconds, and repeat runs come from a one-day cache.

## Limitations

- **Coverage of official data:** checks cover GDP and GVA, inflation, unemployment and poverty (MoSPI, World Bank). Other topics get flags, background and questions, but no data check. The World Bank has no trade-by-partner data, so scale checks compare with India's *total* trade.
- **Agreement is moderate:** 55% on the tuning set and 47% on the hold-out. The app is stricter than my labels, and the main weakness is detecting whether a starting value is given (57% flag agreement).
- **Judgement calls are out of reach:** omissions (details a release leaves out), apples-to-oranges comparisons and negotiating judgement need knowledge beyond the text.
- **Amounts in words** ("nearly half of households") aren't detected as claims, because the claim detector looks for numbers.
- **Some sites block automatic reading** (the app says so and asks for pasted text instead).
- **AI output varies:** Gemini's answers change slightly between runs (verdict agreement moved between 55% and 57% across re-runs).
- **Context score:** the XGBoost risk score is weak (CV AUC 0.584), so it is shown only as a hint, never as a verdict.

## What I'd build next

- **Vague-claim detection:** a third class for quantitative claims with no figure ("record numbers", "nearly half").
- **Better training labels:** relabel ClaimBuster with Gemini, since its heuristic labels (check-worthy + contains a digit) caused most of the claim detector's false positives.
- **Partner-level trade data** (e.g. from India's export-import data bank) so scale checks can compare with bilateral trade.
