import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import requests, re, json

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
})

# Analyze the article page
url = "https://www.chsi.com.cn/gkxx/zybk/202605/20260514/2293472130.html"
r = session.get(url, timeout=10)
html = r.text

# Find all script src
scripts = re.findall(r'<script[^>]*src="([^"]+)"', html)
print("Scripts loaded:")
for s in scripts:
    print(f"  {s}")

# Find inline scripts with interesting content
inline_scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
print(f"\nInline scripts count: {len(inline_scripts)}")
for i, s in enumerate(inline_scripts):
    s = s.strip()
    if len(s) > 20 and "function" in s:
        print(f"  Script {i}: {s[:150]}...")

# Look for article_dnull or content loading mechanism  
print("\nLooking for article loading mechanism:")
for line in html.split('\n'):
    if 'article' in line.lower() and ('load' in line.lower() or 'content' in line.lower() or 'data' in line.lower()):
        print(f"  {line.strip()[:200]}")

# Check news-msg-box for source
src_match = re.search(r'来源[：:]\s*(.*?)</span>', html)
if src_match:
    raw = src_match.group(1)
    try:
        decoded = raw.encode('latin1').decode('gbk')
        print(f"\nSource: {decoded}")
    except:
        print(f"\nSource raw: {raw}")
