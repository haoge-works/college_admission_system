import urllib.request, json

# Find Yunnan University's actual ID
r = urllib.request.urlopen('http://localhost:8089/colleges?name=%E4%BA%91%E5%8D%97%E5%A4%A7%E5%AD%A6&size=1')
d = json.loads(r.read())
for c in d['rows']:
    print(f'ID={c["id"]} {c["name"]} | desc: {c.get("description","")[:80]} | majors: {c.get("featured_majors")}')

# Test detail endpoint with found ID
if d['rows']:
    cid = d['rows'][0]['id']
    r = urllib.request.urlopen(f'http://localhost:8089/colleges/{cid}')
    c = json.loads(r.read())
    print(f'Detail: desc: {c.get("description","")[:80]}')
