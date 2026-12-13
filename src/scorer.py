"""Context-risk score (0-100) for one claim, with its top reasons.
Uses the XGBoost model trained in notebooks/train_scorer.py (assets/scorer.json).
Per-claim explanations come from XGBoost's built-in SHAP values, so the app
doesn't need the shap library."""
import math
import re
from functools import lru_cache

import pandas as pd
import xgboost as xgb

from src.red_flags import check, VAGUE

MODEL_PATH = "assets/scorer.json"
FLAG_CODES = ["no_base_value", "no_period", "no_source", "no_definition",
              "nominal_money", "causal_credit", "vague_language", "ungrounded_value"]

# (wording when the feature is present / high, wording when absent / low)
LABELS = {
    "flag_no_base_value": ("no starting value given", "starting value given"),
    "flag_no_period": ("no time period stated", "time period stated"),
    "flag_no_source": ("no source named", "source named"),
    "flag_no_definition": ("no definition or threshold given", "definition given"),
    "flag_nominal_money": ("unclear if money is inflation-adjusted", "real vs nominal is clear"),
    "flag_causal_credit": ("credits someone or something for the change", "no credit claimed"),
    "flag_vague_language": ("emotive wording", "neutral wording"),
    "flag_ungrounded_value": ("number not found in the sentence", "number checks out"),
    "has_percent": ("uses a percentage", "no percentage"),
    "n_numbers": ("many numbers", "few numbers"),
    "n_words": ("long claim", "short claim"),
    "n_vague_words": ("emotive words", "no emotive words"),
    "n_records": ("several figures in one sentence", "a single figure"),
}

# above these values counts as "high" (averages from the training data)
HIGH_IF_ABOVE = {"n_numbers": 2, "n_words": 18, "n_records": 1}


@lru_cache
def _model():
    m = xgb.XGBClassifier()
    m.load_model(MODEL_PATH)
    return m


def _features(claim_text, records):
    """Must match notebooks/build_scorer_features.py exactly."""
    flags = set()
    for r in records:
        flags.update(f.code for f in check(r))
    row = {f"flag_{c}": int(c in flags) for c in FLAG_CODES}
    row["n_numbers"] = len(re.findall(r"\d+(?:[.,]\d+)*", claim_text))
    row["has_percent"] = int("%" in claim_text or "per cent" in claim_text.lower())
    row["n_words"] = len(claim_text.split())
    row["n_vague_words"] = len(VAGUE.findall(claim_text))
    row["n_records"] = len(records)
    return row


def _sigmoid(x):
    return 1 / (1 + math.exp(-x))


def score_claim(sentence, records):
    """records = the structured Claim records for this one sentence.
    Returns {"score": 0-100, "reasons": [(description, points), ...]}."""
    model = _model()
    cols = model.get_booster().feature_names
    row = _features(sentence, records)
    X = pd.DataFrame([row])[cols]

    # contributions in log-odds; the last column is the base value
    contribs = model.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)[0]
    base = contribs[-1]
    total = contribs.sum()
    score = round(100 * _sigmoid(total))

    reasons = []
    for name, c in zip(cols, contribs[:-1]):
        points = round(100 * (_sigmoid(base + c) - _sigmoid(base)))  # approx. effect in % points
        if points == 0:
            continue
        high = row[name] > HIGH_IF_ABOVE.get(name, 0)
        label = LABELS.get(name, (name, name))[0 if high else 1]
        reasons.append((label, points))
    reasons.sort(key=lambda r: abs(r[1]), reverse=True)
    return {"score": score, "reasons": reasons[:3]}