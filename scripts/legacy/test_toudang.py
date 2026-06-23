import urllib.request, json
r = urllib.request.urlopen('http://localhost:8089/toudang-lines?year=2024&size=3')
d = json.loads(r.read())
for row in d['rows']:
    print(f'{row["college_name"]}: min_score={row["min_score"]} max_score={row["max_score"]} | min_rank={row["min_rank"]} max_rank={row["max_rank"]} avg={row["avg_score"]}')
