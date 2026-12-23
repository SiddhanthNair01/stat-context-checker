import re
import requests
import trafilatura
import pdfplumber

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "en-IN,en;q=0.9",
}


def _download(url: str) -> str | None:
    """Try trafilatura first; if the site blocks it, retry like a normal browser."""
    html = trafilatura.fetch_url(url)
    if html:
        return html
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code == 200 and r.text:
            return r.text
    except requests.RequestException:
        pass
    return None


def text_from_url(url: str) -> dict:
    """Download a web page and return its main article text plus metadata."""
    html = _download(url)
    if html is None:
        raise ValueError("Could not download that page. Try pasting the text instead.")
    text = trafilatura.extract(html, include_tables=True, include_comments=False)
    if not text:
        raise ValueError("No article text found (paywall or JavaScript-only page?).")
    if len(text) < 300 or re.search(r"checking your browser|enable javascript|security check|"r"are you a robot|access denied|captcha", text[:600], re.I):
        raise ValueError("This site blocked automatic reading (it showed a browser security check). ""Copy the article text and use 'Paste text' instead.")
    meta = trafilatura.extract_metadata(html)
    return {
        "text": text,
        "title": meta.title if meta else None,
        "date": meta.date if meta else None,
        "source": url,
    }

def text_from_pdf(file) -> dict:
    """Accepts a file path or an uploaded file object."""
    pages = []
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    text = "\n".join(pages)
    if len(text.strip()) < 50:
        raise ValueError("This PDF looks scanned (no text layer).")
    return {"text": text, "title": None, "date": None, "source": "uploaded PDF"}


def split_sentences(text: str) -> list[str]:
    """Simple splitter for now; Phase 6 replaces it with spaCy."""
    text = re.sub(r"\s+", " ", text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]

import lxml.html
from urllib.parse import urlparse

# Websites that count as "official sources"
OFFICIAL = re.compile(
    r"(\.gov\.in|\.nic\.in|rbi\.org\.in|worldbank\.org|imf\.org|\.un\.org|oecd\.org|\.gov)$", re.I)


def source_links(url: str) -> list[str]:
    """Links inside an article that point to an official source or a PDF report."""
    html = requests.get(url, headers=HEADERS, timeout=30).text
    doc = lxml.html.fromstring(html)
    doc.make_links_absolute(url)  # turn "/report.pdf" into a full link

    found = []
    for a in doc.iter("a"):
        href = (a.get("href") or "").strip()
        if not href.startswith("http"):
            continue
        parts = urlparse(href)
        host = parts.netloc.lower().split(":")[0]
        own_site = urlparse(url).netloc.lower().replace("www.", "").split(".")[0]
        if own_site in host:
            continue  # the news site's own files (e.g. Outlook's PDFs)
        if parts.path.strip("/") == "":
            continue  # a bare homepage, not a specific report
        is_official = OFFICIAL.search(host)
        is_pdf = parts.path.lower().endswith(".pdf")
        
        if (is_official or is_pdf) and href not in found:
            found.append(href)
    return found