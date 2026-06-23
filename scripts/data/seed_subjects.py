"""
Seed subject_requirements for EnrollmentPlan (per-college-per-major-per-category)
and Major (fallback default). New format: {"type":"required"|"any_of"|"none", "subjects":["物理",...]}

3+1+2 vs 3+3:
- 3+1+2: 物理/历史互斥，student_category 指示首选科目（理工=物理, 历史=历史）
- 3+3: 任意组合，无首选/再选之分，student_category 仅为分类标签
- Province.policy_doc.gaokao_mode 控制模式，默认 "3+1+2"
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from backend.models.schemas import SessionLocal, Province
from sqlalchemy import text

# ── 学科门类映射规则 ──
DISCIPLINE_RULES = {
    "01": {"type": "none", "subjects": []},                   # 哲学
    "02": {"type": "none", "subjects": []},                   # 经济学
    "03": {"type": "none", "subjects": []},                   # 法学
    "04": {"type": "none", "subjects": []},                   # 教育学
    "05": {"type": "none", "subjects": []},                   # 文学
    "06": {"type": "required", "subjects": ["历史"]},         # 历史学
    "07": {"type": "required", "subjects": ["物理"]},         # 理学
    "08": {"type": "required", "subjects": ["物理"]},         # 工学
    "09": {"type": "none", "subjects": []},                   # 农学
    "10": {"type": "required", "subjects": ["物理", "化学"]}, # 医学
    "12": {"type": "none", "subjects": []},                   # 管理学
    "13": {"type": "none", "subjects": []},                   # 艺术学
    "14": {"type": "none", "subjects": []},                   # 交叉学科
}

KEYWORD_OVERRIDES = {
    "临床医学": {"type": "required", "subjects": ["物理", "化学"]},
    "口腔医学": {"type": "required", "subjects": ["物理", "化学"]},
    "麻醉学": {"type": "required", "subjects": ["物理", "化学"]},
    "医学影像学": {"type": "required", "subjects": ["物理", "化学"]},
    "预防医学": {"type": "required", "subjects": ["物理", "化学"]},
    "中医学": {"type": "any_of", "subjects": ["化学", "生物"]},
    "药学": {"type": "required", "subjects": ["化学"]},
    "中药学": {"type": "required", "subjects": ["化学"]},
    "化学": {"type": "required", "subjects": ["化学"]},
    "物理学": {"type": "required", "subjects": ["物理"]},
    "生物科学": {"type": "required", "subjects": ["物理"]},
    "生物工程": {"type": "required", "subjects": ["物理"]},
    "心理学": {"type": "none", "subjects": []},
    "政治学": {"type": "required", "subjects": ["政治"]},
    "思想政治": {"type": "required", "subjects": ["政治"]},
    "公安学": {"type": "required", "subjects": ["政治"]},
    "地理": {"type": "required", "subjects": ["地理"]},
    "地质": {"type": "required", "subjects": ["物理"]},
    "海洋": {"type": "required", "subjects": ["物理"]},
    "大气": {"type": "required", "subjects": ["物理"]},
    "核": {"type": "required", "subjects": ["物理"]},
    "水利": {"type": "required", "subjects": ["物理"]},
    "建筑": {"type": "required", "subjects": ["物理"]},
    "遥感": {"type": "required", "subjects": ["物理"]},
    "测绘": {"type": "required", "subjects": ["物理"]},
    "考古": {"type": "required", "subjects": ["历史"]},
    "文物": {"type": "required", "subjects": ["历史"]},
    "护理": {"type": "any_of", "subjects": ["化学", "生物"]},
    "国际政治": {"type": "none", "subjects": []},
    "国际关系": {"type": "none", "subjects": []},
}

# ── 3+1+2 科类分组（根据 student_category） ──
PHYSICAL_CATEGORIES = {"理工"}          # 首选科目 = 物理
HISTORY_CATEGORIES = {"历史", "历史学"} # 首选科目 = 历史
NEUTRAL_CATEGORIES = {"体育"}           # 无首选科目限制

# ── 帮助函数 ──

def _get_major_requirement(code: str, name: str) -> dict:
    prefix = code[:2] if len(code) >= 2 else "00"
    for kw, override in KEYWORD_OVERRIDES.items():
        if kw in name:
            return dict(override)
    return dict(DISCIPLINE_RULES.get(prefix, {"type": "none", "subjects": []}))


def _strip_subject(req: dict, subject: str) -> dict:
    """从要求中移除某科目。如果移除后条件为空则返回 none。"""
    subjects = [s for s in req.get("subjects", []) if s != subject]
    if not subjects:
        return {"type": "none", "subjects": []}
    return {"type": req["type"], "subjects": subjects}


def _adapt_for_category(ep_req: dict, category: str, gaokao_mode: str, discipline: str) -> dict:
    """
    根据选科模式和科类调整要求。
    - 3+3: 不做任何首选科目约束，直接使用专业要求
    - 3+1+2: 根据 student_category 调整物理/历史要求
    """
    if gaokao_mode == "3+3":
        return dict(ep_req)

    # 以下为 3+1+2 逻辑
    cat_norm = (category or "").strip()

    if cat_norm in HISTORY_CATEGORIES:
        # 历史类学生不能选物理 → 移除物理要求
        return _strip_subject(ep_req, "物理")

    if cat_norm in PHYSICAL_CATEGORIES:
        # 理工类学生选了物理 → 保持原有要求
        return dict(ep_req)

    if cat_norm in NEUTRAL_CATEGORIES:
        # 体育类无限定 → 降级为 none
        return {"type": "none", "subjects": []}

    # 艺术 / 院校_* / 未知科类 → 降级为 none
    if any(kw in cat_norm for kw in ["艺术", "美术", "音乐", "舞蹈", "播音", "编导"]):
        return {"type": "none", "subjects": []}

    return dict(ep_req)


# ── 主流程 ──

session = SessionLocal()

# 读取省份的高考模式（若无则默认 3+1+2）
province = session.query(Province).filter(Province.id == 1).first()
province_policy = province.policy_doc or {} if province else {}
gaokao_mode = province_policy.get("gaokao_mode", "3+1+2")
print(f"Province: {province.name if province else 'N/A'}, mode: {gaokao_mode}")

# Step 1: 更新 Majors（兜底默认值）
majors = session.execute(text("SELECT id, code, name, category, discipline FROM majors")).fetchall()
major_reqs = {}
for row in majors:
    req = _get_major_requirement(row.code, row.name)
    major_reqs[row.id] = req
    session.execute(
        text("UPDATE majors SET subject_requirements=:sr WHERE id=:id"),
        {"sr": json.dumps(req, ensure_ascii=False), "id": row.id}
    )
session.commit()
print(f"Updated {len(majors)} majors")

# Step 2: 更新 EnrollmentPlan（院校 + 科类级）
# 读取所有 plan，按 category 调整要求
plans = session.execute(text("""
    SELECT e.id, e.major_id, e.student_category, m.code, m.name, m.discipline
    FROM enrollment_plans e
    JOIN majors m ON e.major_id=m.id
    WHERE e.subject_requirements IS NULL
""")).fetchall()
print(f"Processing {len(plans)} enrollment plans...")

updated_ep = 0
none_skipped = 0
history_stripped = 0

for p in plans:
    base_req = major_reqs.get(p.major_id, {"type": "none", "subjects": []})
    adapted = _adapt_for_category(base_req, p.student_category, gaokao_mode, p.discipline)

    session.execute(
        text("UPDATE enrollment_plans SET subject_requirements=:sr WHERE id=:id"),
        {"sr": json.dumps(adapted, ensure_ascii=False), "id": p.id}
    )
    updated_ep += 1
    if adapted["type"] == "none":
        none_skipped += 1
    if base_req != adapted:
        history_stripped += 1

session.commit()

print(f"  Updated: {updated_ep}")
print(f"  Skipped (none): {none_skipped}")
print(f"  Category-adjusted (物理 stripped for 文史): {history_stripped}")
session.close()
