"""高考志愿填报助手 — 交互式命令行工具"""
import sys
import json
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    import httpx
except ImportError:
    os.system("pip install httpx -q")
    import httpx

API = "http://localhost:8089"
client = httpx.Client(timeout=15)


def api_get(path: str) -> dict:
    r = client.get(f"{API}{path}")
    if r.status_code == 200:
        return r.json()
    return {"error": f"HTTP {r.status_code}"}


def api_post(path: str, data: dict) -> dict:
    r = client.post(f"{API}{path}", json=data)
    if r.status_code == 200:
        return r.json()
    return {"error": f"HTTP {r.status_code}"}


def cmd_colleges(args: list):
    """查询院校 /colleges [name] [level]"""
    params = ""
    for arg in args:
        if arg.isdigit():
            data = api_get(f"/colleges/{arg}")
            if "error" in data:
                print(data["error"])
            else:
                print(f"  {data['name']} ({data['code']})")
                print(f"  所在地: {data['location']}, 层次: {data['level']}, 性质: {data['nature']}")
            return
        elif arg.startswith("level="):
            params += f"&level={arg[6:]}"
        else:
            params += f"&name={arg}"
    data = api_get(f"/colleges?{params.lstrip('&')}")
    if isinstance(data, list):
        print(f"共 {len(data)} 所院校:")
        for c in data[:20]:
            print(f"  {c['id']}. {c['name']} [{c.get('level','')}]")
        if len(data) > 20:
            print(f"  ... 还有 {len(data)-20} 所")
    else:
        print(f"错误: {data}")


def cmd_toudang(args: list):
    """查询投档线 /toudang [year] [college_id]"""
    year = args[0] if args else "2024"
    params = f"year={year}"
    for arg in args[1:]:
        params += f"&{arg}"
    data = api_get(f"/toudang-lines?{params}")
    if isinstance(data, list):
        print(f"{year}年投档线: {len(data)} 条")
        scored = [d for d in data if d.get("min_score")]
        scored.sort(key=lambda x: x["min_score"] or 0, reverse=True)
        for d in scored[:10]:
            college = api_get(f"/colleges/{d['college_id']}")
            name = college.get("name", f"#{d['college_id']}")
            print(f"  {name}: min={d['min_score']} max={d.get('max_score','')} [{d.get('category','')}]")
    else:
        print(f"错误: {data}")


def cmd_supplementary(args: list):
    """查询征集志愿 /supp [year]"""
    year = args[0] if args else "2024"
    params = f"year={year}"
    for arg in args[1:]:
        params += f"&{arg}"
    data = api_get(f"/supplementary?{params}")
    if isinstance(data, list):
        rounds = {}
        for d in data:
            r = d.get("round", 0)
            rounds.setdefault(r, []).append(d)
        print(f"{year}年征集志愿: {len(data)} 条, {len(rounds)} 轮")
        for r in sorted(rounds.keys()):
            print(f"  第{r}轮: {len(rounds[r])} 条")
    else:
        print(f"错误: {data}")


def cmd_simulate(args: list):
    """模拟录取 /sim [rank] [choice1_id] [choice2_id] ..."""
    if len(args) < 2:
        print("用法: /sim 位次 院校1ID 院校2ID ...")
        return
    rank = int(args[0])
    choices = [{"college_id": int(cid), "major_id": 1, "order": i+1}
               for i, cid in enumerate(args[1:])]
    data = api_post("/plans/simulate", {
        "user_id": "cli_user",
        "province_id": 1,
        "year": 2024,
        "user_rank": rank,
        "choices": choices,
    })
    if "error" in data:
        print(f"错误: {data['error']}")
        return
    print(f"\n模拟结果 (位次: {rank})")
    print(f"{'志愿':<4} {'院校ID':<8} {'结果':<6} {'概率':<8} {'策略':<4}")
    print("-" * 40)
    for s in data.get("simulation_results", []):
        status = "录取" if s.get("admitted") else "未录取"
        prob_pct = f"{s['probability']:.0%}"
        strategy = s.get("strategy_label", "")
        print(f"  {s['order']:<2} {s['college_id']:<8} {status:<6} {prob_pct:<8} {strategy:<4}")
    fi = data.get("final_admission")
    if fi:
        print(f"\n最终录取: 第{fi['order']}志愿 (概率 {fi['probability']:.0%})")
    analysis = data.get("analysis", {})
    dist = analysis.get("strategy_distribution", {})
    if dist:
        print(f"  冲:{dist.get('reach',0)}  稳:{dist.get('match',0)}  保:{dist.get('safety',0)}")
    admitted_strat = analysis.get("admitted_by_strategy", {})
    if admitted_strat:
        print(f"  录取分布: 冲:{admitted_strat.get('reach',0)} 稳:{admitted_strat.get('match',0)} 保:{admitted_strat.get('safety',0)}")


