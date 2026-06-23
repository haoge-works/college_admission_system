"""插入省份和批次基础数据"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from backend.models.schemas import (
    Province, Batch, Major, engine, Base, SessionLocal
)


def seed():
    session = SessionLocal()

    # ── 省份 ──
    yunnan = Province(name="云南省", code="53", policy_doc={
        "gaokao_type": "全国III卷(2023年前)/新课标II卷(2024年后)",
        "admission_mode": "平行志愿",
        "batches": ["提前批", "国家专项", "一本", "一本预科", "二本", "二本预科", "本科批B段", "专科"],
        "score_categories": ["文史", "理工"],
        "special_policies": ["少数民族预科", "边疆地区加分", "农村专项"]
    })
    session.add(yunnan)

    # ── 批次（按录取先后顺序）──
    batches = [
        Batch(name="提前批", code="tiqian", level=1),
        Batch(name="国家专项", code="guojia_zhuanxiang", level=2),
        Batch(name="地方专项", code="difang_zhuanxiang", level=3),
        Batch(name="高校专项", code="gaoxiao_zhuanxiang", level=4),
        Batch(name="一本", code="yiben", level=10),
        Batch(name="一本预科", code="yiben_yuke", level=11),
        Batch(name="二本", code="erben", level=20),
        Batch(name="二本预科", code="erben_yuke", level=21),
        Batch(name="专科", code="zhuanke", level=30),
        Batch(name="专科预科", code="zhuanke_yuke", level=31),
        Batch(name="本科批B段", code="benkepiB", level=15),
    ]
    for b in batches:
        session.add(b)

    # ── 占位专业（院校级招生计划汇总用）──
    agg_major = Major(name="招生计划汇总（院校级）", code="AGGREGATE", category="汇总", discipline="汇总")
    session.add(agg_major)

    session.commit()
    print(f"已插入省份: {yunnan.name} (id={yunnan.id})")
    print(f"已插入 {len(batches)} 个批次:")
    for b in batches:
        print(f"  - {b.name} (level={b.level})")
    print(f"已插入占位专业: {agg_major.name} (id={agg_major.id})")
    session.close()


if __name__ == "__main__":
    seed()
