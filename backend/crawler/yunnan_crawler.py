"""
云南省高考数据爬虫 (适配实际网站结构)

目标网站: https://www.ynzs.cn
数据路径: 招考动态 → 普通高考
文章列表: /html/web/zkdt-ptgk/index.html (分页到 index_10.html)
文章详情: /html/content/{id}.html

数据以 PDF 附件形式存在于文章中
"""

import os
import sys
import re
import logging
from datetime import datetime
from typing import List, Optional, Dict, Tuple
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from backend.models.schemas import (
    SessionLocal, Province, Batch, College, Major,
    EnrollmentPlan, ToudangLine, MajorScoreLine,
    SupplementaryRecruitment, CrawlLog,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s %(message)s")
logger = logging.getLogger("ynzs_crawler")


class YNZSCrawler:
    """
    云南省招生考试院爬虫

    架构:
      1. crawl_article_list() → 获取所有文章链接
      2. filter_articles() → 按关键词过滤（征集志愿/投档线/招生计划）
      3. crawl_article() → 解析文章内容，提取 PDF 链接和元数据
      4. parse_pdf() → 从 PDF 提取结构化数据
      5. save_to_db() → 入库
    """

    BASE_URL = "https://www.ynzs.cn"
    ARTICLE_LIST_URL = "https://www.ynzs.cn/html/web/zkdt-ptgk/index.html"
    MAX_PAGES = 10  # 最多翻页数

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.ynzs.cn/",
    }

    # 文章标题关键词 → 数据类型
    KEYWORD_MAP = {
        "征集志愿": "supplementary",
        "投档": "toudang_line",
        "录取最低分": "toudang_line",
        "分数线": "score_line",
        "招生计划": "enrollment_plan",
        "分数段": "score_distribution",
        "录取控制分数线": "control_line",
        "录取工作安排": "admission_schedule",
    }

    def __init__(self):
        self.client = httpx.Client(
            headers=self.HEADERS,
            timeout=30,
            follow_redirects=True,
        )
        self.session = SessionLocal()
        self.province_id = self._get_province_id()

    def _get_province_id(self) -> int:
        province = self.session.query(Province).filter_by(name="云南省").first()
        if not province:
            raise ValueError("云南省未在数据库中，先运行 seed.py")
        return province.id

    # ──────── 1. 文章列表爬取 ────────

    def crawl_article_list(self) -> List[Dict]:
        """爬取所有分页的文章列表"""
        articles = []
        for page in range(1, self.MAX_PAGES + 1):
            if page == 1:
                url = self.ARTICLE_LIST_URL
            else:
                url = f"https://www.ynzs.cn/html/web/zkdt-ptgk/index_{page}.html"
            
            items = self._fetch_article_page(url, page)
            if not items:
                break
            articles.extend(items)
            logger.info(f"第{page}页: 获取 {len(items)} 篇文章")

        logger.info(f"共获取 {len(articles)} 篇文章")
        return articles

    def _fetch_article_page(self, url: str, page_num: int) -> List[Dict]:
        """获取单页文章列表"""
        try:
            resp = self.client.get(url, timeout=15)
            resp.encoding = "utf-8"
            if resp.status_code != 200:
                return []
        except Exception as e:
            logger.error(f"获取页面失败 {url}: {e}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        items = []
        for a_tag in soup.select("ul.li-b-rb a"):
            title = a_tag.get("title", "")
            href = a_tag.get("href", "")
            if not href or not title:
                continue
            full_url = urljoin(self.BASE_URL, href)
            items.append({"title": title.strip(), "url": full_url})

        return items

    # ──────── 2. 文章过滤 ────────

    def filter_articles(self, articles: List[Dict]) -> List[Dict]:
        """按关键词过滤文章，标记数据类型"""
        filtered = []
        for art in articles:
            matched_types = []
            for keyword, data_type in self.KEYWORD_MAP.items():
                if keyword in art["title"]:
                    matched_types.append(data_type)
            if matched_types:
                art["data_types"] = matched_types
                filtered.append(art)
        return filtered

    # ──────── 3. 文章详情爬取 ────────

    def crawl_article(self, url: str) -> Dict:
        """获取文章详情，提取元数据和 PDF 链接"""
        try:
            resp = self.client.get(url, timeout=15)
            resp.encoding = "utf-8"
            if resp.status_code != 200:
                return {"url": url, "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"url": url, "error": str(e)}

        soup = BeautifulSoup(resp.text, "html.parser")

        # 标题
        title_tag = soup.select_one("h1")
        title = title_tag.get_text(strip=True) if title_tag else ""

        # 日期
        date_text = ""
        date_span = soup.select_one(".org-detail-title span")
        if date_span:
            m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", date_span.get_text())
            if m:
                date_text = f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"

        # 提取正文
        content_div = soup.select_one(".comm-detail-content, .news-content")
        content_html = str(content_div) if content_div else ""

        # 提取 PDF 链接
        pdf_links = []
        image_links = []
        html_tables = []
        if content_div:
            for a_tag in content_div.find_all("a", href=True):
                href = a_tag["href"]
                if ".pdf" in href.lower():
                    pdf_links.append({
                        "url": urljoin(self.BASE_URL, href),
                        "text": a_tag.get_text(strip=True),
                        "filename": href.split("/")[-1] if "/" in href else href,
                    })

            # 提取图片（部分数据以图片形式发布）
            for img in content_div.find_all("img", src=True):
                src = img["src"]
                if "upload/images" in src:
                    image_links.append({
                        "url": urljoin(self.BASE_URL, src),
                        "alt": img.get("alt", ""),
                    })

            # 提取 HTML 表格
            for table in content_div.find_all("table"):
                rows = []
                for tr in table.find_all("tr"):
                    cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                    if cells:
                        rows.append(cells)
                if rows:
                    html_tables.append(rows)

        # 提取年份
        year = None
        for y in [2023, 2024, 2025, 2026]:
            if str(y) in title:
                year = y
                break
        if not year and date_text:
            m = re.search(r"(\d{4})", date_text)
            if m:
                year = int(m.group(1))

        return {
            "url": url,
            "title": title,
            "date": date_text,
            "year": year,
            "content_html": content_html[:500],
            "pdf_links": pdf_links,
            "image_links": image_links,
            "html_tables": html_tables,
        }

    # ──────── 4. PDF 下载与解析 ────────

    def download_pdf(self, url: str) -> Optional[bytes]:
        """下载 PDF 文件（后续可配合 pdfplumber 解析）"""
        try:
            resp = self.client.get(url, timeout=30)
            if resp.status_code == 200 and resp.content[:4] == b"%PDF":
                return resp.content
            logger.warning(f"非PDF内容或下载失败: {url}")
            return None
        except Exception as e:
            logger.error(f"PDF下载失败 {url}: {e}")
            return None

    # ──────── 5. 入库 ────────

    def log_crawl(self, source_name: str, source_url: str, crawl_type: str,
                  year: int, status: str, records: int = 0, error: str = ""):
        log = CrawlLog(
            source_name=source_name,
            source_url=source_url,
            crawl_type=crawl_type,
            year=year, province_id=self.province_id,
            status=status, total_records=records,
            error_message=error,
            started_at=datetime.now(), finished_at=datetime.now(),
        )
        self.session.add(log)
        self.session.commit()

    # ──────── 主流程 ────────

    def run(self, years: Optional[List[int]] = None):
        """主执行流程"""
        logger.info("=== 开始爬取云南省招生考试院 ===")

        # Step 1: 获取文章列表
        articles = self.crawl_article_list()
        if not articles:
            logger.warning("未获取到任何文章")
            return

        # Step 2: 按关键词过滤
        relevant = self.filter_articles(articles)
        logger.info(f"相关文章: {len(relevant)} 篇")

        # Step 3: 爬取文章详情
        for art in relevant:
            detail = self.crawl_article(art["url"])
            art["detail"] = detail

            title = detail.get("title", "")
            year = detail.get("year", 0)
            pdf_links = detail.get("pdf_links", [])
            data_types = art.get("data_types", [])

            if year and year not in (years or [year]):
                continue

            logger.info(f"  [{', '.join(data_types)}] {title}")
            if pdf_links:
                for pdf in pdf_links:
                    logger.info(f"    PDF: {pdf['filename']} ({pdf['url']})")

            # 记录爬取日志
            for dt in data_types:
                self.log_crawl(
                    source_name="ynzs.cn",
                    source_url=detail["url"],
                    crawl_type=dt,
                    year=year or 0,
                    status="success",
                    records=len(pdf_links),
                )

        self.session.commit()
        self.close()

    def close(self):
        self.client.close()
        self.session.close()


# ────────── 便捷函数 ──────────

def list_recent_articles():
    """列出最近的相关文章（不爬详情）"""
    crawler = YNZSCrawler()
    articles = crawler.crawl_article_list()
    relevant = crawler.filter_articles(articles)
    
    print(f"\n共 {len(articles)} 篇文章, 相关 {len(relevant)} 篇:\n")
    for art in relevant:
        types = ", ".join(art["data_types"])
        print(f"  [{types}] {art['title']}")
        print(f"    {art['url']}\n")
    
    crawler.close()
    return relevant


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        list_recent_articles()
    elif len(sys.argv) > 1 and sys.argv[1] == "--run":
        years = [int(y) for y in sys.argv[2:]] if len(sys.argv) > 2 else [2023, 2024, 2025]
        crawler = YNZSCrawler()
        crawler.run(years)
    else:
        # 默认: 列出文章
        list_recent_articles()
