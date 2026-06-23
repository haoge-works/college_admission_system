"""Crawl real 一分一段表 data for 2023-2025 to replace mock/OCR data.

Sources:
  2023 理工+文史: dakao100.com (HTML tables on single page)
  2024 理工: dxsbb.com (HTML table)
  2024 文史: dxsbb.com (HTML table)
  2025 历史+物理: xuexili.com (side-by-side HTML table)
"""
import re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import httpx
from bs4 import BeautifulSoup
from backend.models.schemas import SessionLocal, ScoreRankSegment

PID = 1

_FETCH_CACHE = {}


def cached_fetch(url):
    if url not in _FETCH_CACHE:
        resp = httpx.get(url, timeout=30.0, follow_redirects=True,
                         headers={'User-Agent': 'Mozilla/5.0'})
        resp.raise_for_status()
        _FETCH_CACHE[url] = resp.text
    return _FETCH_CACHE[url]


SOURCES = [
    {
        "year": 2023,
        "category": "理工",
        "url": "https://www.dakao100.com/article_89.html",
    },
    {
        "year": 2023,
        "category": "文史",
        "url": "https://www.dakao100.com/article_89.html",
    },
    {
        "year": 2024,
        "category": "理工",
        "url": "https://www.dxsbb.com/news/146447.html",
    },
    {
        "year": 2024,
        "category": "文史",
        "url": "https://www.dxsbb.com/news/146448.html",
    },
    {
        "year": 2025,
        "category": "文史",
        "url": "http://www.xuexili.com/gaokao/82705.html",
    },
    {
        "year": 2025,
        "category": "理工",
        "url": "http://www.xuexili.com/gaokao/82705.html",
    },
]


def parse_score(text):
    text = text.strip().replace(',', '')
    if not text or text in ('', '-'):
        return None
    text = text.replace('以上', '').replace('以上', '')
    if '-' in text or '~' in text:
        sep = '-' if '-' in text else '~'
        parts = text.split(sep)
        try:
            lo, hi = int(parts[0].strip()), int(parts[1].strip())
        except (ValueError, IndexError):
            return None
        # "0-100" -> return 100 (upper bound to keep cumulative reasonable)
        if lo == 0:
            return hi
        # "695-750" -> return 695 (threshold), "199-190" -> return 199 (group top)
        return lo
    try:
        return int(text)
    except ValueError:
        return None


def parse_table_rows(table, category_page):
    rows = table.find_all('tr')
    records = []
    for tr in rows:
        cells = tr.find_all(['td', 'th'])
        if len(cells) < 3:
            continue
        vals = [c.get_text(strip=True) for c in cells]
        if not vals[0] or not vals[1] or not vals[2]:
            continue
        if vals[0] in ('分数', '总分+照顾分', '理科', '文科'):
            continue
        score = parse_score(vals[0])
        if score is None:
            continue
        try:
            count = int(vals[1].replace(',', ''))
            cumulative = int(vals[2].replace(',', ''))
        except (ValueError, IndexError):
            continue
        records.append((score, count, cumulative))
    return records


def deduplicate(records):
    seen = {}
    for score, cnt, cum in records:
        if cnt is not None and cum is not None:
            if score not in seen or cum > seen[score][1]:
                seen[score] = (cnt, cum)
    result = sorted(seen.items(), key=lambda x: x[0], reverse=True)
    return [(s, c, u) for s, (c, u) in result]


def get_category_from_context(table):
    kw = table.find_previous(['h1','h2','h3','h4','h5','h6','p','div','strong','b','span'])
    if kw:
        text = kw.get_text()
        if '\u7406\u79d1' in text:
            return '\u7406\u5de5'
        if '\u6587\u79d1' in text:
            return '\u6587\u53f2'
    return None


def crawl_source(source):
    year = source['year']
    category = source['category']
    url = source['url']

    print(f"  Fetching {url}...")
    try:
        html = cached_fetch(url)
    except Exception as e:
        print(f"    FAILED: {e}")
        return None

    soup = BeautifulSoup(html, 'html.parser')
    records = None

    tables = soup.find_all('table')

    # xuexili.com: side-by-side table with both categories per row
    if 'xuexili.com' in url:
        col_offset = 0 if category == '\u6587\u53f2' else 3
        for table in tables:
            rows = table.find_all('tr')
            records = []
            for tr in rows:
                cells = tr.find_all(['td', 'th'])
                if len(cells) < col_offset + 3:
                    continue
                sc = cells[col_offset].get_text(strip=True)
                rc = cells[col_offset + 1].get_text(strip=True)
                cc = cells[col_offset + 2].get_text(strip=True)
                if not sc or not rc or not cc:
                    continue
                if sc in ('\u5206\u6570', '\u5386\u53f2\u7c7b', '\u7269\u7406\u7c7b'):
                    continue
                score = parse_score(sc)
                if score is None:
                    continue
                try:
                    count = int(cc)
                except ValueError:
                    continue
                # Parse rank range "1~51" -> cumulative = 51
                if '~' in rc:
                    cum = int(rc.split('~')[1])
                else:
                    try:
                        cum = int(rc.split('-')[1])
                    except (ValueError, IndexError):
                        continue
                records.append((score, count, cum))
            if records:
                break
    else:
        for table in tables:
            rows = parse_table_rows(table, category)
            if len(rows) <= 10:
                continue
            if 'dakao100.com' in url:
                detected = get_category_from_context(table)
                if detected is not None and detected != category:
                    continue
            records = rows
            break

    if records is None:
        print(f"    No data found!")
        return None

    records = deduplicate(records)
    print(f"    {len(records)} records, range {records[-1][0]}-{records[0][0]}")
    return records


def main():
    for source in SOURCES:
        year = source['year']
        category = source['category']
        print(f"\n=== {year} {category} ===")

        records = crawl_source(source)
        if records is None:
            print(f"  SKIPPED (no data)")
            continue

        db = SessionLocal()
        try:
            existing = db.query(ScoreRankSegment).filter(
                ScoreRankSegment.year == year,
                ScoreRankSegment.category == category,
                ScoreRankSegment.province_id == PID,
            ).count()
            print(f"    Existing records: {existing}")

            if existing > 0:
                db.query(ScoreRankSegment).filter(
                    ScoreRankSegment.year == year,
                    ScoreRankSegment.category == category,
                    ScoreRankSegment.province_id == PID,
                ).delete()
                db.commit()
                print(f"    Deleted {existing} old records")

            for score, cnt, cum in records:
                db.add(ScoreRankSegment(
                    year=year, province_id=PID,
                    category=category, score=score,
                    count=cnt, cumulative=cum,
                ))
            db.commit()
            print(f"    Inserted {len(records)} records")
        finally:
            db.close()

    print("\nDone! Verifying...")
    db = SessionLocal()
    try:
        from sqlalchemy import func as f
        rows = db.query(ScoreRankSegment.year, ScoreRankSegment.category,
                        f.count(ScoreRankSegment.id),
                        f.min(ScoreRankSegment.score), f.max(ScoreRankSegment.score),
                        f.max(ScoreRankSegment.cumulative))\
            .group_by(ScoreRankSegment.year, ScoreRankSegment.category).all()
        for y, c, cnt, mn, mx, mx_cum in rows:
            print(f"  {y} {c}: {cnt} records, {mn}-{mx}, max_cum={mx_cum}")
    finally:
        db.close()


if __name__ == '__main__':
    main()
