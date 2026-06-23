"""
数据比对引擎：去重、比对、冲突检测。
"""
from typing import List, Dict, Optional, Any
from collections import defaultdict

# 来源优先级（与 registry 一致）
SOURCE_PRIORITY = {
    "本地PDF": 0,
    "爬虫_ynzs": 1,
    "爬虫_college": 2,
    "爬虫_yangguang": 3,
    "爬虫_zhangshang": 4,
}

# 允许的分数偏差（超过此值视为冲突）
SCORE_TOLERANCE = 2.0


def get_source_priority(source_url: str) -> int:
    """从 source_url 前缀获取优先级"""
    if not source_url:
        return 999
    for prefix, pri in SOURCE_PRIORITY.items():
        if source_url.startswith(prefix):
            return pri
    return 999


def is_verified_source(source_url: str) -> bool:
    """本地PDF数据视为已验证"""
    return source_url and source_url.startswith("本地PDF")


def build_key(item: dict, data_type: str) -> str:
    """生成唯一键用于去重"""
    parts = [data_type]
    for f in ["college_id", "year", "batch_id", "student_category", "major_id"]:
        v = item.get(f)
        if v is not None:
            parts.append(str(v))
    return ":".join(parts)


def deduplicate(new_items: List[dict], existing_items: List[dict], data_type: str) -> dict:
    """
    去重 + 比对。
    
    new_items: 新爬取的数据
    existing_items: 数据库中已存在的数据
    
    返回:
    {
        "insert": [...],       # 需新增
        "discard": [...],      # 已存在且优先级更高，放弃
        "conflicts": [...],    # 存在但数据有偏差
        "stats": {"inserted": N, "discarded": N, "conflicts": N}
    }
    """
    # 构建已存在数据的索引
    existing_map = {}  # key -> {priority, item}
    for item in existing_items:
        key = build_key(item, data_type)
        src = item.get("source_url", "")
        pri = get_source_priority(src)
        if key not in existing_map or pri < existing_map[key]["priority"]:
            existing_map[key] = {"priority": pri, "item": item}
    
    result = {"insert": [], "discard": [], "conflicts": []}
    
    for item in new_items:
        key = build_key(item, data_type)
        new_src = item.get("source_url", "")
        new_pri = get_source_priority(new_src)
        
        if key in existing_map:
            existing = existing_map[key]
            # 已存在且优先级更高（数值小）→ 丢弃
            if existing["priority"] <= new_pri:
                result["discard"].append({
                    "new_item": item,
                    "reason": f"已有优先级更高的数据 (pri={existing['priority']})",
                })
                continue
            
            # 优先级更高 → 检查分数偏差
            e = existing["item"]
            score_diff = abs(item.get("min_score", 0) - e.get("min_score", 0))
            if score_diff > SCORE_TOLERANCE:
                result["conflicts"].append({
                    "existing": e,
                    "new_item": item,
                    "diff": round(score_diff, 1),
                })
            else:
                # 偏差小，覆盖
                result["insert"].append(item)
        else:
            result["insert"].append(item)
    
    result["stats"] = {
        "inserted": len(result["insert"]),
        "discarded": len(result["discard"]),
        "conflicts": len(result["conflicts"]),
    }
    return result
