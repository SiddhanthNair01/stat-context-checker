import pandas as pd

ALLOWED_FLAGS = {"no_base_value", "no_period", "no_source", "no_definition", "nominal_money",
                 "causal_credit", "vague_language", "base_effect", "gross_vs_net",
                 "forecast_as_fact", "apples_to_oranges", "internal_contradiction",
                 "calculation_error"}
ALLOWED_VERDICTS = {"Verified", "Missing context", "Misleading framing", "Can't verify"}

df = pd.read_csv("data/raw/gold_candidates.csv", encoding="utf-8-sig", dtype=str).fillna("")
gold = df[df["keep"].str.strip().isin(["1", "1.0"])].copy()
problems = []

print("Kept rows:", len(gold))
if len(gold) != 100:
    problems.append(f"expected 100 kept rows, found {len(gold)}")

for i, r in gold.iterrows():
    line = i + 2  # row number as shown in Excel
    for col in ["has_base_value", "has_period", "has_source"]:
        if r[col].strip() not in {"0", "1", "0.0", "1.0"}:
            problems.append(f"Excel row {line}: {col} = '{r[col]}' (must be 0 or 1)")
    flags = [f.strip() for f in r["red_flags"].split(";") if f.strip()]
    for f in flags:
        if f not in ALLOWED_FLAGS:
            problems.append(f"Excel row {line}: unknown red flag '{f}'")
    if r["expected_verdict"].strip() not in ALLOWED_VERDICTS:
        problems.append(f"Excel row {line}: verdict '{r['expected_verdict']}' not allowed")
    if r["expected_verdict"].strip() == "Verified" and flags:
        problems.append(f"Excel row {line}: Verified but has flags {flags} (check this)")

if problems:
    print(f"\n{len(problems)} problem(s):")
    for p in problems:
        print(" -", p)
else:
    cols = ["url", "claim", "has_base_value", "has_period", "has_source", "red_flags", "expected_verdict"]
    gold[cols].to_csv("data/gold/gold_claims.csv", index=False, encoding="utf-8-sig")
    print("\nALL GOOD: saved data/gold/gold_claims.csv")
    print(gold["expected_verdict"].value_counts().to_string())