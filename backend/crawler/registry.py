"""
数据源注册中心：管理所有爬虫数据源的注册、优先级、频率控制。
"""
from typing import List, Optional, Dict, Any
from datetime import date
import logging

logger = logging.getLogger("crawler_registry")

# ── 数据源定义 ──
# priority: 0=最高(本地PDF), 数字越大优先级越低
# rate_limit_days: 同一源同一年同类型最小间隔天数
SOURCES = {
    "local_pdf": {
        "name": "本地PDF文档",
        "priority": 0,
        "handler": None,  # 延迟导入
        "module": "backend.crawler.sources.local_pdf",
        "supports": ["daily_report", "toudang", "major_score", "enrollment_plan", "supplementary"],
        "rate_limit_days": 0,
    },
    "ynzs": {
        "name": "云南省招考院",
        "priority": 1,
        "handler": None,
        "module": "backend.crawler.sources.ynzs_source",
        "supports": ["daily_report", "toudang", "major_score", "enrollment_plan", "supplementary"],
        "rate_limit_days": 1,
    },
    "college_website": {
        "name": "院校官网",
        "priority": 2,
        "handler": None,
        "module": "backend.crawler.sources.college_website",
        "supports": ["toudang", "major_score", "enrollment_plan"],
        "rate_limit_days": 1,
    },
    "yangguang": {
        "name": "阳光高考",
        "priority": 3,
        "handler": None,
        "module": "backend.crawler.sources.yangguang",
        "supports": ["toudang", "major_score", "enrollment_plan"],
        "rate_limit_days": 1,
    },
    "zhangshang": {
        "name": "掌上高考",
        "priority": 4,
        "handler": None,
        "module": "backend.crawler.sources.zhangshang",
        "supports": ["toudang", "major_score"],
        "rate_limit_days": 1,
    },
}

# 数据类型 → 数据库表名映射
DATA_TYPE_TABLE = {
    "daily_report": "toudang_lines",
    "toudang": "toudang_lines",
    "major_score": "major_score_lines",
    "enrollment_plan": "enrollment_plans",
    "supplementary": "supplementary_recruitments",
}

# source_url 前缀
SOURCE_PREFIX = {
    "local_pdf": "本地PDF",
    "ynzs": "爬虫_ynzs",
    "college_website": "爬虫_college",
    "yangguang": "爬虫_yangguang",
    "zhangshang": "爬虫_zhangshang",
}


def get_available_sources() -> Dict[str, Dict]:
    """返回可用数据源列表（供前端展示）"""
    return {
        key: {
            "name": info["name"],
            "priority": info["priority"],
            "supports": info["supports"],
        }
        for key, info in SOURCES.items()
    }


def get_handler(source_key: str):
    """延迟导入并返回 source 的 handler 函数"""
    info = SOURCES.get(source_key)
    if not info:
        raise ValueError(f"未知数据源: {source_key}")
    if info["handler"] is None:
        import importlib
        mod = importlib.import_module(info["module"])
        info["handler"] = getattr(mod, f"crawl_{source_key}", None)
        if info["handler"] is None:
            # fallback: try module-level function named 'crawl'
            info["handler"] = getattr(mod, "crawl", None)
    return info["handler"]
