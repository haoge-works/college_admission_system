from pydantic import BaseModel, ConfigDict
from typing import Optional, List


class MajorCreate(BaseModel):
    name: str
    code: str
    category: str
    description: Optional[str] = None


class ProvinceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str
    policy_doc: Optional[dict] = None


class PlanValidateRequest(BaseModel):
    user_id: str
    province_id: int
    year: int
    choices: List[dict]


class PredictionRequest(BaseModel):
    user_id: str
    province_id: int
    years: List[int]
    user_rank: int
    user_score: Optional[float] = None
    choices: List[dict]
    category: Optional[str] = None  # 文史/理工等
    major_id: Optional[int] = None  # 限定专业
    location: Optional[str] = None  # 限定城市
    subjects: Optional[List[str]] = None  # 用户选科，如 ["物理", "化学", "生物"]
    target_year: Optional[int] = None  # 预测目标年份，默认 = max(years) + 1
    major_differentials: Optional[List[int]] = None  # 专业级差，如 [3, 2, 1, 0]


class TradeoffRequest(BaseModel):
    college_id_a: int
    major_id_a: int
    college_id_b: int
    major_id_b: int
    user_rank: int
    category: str = "理工"
    province_id: int = 1


class RecommendRequest(BaseModel):
    user_rank: int
    user_score: Optional[float] = None
    province_id: int = 1
    years: List[int] = [2024]
    category: str = "理工"
    top_n: int = 10
    subjects: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    college_ids: Optional[List[int]] = None
    major_ids: Optional[List[int]] = None
    natures: Optional[List[str]] = None
    plan_types: Optional[List[str]] = None
    target_year: Optional[int] = None  # 预测目标年份，默认 = max(years) + 1
    reach_ratio: Optional[float] = None    # 冲百分比，如 0.9 = user_rank×0.9
    safety_ratio: Optional[float] = None   # 保百分比，如 1.2 = user_rank×1.2
    offset_reach: int = 0       # 冲翻页偏移
    offset_match: int = 0       # 稳翻页偏移
    offset_safety: int = 0      # 保翻页偏移


class PlanCreateRequest(BaseModel):
    user_id: str = "default"
    plan_name: str
    province_id: int = 1
    year: int
    choices: List[dict]

class PlanUpdateRequest(BaseModel):
    plan_name: Optional[str] = None
    choices: Optional[List[dict]] = None

class PlanCompareRequest(BaseModel):
    plan_id_a: int
    plan_id_b: int
    user_rank: int
    category: str = "理工"
    province_id: int = 1

class TrendQueryParams(BaseModel):
    province_id: int = 1
    year: Optional[int] = None
    category: Optional[str] = None
