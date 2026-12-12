# stat-context-checker
Flags statistics in news and reports that are missing context

Work In Progress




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

## What I'll build next

- **Vague-claim detection:** a third class for quantitative claims with no figure

ClaimBuster labels were converted with a heuristic (check-worthy + contains a digit); spot checks found roughly 1 in 5 borderline cases such as promises