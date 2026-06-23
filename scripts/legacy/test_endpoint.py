import urllib.request, json

r = urllib.request.urlopen('http://localhost:8089/majors?name=%E8%AE%A1%E7%AE%97%E6%9C%BA&size=5')
d = json.loads(r.read())
print('Total majors:', d['total'])
for m in d['rows']:
    print(f'  {m["id"]}: {m["name"]} ({m["category"]})')

print()
r = urllib.request.urlopen('http://localhost:8089/supplementary?year=2024&college_id=10673&page=1&size=5')
d2 = json.loads(r.read())
print(f'Supplementary: {d2["total"]} records for college_id=10673')
