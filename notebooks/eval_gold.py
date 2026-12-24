"""Phase 11: run the app's pipeline on the 15 gold articles and compare with the hand labels.
Resumable: each article's results are saved to data/raw/gold_eval/, so a re-run skips finished ones."""
import hashlib
import json
import os
import re
import sys
import time
from difflib import SequenceMatcher

import pandas as pd

from src.extract import text_from_url
from src.pipeline import analyse

# usage: python -m notebooks.eval_gold [labelled file]   (default: the 100-claim gold set)
if len(sys.argv) > 1:
    GOLD = sys.argv[1]
    STEM = os.path.splitext(os.path.basename(GOLD))[0]          # e.g. "holdout_claims"
    CACHE, OUT = f"data/raw/{STEM}_eval/", f"data/gold/{STEM}_eval.csv"
else:
    GOLD, CACHE, OUT = "data/gold/gold_claims.csv", "data/raw/gold_eval/", "data/gold/gold_eval.csv"
LABELS = ["Verified", "Missing context", "Misleading framing", "Can't verify"]
# gold yes/no columns -> the app flag that means "missing"
FLAG_COLS = {"has_base_value": "no_base_value", "has_period": "no_period", "has_source": "no_source"}
os.makedirs(CACHE, exist_ok=True)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def similarity(a: str, b: str) -> float:
    a, b = norm(a), norm(b)
    if a in b or b in a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def article_results(url: str) -> list[dict]:
    """Pipeline results for one article (from cache if already done)."""
    path = CACHE + hashlib.md5(url.encode()).hexdigest()[:12] + ".json"
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    text = text_from_url(url)["text"]
    for attempt in range(3):
        try:
            results = analyse(text, max_claims=80, ask_sceptic=False)  # verdicts only
            break
        except Exception as e:
            print(f"   {e.__class__.__name__}, retrying in 30s")
            time.sleep(30)
    else:
        raise SystemExit("Stopped: run again later to continue.")
    slim = []
    for r in results:
        codes = sorted({f.code for fig in r["figures"] for f in fig["flags"]})
        officials = [fig["official"]["status"] for fig in r["figures"] if fig["official"]]
        slim.append({"sentence": r["sentence"], "verdict": r["verdict"], "flags": codes, "official": officials})
    json.dump(slim, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return slim


gold = pd.read_csv(GOLD)
rows = []
for i, url in enumerate(gold["url"].unique(), 1):
    print(f"[{i}/{gold['url'].nunique()}] {url[:90]}")
    try:
        results = article_results(url)
        blocked = False
    except ValueError as e:  # e.g. the site shows a bot check instead of the article
        print(f"   skipped: {e}")
        results, blocked = [], True
    for _, g in gold[gold["url"] == url].iterrows():
        best, score = None, 0.0
        for r in results:
            s = similarity(g["claim"], r["sentence"])
            if s > score:
                best, score = r, s
        found = best is not None and score >= 0.6
        row = {"url": url, "claim": g["claim"], "gold": g["expected_verdict"],
               "found": found, "blocked": blocked, "match_score": round(score, 2),
               "app": best["verdict"] if found else ("site blocked" if blocked else "not found"),
               "app_flags": "; ".join(best["flags"]) if found else "",
               "official": "; ".join(best["official"]) if found else ""}
        for col, flag in FLAG_COLS.items():
            row[f"gold_{col}"] = int(g[col])
            row[f"app_{col}"] = int(flag not in best["flags"]) if found else None
        rows.append(row)

df = pd.DataFrame(rows)
df.to_csv(OUT, index=False, encoding="utf-8-sig")

found = df[df["found"]]
readable = df[~df["blocked"]]
print(f"\nCOVERAGE: the app found {len(found)}/{len(df)} gold claims ({len(found) / len(df):.0%})")
if len(readable) < len(df):
    print(f"  on readable articles: {len(found)}/{len(readable)} ({len(found) / len(readable):.0%}); "
          f"{df['blocked'].sum()} claims are on sites that blocked automatic reading")
print(f"VERDICT AGREEMENT (found claims): {(found['gold'] == found['app']).mean():.0%}")

print("\nCONFUSION (rows = your label, columns = app's verdict)")
print(pd.crosstab(found["gold"], found["app"]).reindex(index=LABELS, columns=LABELS, fill_value=0).to_string())

print("\nPER LABEL            precision  recall")
for lab in LABELS:
    tp = ((found["gold"] == lab) & (found["app"] == lab)).sum()
    p_den, r_den = (found["app"] == lab).sum(), (found["gold"] == lab).sum()
    p = f"{tp / p_den:.0%}" if p_den else "-"
    r = f"{tp / r_den:.0%}" if r_den else "-"
    print(f"  {lab:20s} {p:>9s} {r:>7s}")

print("\nFLAG AGREEMENT (does the app spot the same missing context as you?)")
for col in FLAG_COLS:
    agree = (found[f"gold_{col}"] == found[f"app_{col}"]).mean()
    print(f"  {col:15s} {agree:.0%}")

missed = df[~df["found"] & ~df["blocked"]]
if len(missed):
    print(f"\nNOT FOUND ({len(missed)}): first few")
    for c in missed["claim"].head(5):
        print("  -", c[:110])
