"""Stat Context Checker: paste a news link, text, PDF or screenshot -> every statistic, checked."""
import re

import streamlit as st

from src.charts import chart_flags, guess_mime, lie_factor, read_image
from src.extract import source_links, text_from_pdf, text_from_url
from src.pipeline import VERDICTS, analyse, official_publisher

st.set_page_config(page_title="Stat Context Checker", page_icon="📊", layout="wide")

BADGE = {"Verified": "🟢", "Missing context": "🟠", "Misleading framing": "🔴", "Can't verify": "⚪"}
LABEL = {"Verified": "Verified", "Missing context": "Missing context",
         "Misleading framing": "Doesn't match the data", "Can't verify": "Can't verify"}
MAX_RUNS = 10  # per browser session: protects the free Gemini quota
EXAMPLE_URL = ("https://www.businesstoday.in/india/story/indias-real-gdp-rises-7-9-to-rs81-39-lakh-crore-"
               "in-q2-fy27-as-capital-formation-jumps-10-4-570307-2026-11-30")
st.session_state.setdefault("runs", 0)
st.session_state.setdefault("url", "")


# ---------- cached work (same input -> no repeat Gemini/MoSPI calls for a day) ----------
@st.cache_data(show_spinner=False, ttl=86400)
def cached_analyse(text, source_text, publisher=None):
    return analyse(text, source_text, publisher=publisher)


@st.cache_data(show_spinner=False, ttl=86400)
def cached_url(url):
    return text_from_url(url)


@st.cache_data(show_spinner=False, ttl=86400)
def cached_links(url):
    try:
        return source_links(url)
    except Exception:
        return []


@st.cache_data(show_spinner=False, ttl=86400)
def cached_image(data, mime):
    return read_image(data, mime)


# ---------- how one claim is shown ----------
def show_result(r):
    st.markdown(f"> {r['sentence']}")
    st.caption(VERDICTS[r["verdict"]])
    shown_cards = set()
    for f in r["figures"]:
        rec = f["record"]
        value = rec.value if rec.value and rec.value.strip().lower() not in ("null", "none") else "—"
        line = f"**{rec.metric}:** {value}"
        if rec.change:
            line += f" (change: {rec.change})"
        line += f" · period: {rec.period or '—'} · source named: {rec.cited_source or '—'}"
        st.markdown(line)

        if f["official"]:
            o = f["official"]
            icon = "✅" if o["status"] == "matches" else "⚠️"
            st.markdown(f"{icon} **Official data ({o['by']}):** {o['note']}")
            if o.get("context"):
                st.caption(o["context"])

        if f.get("scale"):
            st.markdown(f"📏 **For scale:** {f['scale']['text']}")
            st.caption(f"Source: {f['scale']['source']}")

        if f["flags"]:
            st.markdown("**What's missing or worth asking**")
            for fl in f["flags"]:
                st.markdown(f"- {fl.message} _Ask: {fl.question}_")

        if f["drivers"]:
            st.markdown("**What's behind the number** (official data)")
            for d in f["drivers"]:
                st.markdown(f"- **{d['label']}:** {d['value']}  \n  {d['note']}")
            st.caption("Source: " + "; ".join(sorted({d["source"] for d in f["drivers"]})))

        bg = f["background"]
        if bg and bg["card"] not in shown_cards:
            shown_cards.add(bg["card"])
            st.markdown(f"**Background: {bg['card']}**")
            for c in bg["caveats"]:
                st.markdown(f"- {c}")
            st.markdown("_Questions to ask:_ " + " · ".join(bg["questions"]))
        st.divider()

    if r.get("sceptic"):
        st.markdown("**🧐 A sceptic might ask**")
        for q in r["sceptic"]:
            st.markdown(f"- {q}")
        st.caption("Questions written by AI to prompt your own checking; they are not findings.")

    if r["source"]:
        s = r["source"]
        st.markdown(f"**Source report check:** {s['verdict']} (similarity {s['similarity']})")
        st.caption(s["passage"][:500])
        if s.get("missing_numbers"):
            st.caption(f"Numbers not found in that passage: {', '.join(s['missing_numbers'])}")

    if r["score"]:
        reasons = "; ".join(f"{label} ({pts:+d})" for label, pts in r["score"]["reasons"])
        st.caption(f"Context-risk hint: {r['score']['score']}/100 · {reasons}. "
                   "A rough signal from a model trained on fact-checks, not a verdict.")


def show_results(results):
    if not results:
        st.info("No statistical claims found in this text.")
        return
    counts = {v: sum(r["verdict"] == v for r in results) for v in BADGE}
    cols = st.columns(4)
    for col, (v, n) in zip(cols, counts.items()):
        col.metric(f"{BADGE[v]} {LABEL[v]}", n)
    for r in results:
        with st.expander(f"{BADGE[r['verdict']]} {LABEL[r['verdict']]}: {r['sentence'][:120]}"):
            show_result(r)


