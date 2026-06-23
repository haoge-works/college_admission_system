import httpx
from bs4 import BeautifulSoup

client = httpx.Client(timeout=30, follow_redirects=True, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
})

# 2024 文科 - the only page with HTML table
resp = client.get("https://www.dxsbb.com/news/146448.html")
resp.encoding = 'utf-8'
soup = BeautifulSoup(resp.text, 'html.parser')

# Find the content div
content = soup.find('div', class_='content')
if content:
    tables = content.find_all('table')
    print(f"Tables in content div: {len(tables)}")

    # Check for any title/subject indicator near/inside the table
    # Look at all text nodes before each table
    for ti, table in enumerate(tables):
        print(f"\n--- Table #{ti} ---")

        # Get preceding sibling text for context
        prev = table.find_previous_sibling()
        if prev:
            print(f"  Previous sibling: {prev.name} -> {prev.get_text(strip=True)[:100]}")

        # Get all text between <table> and first <tr>
        caption = table.find('caption')
        if caption:
            print(f"  Caption: {caption.get_text(strip=True)}")

        rows = table.find_all('tr')
        print(f"  Total rows: {len(rows)}")

        for ri, row in enumerate(rows):
            tag = row.find_all(['th', 'td'])
            vals = [c.get_text(strip=True) for c in tag]
            if ri < 5 or ri >= len(rows) - 3:
                print(f"  Row {ri}: {vals}")
            elif ri == 5:
                print(f"  ... ({len(rows) - 8} rows omitted) ...")

        # Check rowspan/colspan
        for ri in range(min(3, len(rows))):
            cells = rows[ri].find_all(['th', 'td'])
            for ci, c in enumerate(cells):
                rs = c.get('rowspan', 1)
                cs = c.get('colspan', 1)
                if int(rs) > 1 or int(cs) > 1:
                    print(f"  Cell [{ri},{ci}]: rowspan={rs} colspan={cs} text={c.get_text(strip=True)[:30]}")

    # Check for other tables outside content div
    all_tables = soup.find_all('table')
    print(f"\nTotal tables on page: {len(all_tables)}")

    # Print ALL img alt text to understand what subjects are available
    print(f"\n--- Image ALT texts ---")
    imgs = content.find_all('img')
    for img in imgs:
        alt = img.get('alt', '')
        src = img.get('src', '')
        print(f"  alt={alt}  src={src[:60]}")

# Also look for any headings or title text that says 文科/理科
print(f"\n--- Page title info ---")
title_tag = soup.find('title')
if title_tag:
    print(f"  Title: {title_tag.get_text(strip=True)}")

h1 = soup.find('h1')
if h1:
    print(f"  H1: {h1.get_text(strip=True)}")

client.close()
