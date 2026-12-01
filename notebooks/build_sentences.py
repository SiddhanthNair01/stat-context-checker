import time
import pandas as pd
from src.extract import text_from_url, split_sentences

rows = []
urls = [u.strip() for u in open("data/raw/urls.txt", encoding="utf-8") if u.strip()]
for i, url in enumerate(urls, 1):
    try:
        article = text_from_url(url)
        for s in split_sentences(article["text"]):
            rows.append({"url": url, "sentence": s})
        print(f"{i}/{len(urls)} ok: {url[:70]}")
    except Exception as e:
        print(f"{i}/{len(urls)} FAILED: {url[:70]} ({e})")
    time.sleep(1)  # be polite to news sites

df = pd.DataFrame(rows).drop_duplicates("sentence")
df.to_csv("data/raw/india_sentences.csv", index=False)
print(f"\nSaved {len(df)} sentences from {df.url.nunique()} articles")