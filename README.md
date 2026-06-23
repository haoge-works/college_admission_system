# 云南省高考志愿填报系统 — 数据可视化平台

基于 FastAPI + SQLite + 纯前端 HTML SPA 的高考志愿填报辅助分析系统，整合云南省历年录取数据（投档线、征集志愿、招生计划、一分一段表），提供院校查询、冲稳保推荐、录取模拟、趋势分析等功能。

## 快速开始

```bash
pip install -r requirements.txt
python start_server.py        # 服务运行在 http://localhost:8089
```

打开 `http://localhost:8089/dashboard` 访问前端面板。

## 数据说明

| 数据类型 | 年份 | 来源 | 标注 |
|---------|------|------|------|
| 投档线（最低/最高分） | 2023-2024 | 云南省招生考试院日报 CSV | `source_url=日报_...` |
| 征集志愿计划 | 2023-2024-2025 | 征集志愿 PDF | `source_url=征集_...` |
| 招生计划 | 2023-2024 | 由投档线+征集汇总计算 | `source_url=日报_汇总_2023_2024` |
| 一分一段表 | 2023-2024-2025 | 官方发布 | 存储在 `score_rank_segments` 表 |
| 院校/专业 | — | CSV 导入 + 补充整理 | 1100 所院校、749 个专业 |
| 其余数据 | — | 系统生成（标注模拟数据） | `source_url=模拟数据` |

**说明：** 2025 年起云南省合并一本二本为"本科批B段"。查询 2025+ 数据时将匹配 `本科批B段` 批次，查询 2023-2024 数据时将匹配 `一本`、`二本` 批次。

## 主要功能

- **院校查询** — 按名称/层次/地域搜索 1100 所院校
- **投档线** — 历年各院校各批次最低/最高录取分和位次
- **征集志愿** — 各轮征集缺额计划，附带原始 PDF 文档链接
- **招生计划** — 各院校各批次各专业计划招生人数
- **冲稳保推荐** — 输入位次/分数，自动推荐冲刺/稳妥/保底院校并计算录取概率
- **录取模拟** — 给定志愿方案，模拟录取结果
- **录取概率** — 查询特定院校的录取概率
- **位次分析** — 结合一分一段表的位次分布和分数转换
- **趋势分析** — 院校最低位次/分数跨年趋势
- **专业目录** — 按学科门类分类的完整专业目录

## 前端

纯 HTML/JS SPA，单文件 `frontend/dashboard.html`（约 3770 行），Chart.js 通过 CDN 加载，无需构建工具即可运行。

## 运行测试

```bash
# 单元测试 + API 测试（37 项，无需启动服务）
python -m pytest tests/ -v

# 集成测试（需先启动服务）
python test_maintenance.py
```

已知：36/37 项通过。`test_recommend_strategy` 因测试数据与算法逻辑不匹配始终失败，属遗留问题。

## 项目结构

```
college_admission_system/
├── backend/
│   ├── api/
│   │   ├── main.py                # FastAPI 应用主文件（30+ 路由，~1450 行）
│   │   └── data_maintenance.py    # 数据维护 CRUD API（~920 行）
│   ├── models/
│   │   ├── schemas.py             # SQLAlchemy ORM 模型（13 表 + 15 个自定义索引）
│   │   └── pydantic_models.py     # Pydantic 请求/响应模型
│   ├── core/rules.py              # 录取规则引擎（验证/模拟）
│   ├── analysis/engine.py         # 核心分析算法（趋势/概率/策略/捡漏）
│   ├── crawler/                   # 数据采集模块（PDF 解析 + 爬虫注册）
│   └── utils/                     # 工具脚本（数据导入/种子数据）
├── frontend/
│   ├── dashboard.html             # 前端 SPA（13 个页面模块，~3770 行）
│   └── skill/                     # opencode Skill 定义（AI 助手集成）
├── data/
│   ├── admission.db               # SQLite 数据库
│   ├── daily_reports/             # CSV 提取的录取日报
│   └── uploads/                   # 上传文件临时目录
├── tests/                         # 37 项自动化测试
├── start_server.py                # 服务入口
└── requirements.txt               # 依赖清单
```

## 依赖

12 个依赖项，通过 `pip install -r requirements.txt` 安装。详见 `requirements.txt`。
