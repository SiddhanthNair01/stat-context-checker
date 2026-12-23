"""Sample a real-world test set from Misviz (expert-labelled misleading charts).
Images are saved to data/raw/misviz/ (git-ignored: we don't own their copyright)."""
import os
import random

import pandas as pd
from datasets import load_dataset

OUT = "data/raw/misviz/"
PER_LABEL = 10
# Misviz label -> our check
TARGETS = {"truncated axis": "truncated", "dual axis": "dual_axis",
           "3d": "is_3d", "inconsistent tick intervals": "uneven_x"}

os.makedirs(OUT, exist_ok=True)
ds = load_dataset("UKPLab/misviz", split="validation")
labels = [[x.lower() for x in (m or [])] for m in ds["misleader"]]
print(f"{len(ds)} charts in the validation split")

random.seed(42)
picks = []
for name in TARGETS:
    candidates = [i for i, m in enumerate(labels) if name in m]
    picks += random.sample(candidates, min(PER_LABEL, len(candidates)))
    print(f"  {name}: {len(candidates)} available")
clean = [i for i, m in enumerate(labels) if not m]
print(f"  no misleader: {len(clean)} available")
picks += random.sample(clean, min(PER_LABEL, len(clean)))
picks = sorted(set(picks))

rows = []
for i in picks:
    item = ds[i]
    name = f"mv_{i:04d}.png"
    item["image"].convert("RGB").save(OUT + name)
    m = labels[i]
    rows.append({"file": name, "chart_type": ",".join(item["chart_type"] or []),
                 **{ours: int(theirs in m) for theirs, ours in TARGETS.items()},
                 "has_source": "",  # not labelled in Misviz -> skipped in scoring
                 "misviz_labels": "; ".join(m)})

pd.DataFrame(rows).to_csv(OUT + "charts.csv", index=False)
print(f"\nSaved {len(rows)} charts + labels to {OUT}")