import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import requests, re
session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0"})

r = session.get("https://www.chsi.com.cn/gkxx/zybk/?start=0", timeout=10)
m = re.search(r'<ul class="news-list">(.*?)</ul>', r.text, re.DOTALL)
if m:
    articles = re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', m.group(1))
    print(f"All {len(articles)} articles in listing:")
    for href, title in articles:
        try:
            decoded = title.encode("latin1").decode("gbk")
        except:
            decoded = title
        print(f"  {href} => {decoded.strip()}")

print()
r2 = session.get("https://www.chsi.com.cn/gkxx/zybk/?start=60", timeout=10)
m2 = re.search(r'<ul class="news-list">(.*?)</ul>', r2.text, re.DOTALL)
if m2:
    articles2 = re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', m2.group(1))
    print(f"Page 2 has {len(articles2)} articles")
    for href, title in articles2[:3]:
        try:
            decoded = title.encode("latin1").decode("gbk")
        except:
            decoded = title
        print(f"  {href} => {decoded.strip()}")
