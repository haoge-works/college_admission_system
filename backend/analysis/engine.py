"""高考志愿填报分析引擎"""
from typing import List, Dict, Optional
from statistics import mean, stdev, median
from collections import defaultdict
from backend.core.probability import compute_admission_probability, compute_predicted_probability
from backend.core.constants import get_rank_buckets

TREND_THRESHOLD = 0.02  # 趋势判定阈值，超过±2%视为显著变化

def _classify_trend(values: List[float], higher_is_up: bool = True) -> str:
    """判定趋势方向（取最近两年对比前两年均值）"""
    if len(values) < 3:
        if len(values) < 2:
            return "数据不足"
        delta = values[-1] - values[-2]
        if higher_is_up:
            return "上涨趋势" if delta > 0 else ("下降趋势" if delta < 0 else "基本持平")
        else:
            return "上涨趋势" if delta < 0 else ("下降趋势" if delta > 0 else "基本持平")

    recent = values[-1]
    earlier = mean(values[:-1])
    if earlier == 0:
        return "基本持平"

    if higher_is_up:
        ratio = (recent - earlier) / abs(earlier)
    else:
        # rank: smaller is better → negative delta means improvement
        ratio = (earlier - recent) / abs(earlier)

    if ratio > TREND_THRESHOLD:
        return "上涨趋势"
    elif ratio < -TREND_THRESHOLD:
        return "下降趋势"
    return "基本持平"


def analyze_trends(lines: List[dict]) -> dict:
    """分析投档线/专业分数线趋势（位次变化方向、分数变化方向）"""
    if not lines:
        return {}

    lines = sorted(lines, key=lambda x: x["year"])
    years = sorted(set(l["year"] for l in lines))

    year_groups = defaultdict(list)
    for l in lines:
        year_groups[l["year"]].append(l)

    yearly_ranks = []
    yearly_scores = []
    for y in years:
        group = year_groups[y]
        ranks = [g.get("min_rank") for g in group if g.get("min_rank")]
        scores = [g.get("min_score") for g in group if g.get("min_score")]
        yearly_ranks.append(round(mean(ranks)) if ranks else None)
        yearly_scores.append(round(mean(scores), 1) if scores else None)

    valid_ranks = [r for r in yearly_ranks if r is not None]
    valid_scores = [s for s in yearly_scores if s is not None]

    result = {
        "years": years,
        "yearly_rank": yearly_ranks,
        "yearly_score": yearly_scores,
    }

    if valid_ranks:
        result["rank_trend"] = _classify_trend(valid_ranks, higher_is_up=False)
        result["rank_range"] = {
            "min": min(valid_ranks), "max": max(valid_ranks), "avg": round(mean(valid_ranks)),
        }
        if len(valid_ranks) >= 2:
            rank_deltas = [valid_ranks[i - 1] - valid_ranks[i] for i in range(1, len(valid_ranks))]
            result["rank_change"] = {
                "year_over_year": [
                    {"from": years[i - 1], "to": years[i],
                     "delta": rank_deltas[i - 1],
                     "direction": "上涨" if rank_deltas[i - 1] > 0 else ("下降" if rank_deltas[i - 1] < 0 else "持平")}
                    for i in range(1, len(years))
                ],
                "average_delta": round(mean(rank_deltas)),
            }
        if len(valid_ranks) >= 3:
            try:
                result["rank_volatility"] = round(stdev(valid_ranks))
            except Exception:
                result["rank_volatility"] = 0

    if valid_scores:
        result["score_trend"] = _classify_trend(valid_scores, higher_is_up=True)
        result["score_range"] = {
            "min": min(valid_scores), "max": max(valid_scores), "avg": round(mean(valid_scores), 1),
        }
        if len(valid_scores) >= 2:
            score_deltas = [valid_scores[i] - valid_scores[i - 1] for i in range(1, len(valid_scores))]
            result["score_change"] = {
                "year_over_year": [
                    {"from": years[i - 1], "to": years[i],
                     "delta": score_deltas[i - 1],
                     "direction": "上涨" if score_deltas[i - 1] > 0 else ("下降" if score_deltas[i - 1] < 0 else "持平")}
                    for i in range(1, len(years))
                ],
                "average_delta": round(mean(score_deltas), 1) if score_deltas else 0,
            }
        if len(valid_scores) >= 3:
            try:
                result["score_volatility"] = round(stdev(valid_scores), 1)
            except Exception:
                result["score_volatility"] = 0

    return result


