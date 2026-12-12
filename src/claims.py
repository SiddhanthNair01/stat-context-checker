"""Find statistical claims in sentences, using our fine-tuned model."""
from transformers import pipeline

MODEL_ID = "SiddhanthNair01/stat-claim-detector"
_clf = None  # the model loads only the first time it's needed


def _get_classifier():
    global _clf
    if _clf is None:
        _clf = pipeline("text-classification", model=MODEL_ID, truncation=True)
    return _clf


def _is_claim(label):
    # the model names its classes LABEL_0 / LABEL_1 unless we renamed them
    return label in ("LABEL_1", "1", "STAT_CLAIM")


def find_claims(sentences, threshold=0.5):
    """Return the sentences the model thinks are statistical claims."""
    if not sentences:
        return []
    results = _get_classifier()(sentences, batch_size=16)
    claims = []
    for sentence, r in zip(sentences, results):
        # score = how sure the model is that this sentence is a claim
        score = r["score"] if _is_claim(r["label"]) else 1 - r["score"]
        if score >= threshold:
            claims.append({"sentence": sentence, "score": round(score, 3)})
    return claims