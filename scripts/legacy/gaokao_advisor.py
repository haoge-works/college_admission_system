"""
云南 2025 文史 550分 志愿分析
"""
import urllib.request, json

BASE = 'http://localhost:8089'

def api(path):
    r = urllib.request.urlopen(BASE + path)
    return json.loads(r.read())

def api_post(path, data):
    body = json.dumps(data).encode()
    req = urllib.request.Request(BASE + path, data=body, headers={'Content-Type': 'application/json'})
    r = urllib.request.urlopen(req)
    return json.loads(r.read())

# 1. 一分一段表查位次
ra = api('/predictions/1/2025/rank-analysis?category=%E6%96%87%E5%8F%B2')
total = ra['total_candidates']
print(f'⚠️  2025年云南文史类考生总数: {total}人')
print(f'   最高分: {ra["max_score"]}')

target_rank = None
for s in ra['score_segments']:
    if s['score'] <= 550:
        target_rank = s['cumulative']
        print(f'   550分 对应累计位次: 约 {target_rank} 名')
        break

# 2. 获取冲稳保推荐
rec = api_post('/analysis/recommend', {
    'user_rank': target_rank, 'province_id': 1,
    'year': 2025, 'category': '文史', 'top_n': 15
})

# 3. 输出结果
for key, label, emoji in [('reach', '冲刺院校', '🟢'), ('match', '稳妥院校', '🟡'), ('safety', '保底院校', '🔵')]:
    items = rec['recommendations'].get(key, [])
    if not items:
        continue
    print(f'\n{emoji} {label}（{len(items)}所）')
    print('  院校                  层次        所在地      概率    特色')
    for item in items[:10]:
        pct = round(item['probability'] * 100, 1)
        desc = (item.get('description') or '')[:30]
        print(f'  {item["college_name"]:12s} {item.get("college_level","-"):8s} {item.get("college_location","-"):6s} {pct:5.1f}%  {desc}')

# 4. Summary
print(f'\n📊 分析结论')
print(f'  考生: 云南 | 文史(历政地) | 550分 | 位次约{target_rank}')
print(f'  建议: 以上概率基于历史数据估算，仅供参考')
print(f'  最终以各院校招生章程和云南省招考院公布为准')