def analyze_college_full(
    college_id: int,
    college_name: str,
    toudang_lines: List[dict],
    major_score_lines: List[dict],
) -> dict:
    """综合分析某院校的投档线和专业分数线趋势"""
    result = {
        "college_id": college_id,
        "college_name": college_name,
        "toudang_trends": analyze_trends(toudang_lines),
    }

    if major_score_lines:
        result["major_trends"] = analyze_trends(major_score_lines)

    toudang = result["toudang_trends"]
    rank_trend = toudang.get("rank_trend", "")
    score_trend = toudang.get("score_trend", "")

    trend_parts = []
    if rank_trend:
        trend_parts.append(f"位次{rank_trend}")
    if score_trend:
        trend_parts.append(f"分数{score_trend}")
    result["summary"] = "，".join(trend_parts) if trend_parts else "数据不足"

    return result


def classify_strategy(user_rank: int, ranks: List[int],
                      prob: Optional[float] = None,
                      ref_rank: Optional[int] = None,
                      reach_max_rank: Optional[int] = None,
                      safety_min_rank: Optional[int] = None) -> Optional[str]:
    if not ranks:
        return None
    # 用户填了位次范围 → 优先用 ref_rank 过滤，没有 ref_rank 时用 mu 兜底
    if reach_max_rank is not None or safety_min_rank is not None:
        mu = mean(ranks)
        chk = ref_rank if ref_rank is not None else mu
        if reach_max_rank is not None and chk < reach_max_rank:
            return None
        if safety_min_rank is not None and chk > safety_min_rank:
            return None
    else:
        # 未填写 → 保持原有 mu 范围检查
        mu = mean(ranks)
        if mu < user_rank * 0.75 or mu > user_rank * 1.5:
            return None
    # 概率分类逻辑不变
    if prob is not None:
        if prob >= 0.9:
            return "保"
        elif prob >= 0.7:
            return "稳"
        else:
            return "冲"
    mu = mean(ranks)
    if mu <= user_rank * 0.9:
        return "冲"
    elif mu <= user_rank * 1.1:
        return "稳"
    else:
        return "保"


def calculate_probability(user_rank: int, historical_ranks: List[int],
                          confidence: Optional[str] = None,
                          confidence_interval: Optional[dict] = None,
                          predicted_rank: Optional[int] = None,
                          margin_weight: Optional[float] = None) -> float:
    """基于位次计算录取概率（统一 sigmoid + CDF 模型）

    - ≥2 年历史 + 高置信度预测 → CDF on hist + [pred]
    - ≥2 年历史 → CDF on hist
    - 1 年历史 + 预测值 → sigmoid(user_rank, predicted_rank)
    - 1 年历史 → sigmoid(user_rank, hist[0])
    - 无数据 → 0.5
    margin_weight: from margin-based prediction, higher → tighter confidence band in sigmoid.
    """
    if not historical_ranks and not predicted_rank:
        return 0.5
    if len(historical_ranks) >= 2 and predicted_rank and confidence in ("high", "mid"):
        mixed = list(historical_ranks) + [predicted_rank]
        return compute_admission_probability(user_rank, mixed)
    if len(historical_ranks) >= 2:
        return compute_admission_probability(user_rank, historical_ranks)
    if predicted_rank is not None and predicted_rank > 0:
        return compute_predicted_probability(
            user_rank, predicted_rank, confidence or "mid", confidence_interval,
            margin_weight=margin_weight,
        )
    if historical_ranks:
        return compute_predicted_probability(
            user_rank, historical_ranks[0], confidence or "mid", confidence_interval,
        )
    return 0.5