def cmd_validate(args: list):
    """验证志愿方案 /val 院校1ID 院校2ID ..."""
    if len(args) < 1:
        print("用法: /val 院校1ID 院校2ID ...")
        return
    choices = [{"college_id": int(c), "major_id": 1, "order": i+1}
               for i, c in enumerate(args)]
    data = api_post("/plans/validate", {
        "user_id": "cli_user",
        "province_id": 1,
        "year": 2024,
        "choices": choices,
    })
    if data.get("is_valid"):
        print("方案验证通过！")
    else:
        print("方案存在问题:")
        for e in data.get("errors", []):
            print(f"  [错误] {e}")
        for w in data.get("warnings", []):
            print(f"  [警告] {w}")


def cmd_strategy(args: list):
    """冲稳保推荐 /strategy [rank]"""
    if not args:
        print("用法: /strategy 位次 [top_n=10]")
        return
    rank = int(args[0])
    top_n = int(args[1]) if len(args) > 1 else 10
    data = api_post("/analysis/recommend", {
        "user_rank": rank,
        "province_id": 1,
        "year": 2024,
        "category": "理工",
        "top_n": top_n,
    })
    if "error" in data:
        print(f"错误: {data['error']}")
        return
    recs = data.get("recommendations", {})
    summary = data.get("summary", {})
    print(f"\n冲稳保推荐 (位次: {rank})")
    print(f"  {summary.get('reach_count',0)} 所可冲刺 | {summary.get('match_count',0)} 所可稳妥 | {summary.get('safety_count',0)} 所可保底\n")
    for label, color in [("reach", "冲"), ("match", "稳"), ("safety", "保")]:
        items = recs.get(label, [])
        if not items:
            continue
        print(f"  --- {color} ({len(items)}所) ---")
        for item in items:
            prob = f"{item['probability']:.0%}"
            print(f"    {item['college_name']} [{item.get('college_level','')}] 概率:{prob} 最低位次:{item.get('historical_min_rank','-')}")


def cmd_trends(args: list):
    """趋势分析 /trends [college_id]"""
    if not args:
        print("用法: /trends 院校ID")
        return
    cid = int(args[0])
    college = api_get(f"/colleges/{cid}")
    if "error" in college:
        print(college["error"])
        return
    data = api_get(f"/analysis/trends/{cid}")
    if "error" in data:
        print(f"错误: {data['error']}")
        return
    trends = data.get("toudang_trends", {})
    print(f"\n{data.get('college_name', college['name'])} 投档趋势分析")
    print(f"  总体趋势: {data.get('summary', '数据不足')}")
    rank_trend = trends.get("rank_trend", "")
    score_trend = trends.get("score_trend", "")
    if rank_trend:
        print(f"  位次趋势: {rank_trend}")
    if score_trend:
        print(f"  分数趋势: {score_trend}")
    score_range = trends.get("score_range", {})
    rank_range = trends.get("rank_range", {})
    if score_range:
        print(f"  分数范围: {score_range.get('min','-')} - {score_range.get('max','-')} (平均:{score_range.get('avg','-')})")
    if rank_range:
        print(f"  位次范围: {rank_range.get('min','-')} - {rank_range.get('max','-')} (平均:{rank_range.get('avg','-')})")
    score_chg = trends.get("score_change", {})
    if score_chg:
        print(f"  分数年均变化: {score_chg.get('average_delta',0):+.1f}")
    rank_chg = trends.get("rank_change", {})
    if rank_chg:
        print(f"  位次年均变化: {rank_chg.get('average_delta',0):+d}")
    vol_s = trends.get("score_volatility")
    vol_r = trends.get("rank_volatility")
    if vol_s is not None:
        print(f"  分数波动性: {vol_s}")
    if vol_r is not None:
        print(f"  位次波动性: {vol_r}")
    if trends.get("years"):
        print(f"  数据年份: {trends['years']}")


