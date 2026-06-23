"""
爬虫架构 - 用于采集各省教育考试院的高考录取数据

采用策略模式，每个省份可配置独立的爬虫策略。
数据采集后经过清洗流水线存入 PostgreSQL。
"""

import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from datetime import datetime


class CrawlerConfig:
    base_url: str
    headers: dict
    rate_limit: float = 1.0
    encoding: str = "utf-8"


class AdmissionDataItem:
    def __init__(
        self,
        province: str,
        year: int,
        college_name: str,
        college_code: str,
        major_name: str,
        major_code: str,
        admission_score: Optional[float] = None,
        admission_rank: Optional[int] = None,
        admission_capacity: Optional[int] = None,
        batch: str = "本科一批",
        admission_type: str = "普通批",
    ):
        self.province = province
        self.year = year
        self.college_name = college_name
        self.college_code = college_code
        self.major_name = major_name
        self.major_code = major_code
        self.admission_score = admission_score
        self.admission_rank = admission_rank
        self.admission_capacity = admission_capacity
        self.batch = batch
        self.admission_type = admission_type


class BaseCrawler:
    def __init__(self, config: CrawlerConfig):
        self.config = config
        self.client = httpx.Client(headers=config.headers, timeout=30)

    def fetch_page(self, url: str) -> str:
        response = self.client.get(url)
        response.encoding = self.config.encoding
        return response.text

    def parse_html(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "html.parser")

    def extract_table(self, soup: BeautifulSoup) -> List[Dict[str, str]]:
        raise NotImplementedError

    def run(self, year: int) -> List[AdmissionDataItem]:
        raise NotImplementedError


class ProvinceCrawler(BaseCrawler):
    """省份爬虫示例 - 需要针对具体网站定制"""

    def __init__(self, province_name: str, base_url: str):
        config = CrawlerConfig()
        config.base_url = base_url
        config.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        super().__init__(config)
        self.province_name = province_name

    def run(self, year: int) -> List[AdmissionDataItem]:
        items = []
        # 示例 URL 模板，实际需要根据各省考试院网站结构调整
        urls = [
            f"{self.config.base_url}/{year}/pugong/",
            f"{self.config.base_url}/{year}/yiben/",
        ]
        for url in urls:
            try:
                html = self.fetch_page(url)
                soup = self.parse_html(html)
                rows = self.extract_table(soup)
                for row in rows:
                    items.append(
                        AdmissionDataItem(
                            province=self.province_name,
                            year=year,
                            college_name=row.get("college", ""),
                            college_code=row.get("college_code", ""),
                            major_name=row.get("major", ""),
                            major_code=row.get("major_code", ""),
                            admission_score=float(row["score"]) if row.get("score") else None,
                            admission_rank=int(row["rank"]) if row.get("rank") else None,
                            admission_capacity=int(row["capacity"]) if row.get("capacity") else None,
                        )
                    )
            except Exception as e:
                print(f"抓取失败 {url}: {e}")
        return items

    def extract_table(self, soup: BeautifulSoup) -> List[Dict[str, str]]:
        results = []
        table = soup.find("table")
        if not table:
            return results
        rows = table.find_all("tr")
        headers = [th.get_text(strip=True) for th in rows[0].find_all("th")]
        for row in rows[1:]:
            cells = row.find_all("td")
            if len(cells) == len(headers):
                entry = {}
                for i, header in enumerate(headers):
                    entry[header] = cells[i].get_text(strip=True)
                results.append(entry)
        return results


class DataPipeline:
    """数据清洗流水线"""

    @staticmethod
    def clean_score(value: str) -> Optional[float]:
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def clean_rank(value: str) -> Optional[int]:
        try:
            return int(value.replace(",", ""))
        except (ValueError, TypeError):
            return None

    @staticmethod
    def validate_item(item: AdmissionDataItem) -> bool:
        if not item.college_name or not item.major_name:
            return False
        if item.year < 2000 or item.year > datetime.now().year:
            return False
        return True

    def process(self, items: List[AdmissionDataItem]) -> List[AdmissionDataItem]:
        return [item for item in items if self.validate_item(item)]
