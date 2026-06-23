import urllib.request, json

# Test source URL resolution
url = 'http://localhost:8089/source-document?source_url=%E6%97%A5%E6%8A%A5_2023%E5%B9%B47%E6%9C%8816%E6%97%A5%E6%99%AE%E9%AB%98%E5%BD%95%E5%8F%96%E6%97%A5%E6%8A%A5'
try:
    r = urllib.request.urlopen(url)
    print(f'Status: {r.status}')
    print(f'Content-Type: {r.headers.get("Content-Type")}')
    print(f'Content-Disposition: {r.headers.get("Content-Disposition")}')
except Exception as e:
    print(f'Error: {e}')

# Test toudang endpoint returns source_url
r = urllib.request.urlopen('http://localhost:8089/toudang-lines?year=2024&size=3')
d = json.loads(r.read())
for row in d['rows']:
    print(f'  {row["college_name"]}: source_url={row.get("source_url")}')

# Test supp endpoint returns source_url
r = urllib.request.urlopen('http://localhost:8089/supplementary?year=2024&size=3')
d = json.loads(r.read())
for row in d['rows']:
    print(f'  {row["college_name"]}: source_url={row.get("source_url")}')
