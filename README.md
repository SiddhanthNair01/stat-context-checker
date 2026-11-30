# stat-context-checker
Flags statistics in news and reports that are missing context

Work In Progress




## Label definition
- **1 = statistical claim:** a checkable quantitative assertion (a number, percentage, rank, or a trend with a size). Example: "Extreme poverty fell from 27.1% to 2.6%."
- **0 = not a statistical claim:** opinion, quotes without figures, background. Example: "The report was released on Thursday."
- Dates alone and numbers inside names (e.g. "G20") count as 0.

ClaimBuster labels were converted with a heuristic (check-worthy + contains a digit); spot checks found roughly 1 in 5 borderline cases such as promises