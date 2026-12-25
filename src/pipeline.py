"""The glue: article text in -> one result per claim sentence out.
Kept separate from the app so it can be tested without a browser."""
import re
from collections import defaultdict
from urllib.parse import urlparse

from src.claims import find_claims
from src.context import background
from src.drivers import drivers_for
from src.mospi import check_against_mospi
from src.official_data import check_against_world_bank
from src.red_flags import Flag, check, mixed_shares, share_basis
from src.scale import scale_note
from src.sceptic import sceptic_questions
from src.scorer import score_claim
from src.structure import drop_date_only, sentences, structure_claims
from src.verify import verify_claims

# How flags map to verdicts (derived from the 100 hand-labelled gold claims)
CONTEXT_FLAGS = {"no_base_value", "no_period", "no_definition", "causal_credit", "unclear_share", "mixed_share"}
UNCHECKABLE = {"no_source"}
FRAMING = {"calculation_error"}

# The same four labels as the hand-labelled gold set, so the app can be evaluated against it
VERDICTS = {
    "Verified": "The claim gives its context: a starting point, a period and a source.",
    "Missing context": "Key context is missing, such as the starting point or period, or credit is claimed for a change.",
    "Misleading framing": "The numbers don't add up or don't match official data or the source, "
                          "or emotive wording frames a number that lacks context.",
    "Can't verify": "No source is given, or it's an estimate, forecast or plan rather than a measured figure.",
}


# official publishers: in their own releases they ARE the source, even if no sentence says "according to"
OFFICIAL_SITES = {"pib.gov.in": "PIB, Government of India", "rbi.org.in": "Reserve Bank of India",
                  "mospi.gov.in": "MoSPI", "commerce.gov.in": "Ministry of Commerce and Industry",
                  "finmin.gov.in": "Ministry of Finance"}


def official_publisher(url: str | None) -> str | None:
    """'https://www.pib.gov.in/...' -> 'PIB, Government of India'; any other .gov.in/.nic.in site -> its domain."""
    host = urlparse(url or "").netloc.lower().removeprefix("www.")
    for site, name in OFFICIAL_SITES.items():
        if host == site or host.endswith("." + site):
            return name
    if re.search(r"\.(gov|nic)\.in$", host):
        return f"Government of India website ({host})"
    return None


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
    """Rules derived from the gold labels (see README: Verdict definitions)."""
    if ((official and official["status"] == "differs")
            or (source or {}).get("verdict") == "contradicted"
            or flag_codes & FRAMING):
        return "Misleading framing"
    if "vague_language" in flag_codes and flag_codes & CONTEXT_FLAGS:
        return "Misleading framing"
    if flag_codes & UNCHECKABLE:
        return "Can't verify"
    if flag_codes & (CONTEXT_FLAGS | {"vague_language"}):
        return "Missing context"
    return "Verified"


def analyse(article_text: str, source_text: str | None = None, max_claims: int = 15,
            ask_sceptic: bool = True, publisher: str | None = None) -> list[dict]:
    """publisher: an official body whose own release this is (its measured figures count as sourced)."""
    """Every statistical claim in the text, with its records, checks, flags, score and background."""
    found = [c["sentence"] for c in find_claims(sentences(article_text))]
    claim_sentences = drop_date_only(found)[:max_claims]
    if not claim_sentences:
        return []

    records = structure_claims(claim_sentences, article_text)
    # if the article names a source anywhere, measured figures in it count as sourced
    article_has_source = any(r.cited_source for r in records)
    # shares by count (tariff lines) and by value (trade value) side by side are easy to confuse
    article_mixes_shares = mixed_shares(records)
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
            if publisher and not r.cited_source and not r.is_estimate:
                r = r.model_copy(update={"cited_source": publisher})  # the release's author is its source
            flags = check(r)  # flags judge the sentence as written
            if article_has_source and not r.is_estimate:
                flags = [f for f in flags if f.code != "no_source"]
            # flag a share when the article mixes bases, unless this sentence itself gives both
            if (article_mixes_shares and r.is_share and share_basis(r.share_of)
                    and not mixed_shares(recs)):
                flags.append(Flag("mixed_share",
                                  f"This share is of {r.share_of}; the article also gives shares "
                                  "measured a different way (by count vs by value).",
                                  "Are these percentages measuring the same thing?"))
            # official checks and drivers use the article's reporting period first
            # (a sentence's own period can be the comparison period, e.g. "against Q2 of FY 2025-26")
            r_ctx = r.model_copy(update={"period": r.period_from_article or r.period})
            official = None if r.is_estimate else official_check(r_ctx)  # don't check forecasts
            try:
                scale = scale_note(r)  # big money figures next to the size of the economy or trade
            except Exception:
                scale = None
            figures.append({
                "record": r,
                "flags": flags,
                "official": official,
                "scale": scale,
                "drivers": drivers_for(r_ctx),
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
    # one extra Gemini call: neutral questions under each claim (skipped if it fails)
    questions = {}
    if ask_sceptic:
        try:
            questions = sceptic_questions(results)
        except Exception:
            questions = {}
    for i, r in enumerate(results):
        r["sceptic"] = questions.get(i, [])
    return results