# ---------- page ----------
st.title("📊 Stat Context Checker")
st.caption("Finds the statistics in a news article, checks them against official data, and shows "
           "the context a reader needs. A reading aid, not a fact-check verdict.")

with st.expander("About: how it works and its limits"):
    st.markdown("""
1. **Finds claims** with a fine-tuned DistilBERT model (F1 0.95 on hand-checked Indian news).
2. **Structures each claim** (metric, value, change, period, source) with Gemini, then checks Gemini didn't invent numbers.
3. **Checks official data**: MoSPI (quarterly GDP/GVA, CPI, jobs) and the World Bank.
4. **Red flags**: missing starting value, period, source, definition; money not adjusted for inflation; credit claimed for a change; a share that doesn't say what it is a share of, or shares by count mixed with shares by value.
5. **Background**: standard caveats, questions to ask, and live figures from the same period.
6. **For scale**: big money figures shown against India's GDP or total trade (World Bank), per year if spread over several years.
7. **A sceptic might ask**: for every claim, even verified ones, neutral questions written by AI (questions only: no answers, no new numbers).

**Limits:** official data covers GDP, GVA, inflation, unemployment and poverty only; claims about other topics get flags and background, not a data check. Models make mistakes: always read the source.
Every caveat is written to be true whichever party is in power. The app confirms good news as readily as it flags missing context.
""")

mode = st.radio("What do you want to check?", ["Link", "Paste text", "PDF", "Image / screenshot"],
                horizontal=True)

text, image = None, None
if mode == "Link":
    if st.button("Try an example (GDP article)"):
        st.session_state.url = EXAMPLE_URL
    url = st.text_input("News article link", key="url")
elif mode == "Paste text":
    text = st.text_area("Article text", height=200) or None
elif mode == "PDF":
    pdf = st.file_uploader("Upload a PDF", type="pdf")
else:
    image = st.file_uploader("Upload a chart or a screenshot", type=["png", "jpg", "jpeg", "webp"])

with st.expander("Optional: add the original source report (PDF)"):
    source_pdf = st.file_uploader("Source report", type="pdf", key="source")

ready = (mode == "Link" and st.session_state.url) or text or (mode == "PDF" and pdf) or image
if st.button("Check statistics", type="primary", disabled=not ready):
    if st.session_state.runs >= MAX_RUNS:
        st.warning("You've reached this session's limit (it keeps the free service running). Please come back later.")
        st.stop()
    st.session_state.runs += 1

    source_text, publisher = None, None
    if source_pdf:
        try:
            source_text = text_from_pdf(source_pdf)["text"]
        except ValueError as e:
            st.warning(f"Source report skipped: {e}")

    try:
        if mode == "Link":
            with st.spinner("Reading the article..."):
                article = cached_url(st.session_state.url)
            text = article["text"]
            if article.get("title"):
                st.subheader(article["title"])
            publisher = official_publisher(st.session_state.url)
            links = cached_links(st.session_state.url)
            if publisher:
                st.caption(f"Official release by {publisher}: its measured figures count as sourced "
                           "(targets and plans still can't be verified).")
            elif links:
                st.markdown("**Possible sources linked in the article:** " + " · ".join(links[:5]))
            else:
                st.caption("This article doesn't link an official source.")
        elif mode == "PDF":
            text = text_from_pdf(pdf)["text"]
    except ValueError as e:
        st.error(str(e))
        st.stop()
    except Exception:
        st.error("Something went wrong reading that input. Try pasting the text instead.")
        st.stop()

    if image:
        with st.spinner("Reading the image..."):
            try:
                reading = cached_image(image.getvalue(), guess_mime(image.name))
            except Exception as e:
                st.error(str(e) if isinstance(e, ValueError) else "Couldn't read this image. Please try again.")
                st.stop()
        left, right = st.columns([1, 1])
        left.image(image, use_container_width=True)
        with right:
            if reading.chart:
                lf = lie_factor(reading.chart)
                if lf:
                    st.metric("Lie factor", lf, help="Change as drawn ÷ real change. 1.0 = honest; above 1.5 = exaggerated.")
                flags = chart_flags(reading.chart)
                st.markdown("**Chart checks**")
                for fl in flags or [{"message": "No common chart tricks detected.", "question": ""}]:
                    st.markdown(f"- {fl['message']} " + (f"_Ask: {fl['question']}_" if fl["question"] else ""))
            else:
                st.markdown(f"Read as: **{reading.kind}**")
        with st.expander("Text read from the image"):
            st.text(reading.text)
        has_claim_text = reading.kind in ("text", "both") and re.search(r"\d", reading.text or "")
        text = reading.text if has_claim_text else None

    if text:
        with st.spinner("Finding and checking the statistics (about a minute)..."):
            try:
                results = cached_analyse(text, source_text, publisher)
            except Exception:
                st.error("The analysis failed (the AI or data service may be busy). Please try again in a minute.")
                st.stop()
        show_results(results)
