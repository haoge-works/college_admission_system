import urllib.request, json
r = urllib.request.urlopen('http://localhost:8089/predictions/1/2024/rank-analysis?category=%E7%90%86%E5%B7%A5')
d = json.loads(r.read())
print('source_tag:', d.get('source_tag'))
print('total_candidates:', d.get('total_candidates'))
print('segments count:', len(d.get('score_segments',[])))
# Test source document endpoint
r2 = urllib.request.urlopen('http://localhost:8089/source-document?source_url=%E4%B8%80%E5%88%86%E4%B8%80%E6%AE%B5_2024_%E7%90%86%E5%B7%A5')
print(f'Status: {r2.status}, Content-Type: {r2.headers.get("Content-Type")}')
