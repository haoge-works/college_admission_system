"""
院校官网数据源：从 College.website 字段获取地址，爬取各院校招生数据。
"""
from typing import List, Optional


def crawl_college_website(years: Optional[List[int]] = None,
                          data_types: Optional[List[str]] = None,
                          college_ids: Optional[List[int]] = None,
                          **kwargs) -> List[dict]:
    """
    从各院校官网爬取在云南的录取数据。
    需指定 college_ids，否则返回空。
    """
    if not college_ids:
        print("[college_website] 请指定院校ID")
        return []
    # TODO: 遍历 College.website，解析招生栏目
    print(f"[college_website] 尚未实现，将爬取 {len(college_ids)} 所院校官网")
    return []
