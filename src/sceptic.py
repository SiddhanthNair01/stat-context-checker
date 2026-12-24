"""'A sceptic might ask': 1-2 neutral questions under each claim, written by Gemini.
Verified claims get them too: an accurate official number can still be framed to look bigger than it is.
They are questions only, never answers, so the app doesn't claim facts it hasn't checked."""
import re
import time

from google.genai import errors
from pydantic import BaseModel

from src.llm import MODEL_ID, RETRY_CODES, client


class Questions(BaseModel):
    claim_id: int
    questions: list[str]


PROMPT = """You help newspaper readers think critically about statistics. For each numbered claim,
write at most 2 short questions an experienced, neutral analyst would ask before trusting it.
Good questions probe:
- what the number measures (e.g. an additional rate on top of an existing one, a gross vs a net figure)
- the denominator: a share of what (number of items or their value)?
- the starting point: what was the situation before, and how much of the change already existed?
- scale: how big is this compared with the relevant total?
- what it leaves out: offsetting costs, conditions, or how it will be implemented.
Rules:
- Ask questions only. Never answer them, never state facts, and never add numbers that aren't in the claim.
- Be neutral: the same question must make sense whichever government, party or company made the claim.
- Don't repeat the questions listed under "already asked".
- Under 25 words each, ending with a question mark. Return an empty list if nothing useful is left to ask.
- claim_id: the [number] of the claim."""

MAX_WORDS = 25


def _clean(question: str, sentence: str) -> str | None:
    """Keep a question only if it is short, really a question, and adds no numbers of its own."""
    q = question.strip()
    if not q.endswith("?") or len(q.split()) > MAX_WORDS:
        return None
    if any(n not in sentence for n in re.findall(r"\d+(?:\.\d+)?", q)):
        return None  # a number the claim doesn't contain = Gemini adding facts
    return q


def sceptic_questions(results: list[dict], retries: int = 3) -> dict[int, list[str]]:
    """{result index: [questions]} for every claim. One Gemini call per article."""
    flagged = list(range(len(results)))
    if not flagged:
        return {}
    lines = []
    for i in flagged:
        asked = {fl.question for f in results[i]["figures"] for fl in f["flags"]}
        lines.append(f"[{i}] {results[i]['sentence']}\n    already asked: {' | '.join(sorted(asked)) or 'nothing'}")

    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=f"{PROMPT}\n\nClaims:\n" + "\n".join(lines),
                config={"response_mime_type": "application/json",
                        "response_schema": list[Questions], "temperature": 0},
            )
            break
        except errors.APIError as e:
            if e.code in RETRY_CODES and attempt < retries - 1:
                time.sleep(5 * 2 ** attempt)
            else:
                raise

    out = {}
    for item in response.parsed or []:
        if item.claim_id in flagged:
            sentence = results[item.claim_id]["sentence"]
            kept = [q for q in (_clean(q, sentence) for q in item.questions) if q]
            if kept:
                out[item.claim_id] = kept[:2]
    return out
