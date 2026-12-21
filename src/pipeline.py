"""The glue: article text in -> one result per claim sentence out.
Kept separate from the app so it can be tested without a browser."""
from collections import defaultdict

from src.claims import find_claims
from src.context import background
from src.drivers import drivers_for
from src.mospi import check_against_mospi
from src.official_data import check_against_world_bank
from src.red_flags import check
from src.scorer import score_claim
from src.structure import drop_date_only, sentences, structure_claims
from src.verify import verify_claims

# Flags that mean "context is missing" (vague wording and extraction problems don't count)
CONTEXT_FLAGS = {"no_base_value", "no_period", "no_source", "no_definition",
                 "nominal_money", "causal_credit"}

# The same four labels as the hand-labelled gold set, so the app can be evaluated against it
VERDICTS = {
    "Verified": "Matches official data or the source, with enough context.",
    "Missing context": "The number may be right, but key context is missing.",
    "Misleading framing": "The number doesn't match official data or the source.",
    "Can't verify": "Not enough information to check this claim.",
}


def official_check(record):
    """MoSPI for quarterly Indian GDP/GVA, World Bank for annual figures; None if neither fits."""
    for fn in (check_against_mospi, check_against_world_bank):
        try:
            result = fn(record)
        except Exception:
            result = None
        if result and result.get("status") in ("matches", "differs"):
            return {**result, "by": "MoSPI" if fn is check_against_mospi else "World Bank"}
    return None


def verdict_for(flag_codes: set, official, source) -> str:
    source_verdict = (source or {}).get("verdict", "")
    if (official and official["status"] == "differs") or source_verdict == "contradicted":
        return "Misleading framing"
    missing = flag_codes & CONTEXT_FLAGS
    confirmed = (official and official["status"] == "matches") or source_verdict.startswith(
        ("supported", "likely supported"))
    if confirmed:
        # official data pins down the period, source and comparison, so those flags are answered
        if official and official["status"] == "matches":
            missing = missing - {"no_base_value", "no_period", "no_source", "no_definition"}
        return "Verified" if len(missing) <= 1 else "Missing context"
    if len(missing) >= 2:
        return "Missing context"
    return "Can't verify"


def analyse(article_text: str, source_text: str | None = None, max_claims: int = 15) -> list[dict]:
    """Every statistical claim in the text, with its records, checks, flags, score and background."""
    found = [c["sentence"] for c in find_claims(sentences(article_text))]
    claim_sentences = drop_date_only(found)[:max_claims]
    if not claim_sentences:
        return []

    records = structure_claims(claim_sentences, article_text)
    by_sentence = defaultdict(list)
    for r in records:
        by_sentence[r.sentence].append(r)

    source_checks = {}
    if source_text:
        for s in verify_claims(claim_sentences, source_text):
            source_checks[s["claim"]] = s

    results = []
    for sentence in claim_sentences:
        recs = by_sentence.get(sentence, [])
        source = source_checks.get(sentence)
        figures = []
        for r in recs:
            flags = check(r)
            official = official_check(r)
            figures.append({
                "record": r,
                "flags": flags,
                "official": official,
                "drivers": drivers_for(r),
                "background": background(r),
                "verdict": verdict_for({f.code for f in flags}, official, source),
            })
        # the sentence's overall verdict = the most serious one among its figures
        order = ["Misleading framing", "Missing context", "Can't verify", "Verified"]
        overall = min((f["verdict"] for f in figures), key=order.index, default="Can't verify")
        results.append({
            "sentence": sentence,
            "figures": figures,
            "source": source,
            "score": score_claim(sentence, recs) if recs else None,
            "verdict": overall,
        })
    return results
