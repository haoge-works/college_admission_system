"""Tests for backend.core.subject_matcher"""
from backend.core.subject_matcher import resolve_requirements, match_subjects

def test_required_match():
    req = {"type": "required", "subjects": ["物理"]}
    assert match_subjects(req, {"物理", "化学", "生物"}) == "full"

def test_required_mismatch():
    req = {"type": "required", "subjects": ["物理"]}
    assert match_subjects(req, {"历史", "化学", "生物"}) == "mismatch"

def test_any_of_match():
    req = {"type": "any_of", "subjects": ["化学", "生物"]}
    assert match_subjects(req, {"物理", "化学", "地理"}) == "full"

def test_any_of_mismatch():
    req = {"type": "any_of", "subjects": ["化学", "生物"]}
    assert match_subjects(req, {"物理", "政治", "地理"}) == "mismatch"

def test_none_always_match():
    assert match_subjects({"type": "none", "subjects": []}, set()) == "full"
    assert match_subjects({"type": "none", "subjects": []}, {"物理", "化学"}) == "full"

def test_ep_overrides_major():
    """EP with actual requirements overrides major fallback."""
    major_req = {"type": "required", "subjects": ["物理"]}
    # EP has real requirements → takes priority
    ep_req = {"type": "required", "subjects": ["化学"]}
    resolved = resolve_requirements(ep_req, major_req)
    assert resolved["type"] == "required"
    assert "化学" in resolved["subjects"]

def test_ep_none_falls_back_to_major():
    """EP with type=none → fall back to major requirements."""
    ep_req = {"type": "none", "subjects": []}
    major_req = {"type": "required", "subjects": ["物理"]}
    resolved = resolve_requirements(ep_req, major_req)
    assert resolved["type"] == "required"
    assert "物理" in resolved["subjects"]

def test_major_fallback():
    resolved = resolve_requirements(None, {"type": "required", "subjects": ["物理"]})
    assert resolved["type"] == "required"

def test_both_none():
    resolved = resolve_requirements(None, None)
    assert resolved["type"] == "none"

def test_old_format_compat():
    old = {"required": ["物理"], "recommended": ["化学"]}
    resolved = resolve_requirements(None, old)
    assert resolved["type"] == "required"
    assert "物理" in resolved["subjects"]

def test_json_string_compat():
    resolved = resolve_requirements('{"type":"required","subjects":["历史"]}', None)
    assert resolved["type"] == "required"
    assert "历史" in resolved["subjects"]
