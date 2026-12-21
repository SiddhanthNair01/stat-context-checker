"""Accuracy of read_image + chart_flags on the labelled chart test set."""
import time

import pandas as pd

from src.charts import chart_flags, guess_mime, read_image

FOLDER = "data/gold/charts/"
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
    rows.append({"file": lab["file"], **{f"pred_{k}": v for k, v in pred.items()},
                 **{f"true_{k}": int(lab[k]) for k in CHECKS}})
    print(f"{lab['file']}: " + ", ".join(f"{k}={pred[k]}/{int(lab[k])}" for k in CHECKS))
    time.sleep(4)  # stay under the free-tier per-minute limit

df = pd.DataFrame(rows)
df.to_csv(FOLDER + "charts_predictions.csv", index=False)

print("\nACCURACY PER CHECK (predicted vs true):")
for k in CHECKS:
    acc = (df[f"pred_{k}"] == df[f"true_{k}"]).mean()
    misses = df.loc[df[f"pred_{k}"] != df[f"true_{k}"], "file"].tolist()
    print(f"  {k:12s} {acc:.0%}   wrong: {misses}")