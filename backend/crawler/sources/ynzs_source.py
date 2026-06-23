"""
云南省招考院数据源：接入 yunnan_crawler.py 发现文章 → 下载PDF → 解析。
"""
from typing import List, Optional


def crawl_ynzs(years: Optional[List[int]] = None,
               data_types: Optional[List[str]] = None,
               college_ids: Optional[List[int]] = None,
               **kwargs) -> List[dict]:
    """
    从 ynzs.cn 爬取数据。
    使用 yunnan_crawler.py 发现文章 → 匹配 data_types → 下载 PDF → 解析 → 返回结果。
    """
    # TODO: 接入 yunnan_crawler 发现+下载+pdf_parser 解析
    print("[ynzs] 尚未实现，未来将接入 yunnan_crawler + pdf_parser")
    return []
