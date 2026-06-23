import httpx
from bs4 import BeautifulSoup
import json

client = httpx.Client(timeout=30, follow_redirects=True, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
})

# 2024 云南 理科
resp = client.get("https://www.dxsbb.com/news/146447.html")
resp.encoding = 'utf-8'
soup = BeautifulSoup(resp.text, 'html.parser')

info = {
    'url': str(resp.url),
    'title': soup.title.get_text(strip=True) if soup.title else '',
    'h1': soup.h1.get_text(strip=True) if soup.h1 else '',
    'num_tables': len(soup.find_all('table')),
    'tables': [],
}

content = soup.find('div', class_='content')
if not content:
    content = soup

for table in content.find_all('table'):
    rows = table.find_all('tr')
    tbl = {'num_rows': len(rows), 'sample_rows': []}
    for ri, row in enumerate(rows):
        vals = [c.get_text(strip=True) for c in row.find_all(['th', 'td'])]
        if ri < 5 or ri >= len(rows) - 3:
            tbl['sample_rows'].append({'row': ri, 'cells': vals})
    info['tables'].append(tbl)

with open('dxsbb_2024_li.json', 'w', encoding='utf-8') as f:
    json.dump(info, f, ensure_ascii=False, indent=2)

print(json.dumps(info, ensure_ascii=False, indent=2))
client.close()
