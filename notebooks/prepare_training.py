import pandas as pd

india = pd.read_csv("data/raw/india_labelled.csv")
cb = pd.read_csv("data/raw/claimbuster_converted.csv")  # columns: sentence, label

# Your 300 hand-labelled rows = test set (never trained on)
test = india[india["my_label"].notna()].copy()
test["label"] = test["my_label"].astype(int)

# Everything else = training data
train = pd.concat([india[india["my_label"].isna()][["sentence", "label"]],
                   cb[["sentence", "label"]]]).dropna()
train["label"] = train["label"].astype(int)
train = train.drop_duplicates("sentence")

train.to_csv("data/raw/train.csv", index=False)
test[["sentence", "label"]].to_csv("data/raw/test_detector.csv", index=False)

print("Training rows:", len(train))
print(train["label"].value_counts().to_string())
print("\nTest rows:", len(test))
print(test["label"].value_counts().to_string())