def recommend_strategy(
    user_rank: int,
    colleges: List[dict],
    toudang_lines: List[dict],
    top_n: int = 10,
    predictions: Optional[dict] = None,
    ref_ranks_by_cid: Optional[dict] = None,
    reach_max_rank: Optional[int] = None,
    safety_min_rank: Optional[int] = None,
    offsets: Optional[dict] = None,
) -> dict:
    """根据位次推荐冲稳保策略，含多年趋势分析

    predictions: dict[college_id, {predicted_min_rank, confidence, confidence_interval}]
                  用于 sigmoid 概率计算和置信度感知分类
    offsets: per-category skip count, e.g. {"reach": 10, "match": 0, "safety": 0}
    """
    college_toudang = defaultdict(list)
    college_toudang_by_year = defaultdict(lambda: defaultdict(list))
    college_pred = {}
    for tl in toudang_lines:
        cid = tl.get("college_id")
        rank = tl.get("min_rank")
        year = tl.get("year")
        if cid and rank:
            college_toudang[cid].append(rank)
            college_toudang_by_year[cid][year].append(rank)
    if predictions:
        for cid, pred in predictions.items():
            college_pred[cid] = pred

    recommendations = {"reach": [], "match": [], "safety": []}

    scored = []
    for college in colleges:
        cid = college["id"]
        ranks = college_toudang.get(cid)
        if not ranks:
            continue

        pred_info = college_pred.get(cid, {})
        conf = pred_info.get("confidence")
        ci = pred_info.get("confidence_interval")
        pred_rank = pred_info.get("predicted_min_rank")
        ref_rank = (ref_ranks_by_cid or {}).get(cid)
        margin_weight = (pred_info.get("margin_info") or {}).get("weight")

        prob = calculate_probability(
            user_rank, ranks, confidence=conf, confidence_interval=ci,
            predicted_rank=pred_rank, margin_weight=margin_weight,
        )
        strategy = classify_strategy(
            user_rank, ranks, prob=prob,
            ref_rank=ref_rank,
            reach_max_rank=reach_max_rank,
            safety_min_rank=safety_min_rank,
        )
        if strategy is None:
            continue

        # 计算多年位次趋势
        yearly = college_toudang_by_year.get(cid, {})
        years_sorted = sorted(yearly.keys())
        if len(years_sorted) >= 2:
            yearly_medians = [mean(yearly[y]) for y in years_sorted]
            rank_trend = _classify_trend(yearly_medians, higher_is_up=False)
        else:
            rank_trend = "数据不足"

        scored.append({
            "college_id": cid,
            "college_name": college.get("name", f"#{cid}"),
            "college_level": college.get("level", ""),
            "college_location": college.get("location", ""),
            "description": college.get("description"),
            "featured_majors": college.get("featured_majors"),
            "college_website": college.get("website"),
            "probability": prob,
            "strategy": strategy,
            "rank_trend": rank_trend,
            "historical_min_rank": min(ranks),
            "historical_avg_rank": round(mean(ranks)),
            "predicted_rank": pred_rank if pred_rank else min(ranks),
        })

    scored.sort(key=lambda x: x["probability"], reverse=True)

    label_to_key = {"冲": "reach", "稳": "match", "保": "safety"}
    total_counts = {"reach": 0, "match": 0, "safety": 0}
    for item in scored:
        key = label_to_key.get(item["strategy"])
        if key:
            total_counts[key] += 1

    offset_map = offsets or {"reach": 0, "match": 0, "safety": 0}
    counter = {"reach": 0, "match": 0, "safety": 0}
    for item in scored:
        strategy = item["strategy"]
        if strategy not in label_to_key:
            continue
        key = label_to_key[strategy]
        if counter[key] < offset_map.get(key, 0):
            counter[key] += 1
            continue
        if len(recommendations[key]) < top_n:
            recommendations[key].append(item)

    return {
        "user_rank": user_rank,
        "recommendations": recommendations,
        "summary": {
            "reach_count": len(recommendations["reach"]),
            "match_count": len(recommendations["match"]),
            "safety_count": len(recommendations["safety"]),
        },
        "total_counts": total_counts,
    }


_logger = __import__("logging").getLogger("engine")

_config_cache = {}
_config_cache_time = {}

def _load_config_set(key: str) -> set:
    import time, json
    now = time.time()
    if key in _config_cache and now - _config_cache_time.get(key, 0) < 30:
        return _config_cache[key]
    from backend.models.schemas import SessionLocal, AppConfig
    db = SessionLocal()
    try:
        row = db.query(AppConfig).filter(AppConfig.config_key == key).first()
        val = set(json.loads(row.config_value)) if row and row.config_value else set()
        _config_cache[key] = val
        _config_cache_time[key] = now
        return val
    except Exception:
        _logger.warning("Failed to load config key=%s, falling back to default", key)
        return set()
    finally:
        db.close()

def _get_config(key: str, default: set = None) -> set:
    v = _load_config_set(key)
    return v if v else (default or set())

_REMOTE_LOCATIONS_DEFAULT = {"哈尔滨","西安","重庆","成都","昆明","兰州","乌鲁木齐","呼和浩特","银川","西宁","拉萨","贵阳","南宁","海口","大理","曲靖","玉溪","楚雄","蒙自","徐州","无锡"}

_COLD_HOT_MAJORS_DEFAULT = {
    "材料成型及控制工程","建筑环境与能源应用工程","水利水电工程","食品科学与工程",
    "生物工程","统计学","护理学","电子科学与技术","自动化","机械设计制造及其自动化",
    "物联网工程","材料科学与工程","能源与动力工程","测控技术与仪器","地质工程",
    "石油工程","安全工程","交通运输","船舶与海洋工程","核工程与核技术",
}

