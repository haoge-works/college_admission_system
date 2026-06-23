"""选科匹配模块 — 3+1+2 选科要求匹配"""
import json
from typing import Optional, Set, Dict

def resolve_requirements(
    ep_subject_requirements: Optional[dict],
    major_subject_requirements: Optional[dict],
) -> dict:
    """解析有效的选科要求链: EnrollmentPlan → Major → none"""
    if ep_subject_requirements is not None:
        req = _normalize(ep_subject_requirements)
        if req.get("type") != "none":
            return req
    if major_subject_requirements is not None:
        return _normalize(major_subject_requirements)
    return {"type": "none", "subjects": []}

def _normalize(req) -> dict:
    """将任意格式的标准化为 dict。支持 str/json/dict，兼容新旧格式。"""
    if isinstance(req, str):
        try:
            req = json.loads(req)
        except (json.JSONDecodeError, TypeError):
            return {"type": "none", "subjects": []}
    if not isinstance(req, dict):
        return {"type": "none", "subjects": []}
    # 新旧格式兼容
    if "type" in req:
        return {
            "type": req["type"] if req["type"] in ("required", "any_of", "none") else "none",
            "subjects": list(req.get("subjects", [])),
        }
    # 旧格式: {"required":[...], "recommended":[...]}
    required = req.get("required", [])
    if required:
        return {"type": "required", "subjects": list(required)}
    return {"type": "none", "subjects": []}

def match_subjects(requirements: dict, user_subs: Set[str]) -> str:
    """
    判断选科是否匹配。
    Returns: "full" (匹配) 或 "mismatch" (不匹配)
    """
    req_type = requirements.get("type", "none")
    subjects = set(requirements.get("subjects", []))

    if req_type == "none" or not subjects:
        return "full"

    if req_type == "required":
        return "full" if subjects.issubset(user_subs) else "mismatch"

    if req_type == "any_of":
        return "full" if subjects & user_subs else "mismatch"

    return "full"
