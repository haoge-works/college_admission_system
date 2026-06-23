import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import requests
import re

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
})

def decode_chinese(text):
    try:
        return text.encode("latin1").decode("gbk")
    except:
        try:
            return text.encode("latin1").decode("gb2312")
        except:
            return text

def explore_article_page(url):
    print(f"\n{'='*60}")
    print(f"Exploring article: {url}")
    print('='*60)
    
    try:
        r = session.get(url, timeout=10)
        r.encoding = "utf-8"
        print(f"Status: {r.status_code}, Length: {len(r.text)}")
        if r.status_code != 200:
            return
        
        m = re.search(r"<h2[^>]*>(.*?)</h2>", r.text, re.DOTALL)
        if m:
            title = decode_chinese(m.group(1))
            print(f"Title: {title}")
        
        m = re.search(r"<div class=\"nav-box\">(.*?)</div>", r.text, re.DOTALL)
        if m:
            nav = decode_chinese(m.group(1))
            nav_clean = re.sub(r"<[^>]+>", "", nav)
            print(f"Breadcrumb: {nav_clean.strip()}")
        
        m = re.search(r"<span>(\d{4}.*?\u5e74.*?\u6708.*?\u65e5)</span>", r.text)
        if m:
            print(f"Date: {m.group(1)}")
        
        links = re.findall(r"href=\"([^\"]*zyk[^\"]*)\"", r.text)
        if links:
            print(f"\nMajor-related links:")
            for link in links[:10]:
                print(f"  {link}")
    except Exception as e:
        print(f"Error: {e}")

def explore_listing_page(url):
    print(f"\n{'='*60}")
    print(f"Exploring listing: {url}")
    print('='*60)
    
    try:
        r = session.get(url, timeout=10)
        r.encoding = "utf-8"
        
        m = re.search(r"<ul class=\"news-list\">(.*?)</ul>", r.text, re.DOTALL)
        if m:
            list_html = m.group(1)
            articles = re.findall(r"<a href=\"([^\"]+)\"[^>]*>([^<]+)</a>", list_html)
            print(f"Found {len(articles)} articles in listing:")
            for href, title in articles[:8]:
                decoded_title = decode_chinese(title)
                print(f"  {href}: {decoded_title.strip()}")
        
        page_m = re.findall(r"<a href=\"(/gkxx/zybk/\?start=\d+)\">", r.text)
        if page_m:
            print(f"\nPagination: {page_m}")
            
        # Get article links from the 热点 sidebar
        side = re.search(r'class="aside-con">(.*?)</div>', r.text, re.DOTALL)
        if side:
            side_links = re.findall(r'href="([^"]+)"[^>]*>([^<]+)</a>', side.group(1))
            print(f"\nSidebar hot links:")
            for href, title in side_links[:8]:
                decoded = decode_chinese(title)
                print(f"  {href}: {decoded.strip()}")
    except Exception as e:
        print(f"Error: {e}")

# 1. Explore listing page
explore_listing_page("https://www.chsi.com.cn/gkxx/zybk/")

# 2. Explore individual articles
explore_article_page("https://www.chsi.com.cn/gkxx/zybk/202605/20260514/2293472130.html")
explore_article_page("https://www.chsi.com.cn/gkxx/zybk/202605/20260518/2293475112.html")

print("\nDone.")
