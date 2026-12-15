"""Check claims against a source document: embeddings find the passage, NLI judges it."""
import re
from functools import lru_cache

from sentence_transformers import CrossEncoder, SentenceTransformer, util

from src.structure import sentences

EMBED = "sentence-transformers/all-MiniLM-L6-v2"  # small, fast embedding model
NLI = "cross-encoder/nli-deberta-v3-small"        # reads (passage, claim) -> supports or not
MIN_SIMILARITY = 0.35                             # below this: "not found in source"
VERDICT_NAMES = {"entailment": "supported", "contradiction": "contradicted", "neutral": "not settled"}


@lru_cache
def embedder():
    return SentenceTransformer(EMBED)


@lru_cache
def nli():
    return CrossEncoder(NLI)


def nli_labels():
    """Read the label order from the model itself instead of guessing it."""
    id2label = nli().model.config.id2label
    return [id2label[i].lower() for i in range(len(id2label))]


def chunk(text: str, size: int = 3, step: int = 2) -> list[str]:
    """Overlapping 3-sentence passages, so a fact split across sentences isn't lost.
    Joins single line breaks first: PDFs wrap lines mid-sentence."""
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)  # single \n -> space; blank lines stay
    s = sentences(text)
    return [" ".join(s[i:i + size]) for i in range(0, max(len(s) - 1, 1), step)]


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))


def missing_numbers(claim: str, passage: str) -> list[str]:
    """Numbers in the claim that don't appear in the passage."""
    in_passage = set(_numbers(passage))
    return [n for n in _numbers(claim) if n not in in_passage]


def verify_claims(claims: list[str], source_text: str) -> list[dict]:
    chunks = chunk(source_text)
    if not claims or not chunks:
        return []
    # encode the source once, then compare every claim with every passage
    sims = util.cos_sim(embedder().encode(claims, convert_to_tensor=True),
                        embedder().encode(chunks, convert_to_tensor=True))
    labels = nli_labels()

    results = []
    for i, claim in enumerate(claims):
        j = int(sims[i].argmax())
        similarity = float(sims[i][j])
        passage = chunks[j]
        result = {"claim": claim, "passage": passage, "similarity": round(similarity, 3)}

        if similarity < MIN_SIMILARITY:
            result["verdict"] = "not found in source"
        else:
            scores = nli().predict([(passage, claim)], apply_softmax=True)[0]
            scores = dict(zip(labels, map(float, scores)))
            result["verdict"] = VERDICT_NAMES.get(max(scores, key=scores.get))
            result["scores"] = {VERDICT_NAMES.get(k, k): round(v, 2) for k, v in scores.items()}
            result["missing_numbers"] = missing_numbers(claim, passage)
            # NLI is literal and weak with numbers: if it can't decide, but every
            # number matches a close passage, treat it as likely supported
            if (result["verdict"] == "not settled" and not result["missing_numbers"]
                    and similarity >= 0.6):
                result["verdict"] = "likely supported (numbers match)"
        results.append(result)
    return results