def get_remote_locations():
    return _get_config("remote_locations", _REMOTE_LOCATIONS_DEFAULT)

def get_cold_hot_majors():
    return _get_config("cold_hot_majors", _COLD_HOT_MAJORS_DEFAULT)

def get_expansion_majors():
    return _get_config("expansion_majors")

def get_new_majors():
    return _get_config("new_majors")


def _check_supplement_tags(cid, supp_by_college, recent_years, tags, reasons):
    """Determine 征集 tags from supp_by_college index."""
    supps = supp_by_college.get(cid, [])
    supp_years = set(s["year"] for s in supps)
    recent_supp = supp_years & set(recent_years[-2:])
    if len(recent_supp) >= 2:
        tags.append("连续两年征集")
        reasons.append(f"{','.join(str(y) for y in sorted(recent_supp))}年均有征集志愿")
    elif len(recent_supp) == 1:
        tags.append("近一年征集")
        reasons.append("近年有征集志愿")


def _check_location_tags(level, location, tags, reasons):
    """Determine 偏远211/重点大学 tags."""
    is_211 = "211" in level or "985" in level
    is_remote = location in get_remote_locations()
    if is_211 and is_remote:
        tags.append("偏远211")
        reasons.append(f"位于{location}的{level}院校")
    elif is_211:
        tags.append("重点大学")
        reasons.append(f"{level}重点院校")


def _check_expansion_tags(cid, plans_by_college_year, recent_years, major_map, tags, reasons):
    """Determine 扩招 tags from plan data."""
    plans_cy = plans_by_college_year.get(cid, {})
    yearly_totals = {}
    for y in recent_years:
        yearly_totals[y] = sum(p.get("planned_count", 0) or 0 for p in plans_cy.get(y, []))
    sorted_years = sorted(yearly_totals.keys())
    expansion = False
    for i in range(1, len(sorted_years)):
        if yearly_totals[sorted_years[i]] > yearly_totals[sorted_years[i - 1]]:
            expansion = True
            break
    expansion_majors = get_expansion_majors()
    if expansion_majors and recent_years:
        for p in plans_cy.get(recent_years[-1], []):
            mid = p.get("major_id")
            if mid and major_map.get(mid) in expansion_majors:
                expansion = True
                break
    if expansion:
        tags.append("扩招")
        reasons.append("近年招生计划增长")
    return yearly_totals, sorted_years


def _check_cold_hot_tags(cid, plans_by_college_year, recent_years, major_map, tags, reasons):
    """Determine 冷门好就业 tags."""
    cold_found = []
    if recent_years:
        for p in plans_by_college_year.get(cid, {}).get(recent_years[-1], []):
            mid = p.get("major_id")
            if mid and major_map.get(mid) in get_cold_hot_majors():
                cold_found.append({"major_id": mid, "name": major_map[mid]})
    if cold_found:
        tags.append("冷门好就业")
        reasons.append(f"含冷门好就业专业: {', '.join(m['name'] for m in cold_found[:3])}")
    return cold_found


def _check_new_major_tags(cid, majors_by_college_year, recent_years, major_map, tags, reasons):
    """Determine 新增专业 tags."""
    if len(recent_years) < 2:
        return
    prev_majors = majors_by_college_year[cid].get(recent_years[-2], set())
    cur_majors = majors_by_college_year[cid].get(recent_years[-1], set())
    new_majors = cur_majors - prev_majors
    config_new = get_new_majors()
    if config_new:
        for mid in cur_majors:
            if mid in major_map and major_map[mid] in config_new:
                new_majors.add(mid)
    if new_majors:
        tags.append("新增专业")
        new_names = [major_map[mid] for mid in list(new_majors)[:3] if mid in major_map]
        if new_names:
            reasons.append(f"新增专业: {', '.join(new_names)}")


