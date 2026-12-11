import pandas as pd

df = pd.read_csv("data/raw/india_labelled.csv")
chk = pd.read_csv("data/raw/check_sample.csv", encoding="utf-8-sig")
expected = set(df.sample(300, random_state=42).index)  # the original 300 rows
problems = 0

print("Columns:", chk.columns.tolist())
print("Rows in file:", len(chk))

# 1. Missing, extra or duplicate rows
ids = set(chk["row_id"])
missing, extra = sorted(expected - ids), sorted(ids - expected)
dups = chk.loc[chk["row_id"].duplicated(), "row_id"].tolist()
for name, items in [("Missing rows", missing), ("Extra rows", extra), ("Duplicate rows", dups)]:
    if items:
        problems += len(items)
        print(f"{name} ({len(items)}): {items}")

# 2. Labels that aren't exactly 0 or 1 (blanks, typos, text)
lab = chk["my_label"].astype(str).str.strip()
bad = chk[~lab.isin(["0", "1", "0.0", "1.0"])]
if len(bad):
    problems += len(bad)
    print(f"\nBad or blank labels ({len(bad)}):")
    print(bad[["row_id", "my_label"]].to_string(index=False))

# 3. Sentences that were accidentally edited
m = chk.merge(df[["sentence"]], left_on="row_id", right_index=True, suffixes=("", "_orig"))
changed = m[m["sentence"].astype(str).str.strip() != m["sentence_orig"].astype(str).str.strip()]
if len(changed):
    problems += len(changed)
    print(f"\nEdited sentences ({len(changed)}):")
    for _, r in changed.head(10).iterrows():
        print(f"- row {r.row_id}\n  now:  {str(r.sentence)[:90]}\n  was:  {str(r.sentence_orig)[:90]}")

print("\nCounts:", lab.value_counts().to_dict())
print("ALL GOOD" if problems == 0 else f"\n{problems} problem(s) found: fix them in Excel and rerun")