"""Fetch Yunnan score segment articles"""
import httpx
from bs4 import BeautifulSoup

articles = {
    2025: 'https://www.ynzs.cn/html/content/8040.html',
    2024: 'https://www.ynzs.cn/html/content/5994.html',
    2023: 'https://www.ynzs.cn/html/content/5928.html',
}

for year, url in articles.items():
    print(f'\n=== {year} ===')
    r = httpx.get(url, timeout=15, follow_redirects=True)
    soup = BeautifulSoup(r.text, 'html.parser')
    # Get article content
    content = soup.select_one('.content, .article-content, #content, .detail-content, .main')
    if not content:
        content = soup
    text = content.get_text('\n', strip=True)
    # Print first 300 chars
    print(text[:300])
    print('...')
    # Look for tables
    tables = soup.select('table')
    print(f'Tables found: {len(tables)}')
    for i, tbl in enumerate(tables[:2]):
        rows = tbl.select('tr')
        print(f'  Table {i}: {len(rows)} rows')
        for row in rows[:5]:
            cells = row.select('td, th')
            print(f'    {" | ".join(c.get_text(strip=True) for c in cells)}')