def analyze_bargain_picks(
    colleges: List[dict],
    supp_records: List[dict],
    enrollment_plans: List[dict],
    toudang_lines: List[dict],
    major_score_lines: List[dict],
    major_map: Dict[int, str],
    rank_min: Optional[int] = None,
    rank_max: Optional[int] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    """捡漏分析 — 找出值得捡漏的院校和专业"""
    supp_by_college = defaultdict(list)
    for s in supp_records:
        supp_by_college[s["college_id"]].append(s)

    plans_by_college_year = defaultdict(lambda: defaultdict(list))
    for p in enrollment_plans:
        plans_by_college_year[p["college_id"]][p["year"]].append(p)

    toudang_by_college = defaultdict(list)
    for t in toudang_lines:
        toudang_by_college[t["college_id"]].append(t)

    majors_by_college_year = defaultdict(lambda: defaultdict(set))
    for m in major_score_lines:
        if m.get("major_id"):
            majors_by_college_year[m["college_id"]][m["year"]].add(m["major_id"])

    filter_info = {}
    rank_lo = rank_hi = None
    score_lo = score_hi = None
    if rank_min is not None and rank_max is not None:
        rank_lo, rank_hi = rank_min, rank_max
        filter_info["rank_range"] = {"lo": rank_lo, "hi": rank_hi}
    if score_min is not None and score_max is not None:
        score_lo, score_hi = score_min, score_max
        filter_info["score_range"] = {"lo": score_lo, "hi": score_hi}

    results = []
    all_years = sorted(set(p["year"] for p in enrollment_plans))
    recent_years = all_years[-3:] if len(all_years) >= 3 else all_years
    if not recent_years:
        return {"total": 0, "picks": [], "filter": {"rank_range": None, "score_range": None}, "summary": {}}

    for college in colleges:
        cid = college["id"]
        name = college.get("name", f"#{cid}")
        location = college.get("location", "")
        level = college.get("level", "")
        tags = []
        reasons = []

        _check_supplement_tags(cid, supp_by_college, recent_years, tags, reasons)
        _check_location_tags(level, location, tags, reasons)
        yearly_totals, sorted_years = _check_expansion_tags(cid, plans_by_college_year, recent_years, major_map, tags, reasons)
        cold_found = _check_cold_hot_tags(cid, plans_by_college_year, recent_years, major_map, tags, reasons)
        _check_new_major_tags(cid, majors_by_college_year, recent_years, major_map, tags, reasons)

        if not tags:
            continue

        td = toudang_by_college.get(cid, [])
        latest_td = max(td, key=lambda x: x.get("year", 0)) if td else None

        # Check rank/score match against any recent toudang record
        rank_match = score_match = True
        if rank_lo is not None:
            rank_match = any(
                t.get("min_rank") and rank_lo <= t["min_rank"] <= rank_hi
                for t in td if t.get("year") in recent_years[-2:]
            )
        if score_lo is not None:
            score_match = any(
                t.get("min_score") is not None and score_lo <= t["min_score"] <= score_hi
                for t in td if t.get("year") in recent_years[-2:]
            )
        if not rank_match or not score_match:
            continue

        supps = supp_by_college.get(cid, [])
        results.append({
            "college_id": cid,
            "college_name": name,
            "location": location,
            "level": level,
            "description": college.get("description"),
            "featured_majors": college.get("featured_majors"),
            "website": college.get("website"),
            "tags": tags,
            "reasons": reasons,
            "latest_min_score": latest_td.get("min_score") if latest_td else None,
            "latest_min_rank": latest_td.get("min_rank") if latest_td else None,
            "supp_count": len(supps),
            "hot_majors": cold_found[:5],
            "yearly_plan": {str(y): yearly_totals.get(y, 0) for y in sorted_years},
            "plan_years": sorted_years,
        })

    results.sort(key=lambda x: len(x["tags"]), reverse=True)
    result = {
        "total": len(results),
        "picks": results,
        "filter": filter_info,
        "summary": {
            "remote_211": sum(1 for r in results if "偏远211" in r["tags"]),
            "supp_continuous": sum(1 for r in results if "连续两年征集" in r["tags"]),
            "expansion": sum(1 for r in results if "扩招" in r["tags"]),
            "new_majors": sum(1 for r in results if "新增专业" in r["tags"]),
        },
    }
    return result


def analyze_rank_distribution(toudang_lines: List[dict]) -> List[dict]:
    """分析位次分布，含对应分数区间"""
    valid = [(t.get("min_rank"), t.get("min_score")) for t in toudang_lines
             if t.get("min_rank") and t.get("min_score") is not None]
    if not valid:
        return []
    max_rank = max(r for r, _ in valid)
    ranges = get_rank_buckets(max_rank)
    analysis = []
    for lo, hi in ranges:
        items = [(r, s) for r, s in valid if lo <= r <= hi]
        if not items:
            continue
        scores = [s for _, s in items]
        analysis.append({
            "rank_range": f"{lo}-{hi}",
            "colleges_count": len(items),
            "percentage": round(len(items) / len(valid) * 100, 1),
            "score_min": round(min(scores), 1),
            "score_max": round(max(scores), 1),
            "score_avg": round(sum(scores) / len(scores), 1),
        })
    return analysis
