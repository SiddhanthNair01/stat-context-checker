from src.extract import source_links

urls = [u.strip() for u in open("data/raw/gold_urls.txt", encoding="utf-8") if u.strip()]
with_source = 0
for url in urls:
    try:
        links = source_links(url)
    except Exception as e:
        print("ERROR", url, e)
        continue
    with_source += bool(links)
    print(f"\n{url}\n  -> {len(links)} official link(s)")
    for l in links[:5]:
        print("    ", l)

print(f"\n{with_source}/{len(urls)} articles link at least one official source")