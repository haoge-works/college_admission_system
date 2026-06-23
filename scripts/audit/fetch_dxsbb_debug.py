import httpx
from bs4 import BeautifulSoup
import re

URLS = [
    ("2023 文科", "https://www.dxsbb.com/news/136913.html"),
    ("2023 理科", "https://www.dxsbb.com/news/136915.html"),
    ("2024 文科", "https://www.dxsbb.com/news/146448.html"),
]

client = httpx.Client(timeout=30, follow_redirects=True, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
})

q = chr(34)  # double quote
sq = chr(39) # single quote

for label, url in URLS:
    print(f"\n{'='*80}")
    print(f"=== {label}: {url}")
    print(f"{'='*80}")
    try:
        resp = client.get(url)
        resp.encoding = 'utf-8'
        text = resp.text

        tables_found = re.findall(r'<(table|tbody|thead)[^>]*>', text, re.IGNORECASE)
        print(f"Found <table/tbody/thead> tags: {tables_found[:10]}")

        pat = 'class=' + q + 'table' + q
        pat2 = "class=" + sq + "table" + sq
        has_table_html = pat in text or pat2 in text or '<table' in text
        print(f"Has <table> tag: {'<table' in text}")
        print(f"Has class=table: {pat in text or pat2 in text}")

        soup = BeautifulSoup(text, 'html.parser')

        for cls in ['article-content', 'post-content', 'entry-content', 'content', 'main']:
            div = soup.find('div', class_=cls)
            if div:
                tables = div.find_all('table')
                print(f"div.{cls}: {len(tables)} tables found")
                if tables:
                    for ti, t in enumerate(tables):
                        rows = t.find_all('tr')
                        print(f"  Table #{ti}: {len(rows)} rows")
                        for r in rows[:3]:
                            print(f"    {[c.get_text(strip=True) for c in r.find_all(['th','td'])]}")

        pres = soup.find_all('pre')
        codes = soup.find_all('code')
        ps = soup.find_all('p')
        print(f"\n<pre> elements: {len(pres)}, <code>: {len(codes)}")

        for p in ps:
            txt = p.get_text(strip=True)
            if re.search(r'\d{3}\s+\d+', txt):
                print(f"  <p> with score-like data: {txt[:100]}")

        imgs = soup.find_all('img')
        print(f"<img> elements: {len(imgs)}")
        for img in imgs[:3]:
            src = img.get('src', '')
            alt = img.get('alt', '')
            if '分' in alt or '段' in alt or 'table' in src.lower():
                print(f"  img src={src[:80]} alt={alt[:60]}")

    except Exception as e:
        print(f"  ERROR: {e}")

client.close()
print("\nDone.")
