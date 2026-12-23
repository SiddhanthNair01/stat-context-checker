"""Accuracy of read_image + chart_flags on a labelled chart set.
Usage: python -m notebooks.eval_charts [folder]   (default: data/gold/charts/)"""
import sys
import time

import pandas as pd

from src.charts import chart_flags, guess_mime, read_image

FOLDER = sys.argv[1] if len(sys.argv) > 1 else "data/gold/charts/"
labels = pd.read_csv(FOLDER + "charts.csv")
CHECKS = ["truncated", "dual_axis", "is_3d", "uneven_x", "has_source"]

rows = []
for _, lab in labels.iterrows():
    path = FOLDER + lab["file"]
    for attempt in range(3):
        try:
            r = read_image(open(path, "rb").read(), guess_mime(path))
            break
        except Exception as e:
            print(f"  {lab['file']}: {e.__class__.__name__}, retrying in 20s")
            time.sleep(20)
    else:
        print(f"  {lab['file']}: skipped")
        continue

    c = r.chart
    codes = {f["code"] for f in chart_flags(c)} if c else set()
    pred = {
        "truncated": int("truncated_axis" in codes),
        "dual_axis": int("dual_axis" in codes),
        "is_3d": int("3d_effect" in codes),
        "uneven_x": int("uneven_x" in codes),
        "has_source": int(c is not None and "no_chart_source" not in codes),
    }
    row = {"file": lab["file"], "read_as": c.chart_type if c else r.kind}
    for k in CHECKS:
        row[f"pred_{k}"] = pred[k]
        row[f"true_{k}"] = lab[k] if pd.notna(lab[k]) else None  # None = not labelled
    rows.append(row)
    print(f"{lab['file']} ({row['read_as']}): "
          + ", ".join(f"{k}={pred[k]}/{lab[k] if pd.notna(lab[k]) else '-'}" for k in CHECKS))
    time.sleep(4)  # stay under the free-tier per-minute limit

df = pd.DataFrame(rows)
df.to_csv(FOLDER + "charts_predictions.csv", index=False)

print("\nRESULTS PER CHECK")
print(f"{'check':12s} {'n':>3s} {'accuracy':>9s} {'precision':>10s} {'recall':>7s}   missed / false alarms")
for k in CHECKS:
    d = df[df[f"true_{k}"].notna()]
    if d.empty:
        print(f"{k:12s}   - (not labelled)")
        continue
    t, p = d[f"true_{k}"].astype(int), d[f"pred_{k}"].astype(int)
    tp, fp, fn = int(((p == 1) & (t == 1)).sum()), int(((p == 1) & (t == 0)).sum()), int(((p == 0) & (t == 1)).sum())
    prec = f"{tp / (tp + fp):.0%}" if tp + fp else "-"
    rec = f"{tp / (tp + fn):.0%}" if tp + fn else "-"
    missed = d.loc[(p == 0) & (t == 1), "file"].tolist()
    false_alarms = d.loc[(p == 1) & (t == 0), "file"].tolist()
    print(f"{k:12s} {len(d):3d} {(p == t).mean():9.0%} {prec:>10s} {rec:>7s}   {missed} / {false_alarms}")