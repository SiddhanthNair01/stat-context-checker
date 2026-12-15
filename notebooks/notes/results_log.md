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


## Phase 8 – source checking
- Only 0/15 gold articles linked their actual source report (3 raw "hits" were junk: footer links, homepages, the outlet's own PDFs). Indian economic news almost never links sources -> the app checks against official data first; document checking is the second route.
- NLI (nli-deberta-v3-small) catches contradictions well (35%: 0.88, 496 million: 0.97) but won't confirm numeric claims (says "not settled" even for near-verbatim matches). Fix: if NLI can't decide, every number matches and similarity >= 0.6 -> "likely supported (numbers match)".
- Joining single line breaks (PDF line-wraps) before splitting raised contradiction confidence from ~0.7 to ~0.9.