def cmd_prob(args: list):
    """录取概率 /prob [college_id] [rank]"""
    if len(args) < 2:
        print("用法: /prob 院校ID 位次")
        return
    cid, rank = int(args[0]), int(args[1])
    data = api_get(f"/analysis/probability?college_id={cid}&user_rank={rank}&year=2024")
    if "error" in data:
        print(f"错误: {data['error']}")
        return
    prob = f"{data['probability']:.0%}"
    strategy = data.get("strategy", "?")
    name = data.get("college_name", f"#{cid}")
    hist_rank = data.get("historical_min_rank", "-")
    print(f"  {name}: 录取概率 {prob} [{strategy}] 历史最低位次: {hist_rank}")


def cmd_rank_dist(args: list):
    """位次分布 /rankdist [year]"""
    year = args[0] if args else "2024"
    data = api_get(f"/predictions/1/{year}/rank-analysis?category=理工")
    if "error" in data:
        print(f"错误: {data['error']}")
        return
    analysis = data.get("analysis", [])
    print(f"\n{year}年云南省理工类投档线位次分布:")
    print(f"{'位次区间':<20} {'院校数':<10} {'占比':<8}")
    print("-" * 40)
    for a in analysis:
        bar = "█" * max(1, int((a.get("colleges_count", 0) / max(1, analysis[0].get("colleges_count", 1))) * 20))
        print(f"  {a.get('rank_range',''):<18} {a.get('colleges_count',0):<10} {a.get('percentage',0):<7}% {bar}")


def cmd_help(args=None):
    print("""
高考志愿填报助手 CLI v2.0

命令:
  /colleges [名称] [level=985]   — 查询院校
  /toudang [year] [参数]         — 查询投档线
  /supp [year] [参数]             — 查询征集志愿
  /sim 位次 院校ID1 院校ID2 ...   — 模拟录取（含概率分析）
  /val 院校ID1 院校ID2 ...        — 验证志愿方案
  /strategy 位次 [top_n]         — 冲稳保推荐
  /trends 院校ID                  — 院校投档线趋势分析
  /prob 院校ID 位次              — 查询录取概率
  /rankdist [year]               — 位次分布统计
  /help                          — 显示帮助
  /exit                          — 退出

示例:
  /sim 15000 1 5 10              → 位次15000模拟3个志愿
  /strategy 15000                → 为位次15000推荐冲稳保方案
  /trends 1                      → 查看院校1的历年趋势
  /prob 1 15000                  → 查询院校1在位次15000的录取概率
  /rankdist 2024                 → 查看2024年位次分布
""")


def main():
    print("高考志愿填报助手 CLI v2.0 (输入 /help 查看帮助)")
    print(f"API: {API}")
    if args := sys.argv[1:]:
        cmd = args[0]
        if cmd in CMD_MAP:
            CMD_MAP[cmd](args[1:])
        else:
            cmd_help()
        return

    try:
        import readline
    except ImportError:
        pass
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line == "/exit":
            break
        parts = line.split()
        cmd = parts[0]
        if cmd in CMD_MAP:
            CMD_MAP[cmd](parts[1:])
        else:
            print(f"未知命令: {cmd} (输入 /help 查看帮助)")


CMD_MAP = {
    "/help": cmd_help,
    "/colleges": cmd_colleges,
    "/toudang": cmd_toudang,
    "/supp": cmd_supplementary,
    "/sim": cmd_simulate,
    "/val": cmd_validate,
    "/strategy": cmd_strategy,
    "/trends": cmd_trends,
    "/prob": cmd_prob,
    "/rankdist": cmd_rank_dist,
}

if __name__ == "__main__":
    main()
