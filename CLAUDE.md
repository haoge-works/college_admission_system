# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# 启动 API 服务 (uvicorn 127.0.0.1:8089)
python start_server.py

# 运行全部测试 (TestClient, 无需启动服务器) — 36/37 通过
python -m pytest tests/ -v

# 运行单个测试文件
python -m pytest tests/test_rules.py -v

# 运行单个测试函数
python -m pytest tests/test_analysis.py::test_probability_better_rank -v

# 交互式 CLI (需 API 运行中)
python frontend/cli.py

# 安装依赖 (使用清华镜像)
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## Architecture

**FastAPI 单体后端 + 纯前端 SPA + Claude Skill 插件。** 数据集中在云南省，2025年起合并一本二本为"本科批B段"。

### 后端分层

| 层 | 关键文件 | 职责 |
|---|---|---|
| API 路由 | `backend/api/main.py` (~1450行) | FastAPI 应用，30+ 端点，session 管理用 `SessionLocal()`+手动 `db.close()` |
| 数据维护 | `backend/api/data_maintenance.py` (~920行) | 通用 CRUD、文件上传解析、爬虫管理、DataProvenance |
| ORM 模型 | `backend/models/schemas.py` | 13 个 SQLAlchemy 模型，绑定 SQLite，自动建表 |
| 请求模型 | `backend/models/pydantic_models.py` | Pydantic 请求/响应结构 |
| 分析引擎 | `backend/analysis/engine.py` | 趋势分类、概率计算 (`_classify_trend`, `analyze_trends`, `analyze_college_full`, `analyze_bargain_picks`, `analyze_rank_distribution`) |
| 概率模型 | `backend/core/probability.py` | 核心概率计算：z-score + 标准正态 CDF，位次比值线性模型，置信区间 |
| 录取规则 | `backend/core/rules.py` | `AdmissionEngine` — 志愿验证 (`validate_plan`)、模拟录取 (`simulate`，含选科匹配) |
| 爬虫 | `backend/crawler/` | 注册中心+策略模式，`registry.py` 管理 5 个数据源优先级 |

### 学习/预测模块（两个模块共存的演进历史）

| 模块 | 文件 | 职责 |
|---|---|---|
| learning | `backend/learning/` | 较新的模块：`RatioPredictor` (逐年比值预测)、`AdaptiveProbability`、`ScoreRankModel` (一分一段表建模)、`BiasCorrector` (偏差修正、因子归因) |
| learning_module | `backend/learning_module/` | 较旧的模块：`router.py` 提供 `/learning/anomalies` 和 `/predictions/{id}/cutoff` 端点 |

### 核心算法 (probability.py)

- `compute_admission_probability(rank, historical_ranks)` — 多位次→概率，z-score ± CDF
- `compute_predicted_probability(rank, predicted_rank, ...)` — 单预测位次→概率，线性比值模型或 sigmoid

### 数据溯源

`data_provenance` 表记录每条数据的来源（table_name+row_id+action+source_type+field_changes 的 JSON）。爬虫和导入操作生成 source_hash 用于批次追踪。数据库无迁移机制，通过 `_ensure_provenance_columns()` 模式手动 ALTER TABLE 安全添加列。

### 前端

`frontend/dashboard.html` (~3770行) — 单页应用，13 个功能页面（院校库、专业库、招生计划、投档线、专业分、征集志愿、位次分析、趋势分析、冲稳保推荐、捡漏分析、志愿模拟、选科匹配），Chart.js via CDN，无构建工具。

### Skill 插件

`frontend/skill/` — Claude Code Skill 定义，通过 `college_admission.md` system prompt + `skill_definition.py`（含 API 状态检测、数据统计），依赖后端 API 运行。

## API 端点 — 关键路径

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/analysis/recommend` | 冲稳保策略推荐 — 选科匹配、城市过滤、批次匹配、概率计算，核心端点 |
| POST | `/plans/simulate` | 录取模拟 — 用真实投档线 + 位次概率 + 选科匹配，返回逐志愿录取结果 |
| GET | `/analysis/trends/{college_id}` | 院校趋势分析 — 投档线位次/分数跨年趋势、招生计划趋势 |
| GET | `/analysis/probability` | 查询特定院校录取概率 |
| GET | `/analysis/bargain` | 捡漏分析 |
| GET | `/convert` | 分数↔位次转换（基于一分一段表插值）|
| GET/POST/PUT/DELETE | `/api/data/{table}` | 通用 CRUD — 路由顺序敏感，特定路由先于 `/{table}/{row_id}` |

## 注意事项

- **分页端点** 返回 `{total, page, size, rows}`，非分页返回裸数组
- **Session 管理**: `get_db()` 已定义但未使用；大多数端点直接 `SessionLocal()` + `try/finally` + `db.close()`
- 不要 `db.close()` 后访问 ORM 对象，需提前收集数据
- **路由顺序敏感**: data_maintenance.py 中通用 `/{table}/{row_id}` 路由必须在 `/schema/{table}`、`/crawler/logs` 之后定义
- **location 过滤**: 通过 `PROVINCE_CITIES` 字典（省→市列表）解析，未匹配则作城市名直接 LIKE 查询
- **编辑密码**: 环境变量 `EDIT_PASSWORD`（默认 `admin123`），验证后获取 1h token
- **源文档解析**: `resolve_source_file()` 将 source_url tag 解析为 `SOURCE_DOC_ROOT`（`backend/core/constants.py`，可被环境变量 `SOURCE_DOC_ROOT` 覆盖）下的实际 PDF/PNG 文件
- **已知问题**: `test_recommend_strategy` 因测试数据与算法逻辑不匹配始终失败，属遗留问题
- **选科匹配**: 存储在 `Major.subject_requirements` 的 JSON 字段，格式 `{"required": ["物理", "化学"]}`
- **无迁移机制**: schema 变更需自行 ALTER TABLE
