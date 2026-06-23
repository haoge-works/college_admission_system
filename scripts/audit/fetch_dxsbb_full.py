import httpx
from bs4 import BeautifulSoup
import json

client = httpx.Client(timeout=30, follow_redirects=True, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
})

URLS = [
    ("2023 文科", "https://www.dxsbb.com/news/136913.html"),
    ("2023 理科", "https://www.dxsbb.com/news/136915.html"),
    ("2024 文科", "https://www.dxsbb.com/news/146448.html"),
    ("2024 理科", "https://www.dxsbb.com/news/146449.html"),
]

results = {}

for label, url in URLS:
    print(f"Fetching {label}...")
    resp = client.get(url)
    resp.encoding = 'utf-8'
    soup = BeautifulSoup(resp.text, 'html.parser')

    info = {
        'url': url,
        'title': soup.title.get_text(strip=True) if soup.title else '',
        'h1': soup.h1.get_text(strip=True) if soup.h1 else '',
        'num_tables': len(soup.find_all('table')),
        'tables': [],
        'images': []
    }

    for img in soup.find_all('img'):
        alt = img.get('alt', '')
        src = img.get('src', '')
        if alt or '分' in src:
            info['images'].append({'alt': alt[:100], 'src': src[:100]})

    for table in soup.find_all('table'):
        rows = table.find_all('tr')
        table_info = {
            'num_rows': len(rows),
            'class': table.get('class', []),
            'id': table.get('id', ''),
            'sample_rows': []
        }
        for ri, row in enumerate(rows):
            if ri < 5 or ri >= len(rows) - 3:
                cells = [c.get_text(strip=True) for c in row.find_all(['th', 'td'])]
                table_info['sample_rows'].append({'row': ri, 'cells': cells})
        info['tables'].append(table_info)

    results[label] = info

# Output as JSON to avoid terminal encoding issues
with open('dxsbb_output.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

# Print summary
for label, info in results.items():
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    print(f"  Title: {info['title']}")
    print(f"  Tables: {info['num_tables']}")
    print(f"  Images: {len(info['images'])}")
    for ti, t in enumerate(info['tables']):
        print(f"  Table {ti}: {t['num_rows']} rows, class={t['class']}, id={t['id']}")
        for sr in t['sample_rows'][:5]:
            print(f"    Row {sr['row']}: {sr['cells']}")
        if len(t['sample_rows']) > 10:
            print(f"    ...")
            for sr in t['sample_rows'][-3:]:
                print(f"    Row {sr['row']}: {sr['cells']}")
    for img in info['images'][:2]:
        print(f"  IMG: alt={img['alt']}")
        print(f"       src={img['src']}")

client.close()
