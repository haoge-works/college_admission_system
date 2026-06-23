"""
评估学习引擎预测精度。

从 prediction_log 读取预测值与实际值的对比，计算 MAE、MAPE 等指标。
按年份、科类、分段输出，辅助判断模型是否需改进。

用法:
    python -m backend.models.evaluate
    python -m backend.models.evaluate --year 2025
"""

import argparse
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from collections import defaultdict
from statistics import mean, stdev


def _get_predictions(year=None):
    from backend.models.schemas import SessionLocal, PredictionLog
    db = SessionLocal()
    try:
        q = db.query(PredictionLog).filter(
            PredictionLog.actual_rank.isnot(None),
        )
        if year:
            q = q.filter(PredictionLog.target_year == year)
        return q.order_by(PredictionLog.target_year, PredictionLog.category, PredictionLog.college_id).all()
    finally:
        db.close()


def _classify_band(rank: int) -> str:
    if rank < 5000:
        return "高分段 (<5000)"
    elif rank < 30000:
        return "中分段 (5000-30000)"
    else:
        return "低分段 (>30000)"


def compute_metrics(year=None):
    rows = _get_predictions(year)
    if not rows:
        print("prediction_log 中无包含 actual_rank 的记录")
        print("提示：需有真实投档线数据导入并触发反馈循环后才会生成。")
        return

    print(f"\n共 {len(rows)} 条可评估记录 (含 actual_rank)\n")

    # Group by year + category + band
    groups = defaultdict(list)

    for r in rows:
        err = r.predicted_rank - r.actual_rank
        abs_err = abs(err)
        mape = abs_err / max(r.actual_rank, 1) * 100
        band = _classify_band(r.actual_rank)
        groups[(r.target_year, r.category, band)].append({
            "college_id": r.college_id,
            "target_year": r.target_year,
            "category": r.category,
            "predicted": r.predicted_rank,
            "actual": r.actual_rank,
            "abs_err": abs_err,
            "err": err,
            "mape": mape,
            "bias_correction": r.bias_correction or 0,
        })
        groups[("汇总", "", "")].append(groups[(r.target_year, r.category, band)][-1])

    # Print results
    for key in sorted(groups.keys(), key=lambda k: str(k)):
        items = groups[key]
        n = len(items)
        if n < 2:
            continue
        mae = mean(i["abs_err"] for i in items)
        mape = mean(i["mape"] for i in items)
        mae_stdev = stdev(i["abs_err"] for i in items) if n >= 2 else 0
        bias = mean(i["err"] for i in items)
        avg_pred = mean(i["predicted"] for i in items)
        avg_actual = mean(i["actual"] for i in items)
        avg_corr = mean(i["bias_correction"] for i in items)

        year_label, cat_label, band_label = key
        label = f"{year_label} {cat_label} {band_label}".strip()

        print(f"\n{'='*60}")
        print(f"  {label:40s} n={n:6d}")
        print(f"{'='*60}")
        print(f"  MAE:          {mae:>8.0f} 位次")
        print(f"  MAE 标准差:    {mae_stdev:>8.0f} 位次")
        print(f"  MAPE:         {mape:>7.2f} %")
        print(f"  平均偏差:     {bias:>+8.0f} 位次 (负=预测偏高, 正=预测偏低)")
        print(f"  平均预测值:    {avg_pred:>8.0f} 位次")
        print(f"  平均实际值:    {avg_actual:>8.0f} 位次")
        print(f"  平均偏差修正:  {avg_corr:>+8.0f} 位次")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="评估学习引擎预测精度")
    parser.add_argument("--year", type=int, help="限定年份")
    args = parser.parse_args()
    compute_metrics(args.year)
