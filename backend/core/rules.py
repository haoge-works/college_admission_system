"""Admission rules engine — college-level simulation with optional 专业级差."""

from typing import List, Dict, Optional
import random
from pydantic import BaseModel
from backend.core.probability import compute_admission_probability


class AdmissionRule(BaseModel):
    province_id: int
    year: int
    batch: str
    admission_type: str
    admission_mode: str
    sorting_criteria: str
    group_based_admission: bool = False
    major_differentials: List[int] = []  # 专业级差，如 [3, 2, 1, 0] 表示第2个专业减3分，第3个减5分...


class PlanVerificationResult(BaseModel):
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []


class SimulatedChoice(BaseModel):
    order: int
    college_id: int
    major_id: int
    admitted: bool
    probability: float
    strategy_label: str = ""
    subject_match: bool = True
    adjusted_rank: Optional[int] = None  # 级差调整后的位次


class SimulationResult(BaseModel):
    plan_id: Optional[str] = None
    simulation_results: List[SimulatedChoice]
    final_admission: Optional[SimulatedChoice] = None
    analysis: dict = {}


class AdmissionEngine:
    def __init__(
        self,
        rules: List[AdmissionRule],
        historical_data: List[dict],
        current_user_rank: Optional[int] = None,
        rank_density: Optional[float] = None,  # 每分对应位次密度（用于级差分→位次转换）
    ):
        self.rules = rules
        self.historical_data = historical_data
        self.current_user_rank = current_user_rank
        self.rank_density = rank_density  # 如 500 表示每1分对应500个位次
        self._build_lookup()

    def _build_lookup(self):
        self._college_ranks: Dict[int, List[int]] = {}
        for record in self.historical_data:
            cid = record.get("college_id")
            rank = record.get("rank")
            if cid and rank:
                self._college_ranks.setdefault(cid, []).append(rank)

    def validate_plan(self, choices: List[dict]) -> PlanVerificationResult:
        errors = []
        warnings = []

        if not choices:
            errors.append("志愿方案不能为空")
            return PlanVerificationResult(is_valid=False, errors=errors)

        seen = set()
        for i, choice in enumerate(choices):
            college_id = choice.get("college_id")
            major_id = choice.get("major_id")
            order = choice.get("order", i + 1)

            if college_id is None or major_id is None:
                errors.append(f"第 {i+1} 个志愿缺少 college_id 或 major_id")
                continue

            key = (college_id, major_id)
            if key in seen:
                errors.append(f"重复填报了相同的院校专业组合: 院校 {college_id}, 专业 {major_id}")
            seen.add(key)

            if order != i + 1:
                errors.append(f"第 {i+1} 个志愿的序号 (order={order}) 不正确")

        return PlanVerificationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def _calculate_probability(self, college_id: int, adjusted_rank: Optional[int] = None) -> float:
        """基于历史投档线位次计算录取概率，支持级差调整后的位次"""
        ranks = self._college_ranks.get(college_id)
        if not ranks:
            return 0.5
        user_rank = adjusted_rank if adjusted_rank is not None else self.current_user_rank
        if user_rank is None:
            return 0.5
        return compute_admission_probability(user_rank, ranks)

    def _classify_strategy(self, college_id: int, adjusted_rank: Optional[int] = None) -> str:
        ranks = self._college_ranks.get(college_id)
        effective_rank = adjusted_rank if adjusted_rank is not None else self.current_user_rank
        if not ranks or effective_rank is None:
            return "冲"
        mu = sum(ranks) / len(ranks)
        ratio = mu / effective_rank if effective_rank > 0 else 1.0
        if ratio < 0.7:
            return "冲"
        if ratio > 1.5:
            return "保"
        if ratio <= 0.9:
            return "冲"
        elif ratio <= 1.1:
            return "稳"
        else:
            return "保"

    def _compute_differential_adjustment(self, college_group_index: int, differentials: List[int]) -> Optional[int]:
        """Compute rank adjustment from score differential.

        college_group_index: 0-based index within same-college group (0 = first major, no differential)
        differentials: list of score deductions, e.g. [3, 2, 1, 0]
        Returns: rank to add (positive = worse rank) or None if no differential
        """
        if not differentials or college_group_index == 0:
            return None
        density = self.rank_density or 500  # default: 每分 500 位次
        cum_diff = sum(differentials[:college_group_index])
        return int(cum_diff * density)

    def simulate_admission(self, choices: List[dict]) -> SimulationResult:
        results = []
        final_admission = None

        # Get differentials from first rule if available
        differentials = self.rules[0].major_differentials if self.rules else []

        # Build college groups: consecutive choices with same college_id
        college_groups = []
        current_group = []
        for c in choices:
            cid = c.get("college_id")
            if not current_group or current_group[0].get("college_id") == cid:
                current_group.append(c)
            else:
                college_groups.append(current_group)
                current_group = [c]
        if current_group:
            college_groups.append(current_group)

        for group in college_groups:
            for idx, choice in enumerate(group):
                cid = choice["college_id"]
                rank_adj = self._compute_differential_adjustment(idx, differentials)
                adjusted_rank = self.current_user_rank
                if rank_adj and adjusted_rank:
                    adjusted_rank = adjusted_rank + rank_adj  # higher rank = worse

                prob = self._calculate_probability(cid, adjusted_rank)
                strategy = self._classify_strategy(cid, adjusted_rank)

                rng = random.Random(adjusted_rank * (choice.get("order", idx + 1)) if adjusted_rank else idx)
                admitted = rng.random() < prob

                sim = SimulatedChoice(
                    order=choice.get("order", len(results) + 1),
                    college_id=cid,
                    major_id=choice.get("major_id", 0),
                    admitted=admitted,
                    probability=prob,
                    strategy_label=strategy,
                    adjusted_rank=adjusted_rank,
                )
                results.append(sim)

                if admitted and final_admission is None:
                    final_admission = sim

        reach = sum(1 for r in results if r.strategy_label == "冲" and r.admitted)
        match_count = sum(1 for r in results if r.strategy_label == "稳" and r.admitted)
        safety = sum(1 for r in results if r.strategy_label == "保" and r.admitted)

        return SimulationResult(
            simulation_results=results,
            final_admission=final_admission,
            analysis={
                "total_choices": len(choices),
                "admitted_choice": final_admission.order if final_admission else None,
                "strategy_distribution": {
                    "reach": sum(1 for r in results if r.strategy_label == "冲"),
                    "match": sum(1 for r in results if r.strategy_label == "稳"),
                    "safety": sum(1 for r in results if r.strategy_label == "保"),
                },
                "admitted_by_strategy": {
                    "reach": reach,
                    "match": match_count,
                    "safety": safety,
                },
            },
        )
