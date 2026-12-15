from src.verify import nli

print("Labels from the model's config:", nli().model.config.id2label)

pairs = [
    ("A man is eating food.", "A man is eating something."),  # obviously SUPPORTED
    ("A man is eating food.", "A man is sleeping."),          # obviously CONTRADICTED
    ("A man is eating food.", "The man is hungry."),          # obviously NOT SETTLED
]
for premise, claim in pairs:
    scores = nli().predict([(premise, claim)], apply_softmax=True)[0]
    print(f"\n{claim}\n  raw scores by position [0, 1, 2]: {[round(float(s), 2) for s in scores]}")