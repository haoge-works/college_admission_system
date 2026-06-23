import httpx
from bs4 import BeautifulSoup

URLS = [
    ("2023 文科", "https://www.dxsbb.com/news/136913.html"),
    ("2023 理科", "https://www.dxsbb.com/news/136915.html"),
    ("2024 文科", "https://www.dxsbb.com/news/146448.html"),
]

client = httpx.Client(timeout=30, follow_redirects=True)

for label, url in URLS:
    print(f"\n{'='*80}")
    print(f"=== {label}: {url}")
    print(f"{'='*80}")
    try:
        resp = client.get(url)
        resp.encoding = 'utf-8'
        soup = BeautifulSoup(resp.text, 'html.parser')

        tables = soup.find_all('table')
        print(f"\nTotal <table> elements found: {len(tables)}")

        for ti, table in enumerate(tables):
            cls = table.get('class', [])
            tid = table.get('id', '')
            print(f"\n--- Table #{ti} | class={cls} | id={tid!r} ---")

            # Get all rows
            rows = table.find_all('tr')
            print(f"  Rows: {len(rows)}")

            if rows:
                # Header row(s)
                for ri in range(min(3, len(rows))):
                    cells = rows[ri].find_all(['th', 'td'])
                    headers = [c.get_text(strip=True) for c in cells]
                    print(f"  Row {ri}: {headers}")

                # Print first 5 data rows (skip header)
                data_start = 1
                # if first row has th, skip it
                if rows[0].find_all('th'):
                    data_start = 1
                elif len(rows) > 1 and rows[1].find_all('th'):
                    data_start = 2

                print(f"\n  --- First 5 data rows (from row {data_start}) ---")
                for ri in range(data_start, min(data_start + 5, len(rows))):
                    cells = rows[ri].find_all(['th', 'td'])
                    vals = [c.get_text(strip=True) for c in cells]
                    print(f"  Row {ri}: {vals}")

                print(f"\n  --- Last 3 rows ---")
                for ri in range(max(data_start, len(rows) - 3), len(rows)):
                    cells = rows[ri].find_all(['th', 'td'])
                    vals = [c.get_text(strip=True) for c in cells]
                    print(f"  Row {ri}: {vals}")

                # Check for '以上' in score columns
                print(f"\n  --- Score column samples (checking for 以上) ---")
                for ri in range(data_start, min(data_start + 10, len(rows))):
                    cells = rows[ri].find_all(['th', 'td'])
                    vals = [c.get_text(strip=True) for c in cells]
                    for v in vals:
                        if '以上' in v:
                            print(f"  Row {ri}: found '以上' -> {vals}")
                            break

    except Exception as e:
        print(f"  ERROR: {e}")

client.close()
print("\nDone.")
