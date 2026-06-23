"""检查 dashboard.html 完整性"""
with open("frontend/dashboard.html", "r", encoding="utf-8") as f:
    content = f.read()

checks = [
    ("page-simulate", "模拟录取页"),
    ("page-probability", "录取概率页"),
    ("page-bargain", "捡漏分析页"),
    ("page-majors", "专业目录页"),
    ("page-maintenance", "数据维护页"),
    ("page-learning", "自适应学习页"),
    ("loadLearningPage", "学习页JS函数"),
    ("leAccuracyTable", "精度表格"),
    ("showAccuracyDetail", "精度明细弹窗"),
    ("closeAccuracyDetail", "关闭精度明细"),
    ("accuracyDetailOverlay", "精度明细弹窗HTML"),
    ("<script>", "JavaScript区块"),
    ("chartInstances", "Chart.js"),
    ("apiPost", "API请求函数"),
    ("multiYearModal", "多年对比弹窗"),
]

for name, label in checks:
    status = "OK" if name in content else "MISS"
    print(f"  [{status}] {label}")

print(f"\n文件大小: {len(content)} 字符, {len(content.splitlines())} 行")
