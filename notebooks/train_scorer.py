"""Train the 'missing context' scorer on fact-checker verdicts, and explain it with SHAP."""
import os

import matplotlib
matplotlib.use("Agg")  # save plots to files instead of opening windows
import matplotlib.pyplot as plt
import pandas as pd
import shap
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

df = pd.read_csv("data/raw/scorer_features.csv")
X, y = df.drop(columns="label"), df["label"]
print(f"{len(df)} claims | share labelled 'problem': {y.mean():.2f}")

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42)

# Model 1: logistic regression (simple baseline)
logit = LogisticRegression(max_iter=1000).fit(X_train, y_train)
auc_logit = roc_auc_score(y_test, logit.predict_proba(X_test)[:, 1])

# Model 2: XGBoost
# Domain knowledge: a red flag may only RAISE the risk, never lower it.
# (1 = can only push the score up; features not listed are left free.)
RISE_ONLY = {c: 1 for c in X.columns if c.startswith("flag_")}
RISE_ONLY["n_vague_words"] = 1

model = xgb.XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05,
                          subsample=0.8, eval_metric="auc", random_state=42,
                          monotone_constraints=RISE_ONLY)
model.fit(X_train, y_train)
auc_xgb = roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])

# 5-fold cross-validation: a steadier estimate than one test split
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_auc = cross_val_score(model, X, y, cv=cv, scoring="roc_auc")

print(f"\nTest AUC  - logistic regression: {auc_logit:.3f}")
print(f"Test AUC  - XGBoost:             {auc_xgb:.3f}")
print(f"5-fold CV AUC - XGBoost: {cv_auc.mean():.3f} (+/- {cv_auc.std():.3f})")
print("(0.5 = coin flip, 1.0 = perfect)")

# SHAP: which features push the score up or down
os.makedirs("assets", exist_ok=True)
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X_test)
shap.summary_plot(shap_values, X_test, show=False)
plt.tight_layout()
plt.savefig("assets/shap_summary.png", dpi=150)
print("\nSaved SHAP plot to assets/shap_summary.png")

importance = pd.Series(abs(shap_values).mean(axis=0), index=X.columns).sort_values(ascending=False)
print("\nMost important features (mean |SHAP|):")
print(importance.round(3).to_string())

model.save_model("assets/scorer.json")
print("\nSaved model to assets/scorer.json")