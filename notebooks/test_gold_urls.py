import time
from src.extract import text_from_url

urls = [u.strip() for u in open("data/raw/gold_urls.txt", encoding="utf-8") if u.strip()]
ok = 0
for i, url in enumerate(urls, 1):
    try:
        article = text_from_url(url)
        words = len(article["text"].split())
        print(f"{i:2}. OK      {words:5} words  {url[:70]}")
        ok += 1
    except Exception as e:
        print(f"{i:2}. FAILED  {url[:70]}\n      ({e})")
    time.sleep(1)

print(f"\n{ok} of {len(urls)} readable")