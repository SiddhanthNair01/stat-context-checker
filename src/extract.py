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