# AGENTS.md — college_admission_system

**49/49 tests pass** (2025-06-13: P0-P2 optimizations — cache, reclassify, CI, backtest, bias batch, log cleanup, factor attribution).

---

## Quick Start (新机器)

```bash
# 1. 复制项目到新机器后，进入目录
cd college_admission_system

# 2. Python 3.11+，安装依赖
pip install -r requirements.txt

# 3. 可选：虚拟环境（pmdarima 相关功能需要）
python -m venv venv
.\venv\Scripts\activate    # Windows
pip install -r requirements.txt

# 4. 启动服务
python start_server.py     # → http://localhost:8089

# 5. 验证：运行测试
python -m pytest tests/ -v # → 49 passed
```

**环境要求**:
- Python >= 3.11
- SQLite（内置，无需安装）
- 浏览器（访问前端，推荐 Chrome/Edge）

---

## Commands

```bash
python start_server.py                          # uvicorn 127.0.0.1:8089, serves frontend at /
python -m pytest tests/ -v                      # 49 tests via TestClient, no server needed
python scripts/crawl_score_segments.py          # refresh 2023-2025 一分一段 from web
python scripts/fill_score_segments.py           # interpolate gaps, recompute cumulative
python -m pytest tests/test_rules.py -v                           # single file
python -m pytest tests/test_subject_matcher.py -v                 # subject matching tests
python -m pytest tests/test_analysis.py::test_probability -v      # single test
python scripts/data/seed_subjects.py            # seed subject_requirements for all majors+plans
python frontend/cli.py                          # interactive CLI (needs running API)
```

---

## Project Structure

```
college_admission_system/
├── backend/
│   ├── api/                  # FastAPI 路由
│   │   ├── main.py                # ~1845 lines, 30+ routes, single-file app
│   │   └── data_maintenance.py    # /api/data CRUD + upload/crawl
│   ├── models/
│   │   ├── schemas.py             # SQLAlchemy ORM, 17+ tables
│   │   └── pydantic_models.py     # Pydantic request/response models
│   ├── core/
│   │   ├── helpers.py             # CATEGORY_GROUPS, match_cat(), norm_cat(), batch_query()
│   │   ├── subject_matcher.py     # 3+1+2 选科匹配引擎
│   │   └── probability.py         # 录取概率计算（sigmoid CDF）
│   ├── analysis/
│   │   └── engine.py              # 冲稳保策略、捡漏、停复招检测 (~550 lines)
│   └── learning/
│       ├── predictor/             # 预测引擎
│       │   ├── core.py                  # RatioPredictor（主预测器）
│       │   ├── attribution.py           # BiasAttributor（偏置纠正器）
│       │   ├── features.py              # FeatureExtractor（特征提取）
│       │   └── cutoff_predictor.py      # CutoffPredictor（兼容包装器）
│       ├── hooks.py                # 自适应反馈（导入数据后触发）
│       ├── auto_update.py          # 启动时自动更新（种子数据、反馈）
│       └── learning_config.json    # ARIMA 配置（预留，未启用）
│   └── learning_module/
│       └── config.py               # LearningConfig 开关（ENABLED/PREDICTION_ENABLED 等）
├── frontend/
│   └── dashboard.html            # ~4750 lines SPA, Chart.js via CDN, no build step
├── scripts/
│   ├── data/                     # 数据导入/种子脚本
│   ├── mock/                     # 模拟数据（安全，不删真实数据）
│   ├── audit/                    # 数据验证和审计
│   ├── evaluate/                 # 模型评估（MAE/MAPE）
│   └── legacy/                   # 已归档历史脚本（参考用，勿运行）
├── data/
│   └── admission.db              # SQLite 数据库，已入库
├── tests/                        # 49 个 pytest 测试
│   ├── test_api.py               # API endpoint 测试
│   ├── test_analysis.py          # 引擎逻辑测试（16 个）
│   ├── test_rules.py             # 模拟录取规则测试
│   ├── test_subject_matcher.py   # 选科匹配测试（10 个）
│   └── test_ratio_predictor_arima.py  # ARIMA 预留测试
├── start_server.py               # uvicorn 启动入口
├── requirements.txt              # 依赖清单
└── AGENTS.md                     # ← 本文档
```

---

## Architecture

| Layer | Key File(s) | Notes |
|-------|-------------|-------|
| **FastAPI app** | `backend/api/main.py` | ~1845 lines, 30+ routes. Single file. Serves frontend at `/` via FileResponse |
| **Data maintenance** | `backend/api/data_maintenance.py` | APIRouter `/api/data`, CRUD + upload/crawl |
| **Learning engine** | `backend/learning/` (7 modules) + `backend/learning_module/router.py` | Toggled via `LearningConfig.ENABLED` |
| **Frontend** | `frontend/dashboard.html` | ~4750 lines, plain HTML/JS SPA, Chart.js via CDN, no build step |
| **Database** | `data/admission.db` | SQLite, checked in, 17+ tables |
| **ORM** | `backend/models/schemas.py` | `SessionLocal` module-level singleton, **not** DI. `get_db()` defined but unused. |
| **Subject matching** | `backend/core/subject_matcher.py` | `resolve_requirements(ep_req, major_req)` + `match_subjects(req, user_subs)`. Supports required/any_of/none. |
| **Shared helpers** | `backend/core/helpers.py` | `CATEGORY_GROUPS`/`match_cat()`/`norm_cat()`/`batch_query()`/`batch_query_map()`. Deduplicates 3 inline copies. |
| **Probability** | `backend/core/probability.py` | Sigmoid CDF + hybrid z-score probability calculation |

### Key Patterns

- **Session**: most endpoints do `db = SessionLocal()` + `try/finally: db.close()`. Collect ORM data before closing — accessing after close fails.
- **No migrations**: schema changes need manual `ALTER TABLE`. `Base.metadata.create_all()` creates tables but NOT indexes on existing tables.
- **Source documents**: `backend/core/constants.py:SOURCE_DOC_ROOT` controls search root (env var `SOURCE_DOC_ROOT` overrides, default=`PROJECT_ROOT`). `resolve_source_file()` maps `source_url` tags like `日报_xxx` → PDF/PNG files. Set `set SOURCE_DOC_ROOT=E:\高考数据收集` on machines with source PDFs.
- **No CI/CD**, no `.env`, no git repo, no `opencode.json`, no TypeScript/build tooling.

### Toggles

`backend/learning_module/config.py`:
- `ENABLED` — 学习引擎总开关
- `PREDICTION_ENABLED` — 预测开关
- `ANOMALY_DETECTION` — 异常检测
- `AUTO_UPDATE_ON_STARTUP` — 启动时自动更新

Set `False` to safely disable. **ScoreRankModel cache** invalidates when `score_rank_segments` max id changes (post-import hook).

---

## Database

SQLite 数据库 `data/admission.db`，17+ 张表。均为 `Base.metadata.create_all()` 自动创建。

| 表名 | 用途 | 关键列 |
|------|------|--------|
| `colleges` | 院校主表 | name, level, location, nature |
| `majors` | 专业主表 | name, code, subject_requirements(JSON) |
| `batches` | 批次（一本/二本/本科批B段等） | name, category |
| `toudang_lines` | 投档线历史数据 | college_id, year, min_rank, min_score, enrollment_count, source_url |
| `enrollment_plans` | 招生计划 | college_id, major_id, year, planned_count, subject_requirements(JSON), source_type |
| `supplementary_recruitments` | 征集志愿 | college_id, year, vacancy_count, source_url |
| `major_score_lines` | 专业录取分数线 | college_id, major_id, year, min_score, min_rank, max_rank |
| `prediction_log` | 预测日志（~411k rows） | college_id, target_year, predicted_rank, actual_rank, factors(JSON), confidence |
| `bias_state` | 偏置状态持久化 | college_id, category, state(JSON blob) |
| `provenance_log` | 数据操作审计日志 | table_name, row_id, action, field_changes(JSON) |
| `score_rank_segments` | 一分一段表 | year, category, score, rank, cumulative |
| `app_config` | 应用配置（4 key） | config_key, config_value(JSON), config_label |
| `provinces` | 省份 | name, code, policy_doc(JSON) |
| `batch_qualified_counts` | 批次上线人数 | year, batch_id, category, count |

### Data Rules

- **Real data**: `toudang_lines` (2023-2024, `source_url` starts with `日报_`), `supplementary_recruitments` (2023-2025, `source_url` starts with `征集_`), `enrollment_plans` (2023-2024, `source_type='computed'`), `score_rank_segments` (2023-2025, all web-crawled from dakao100/dxsbb/xuexili)
- **Mock data**: everything with `source_url='模拟数据'`. Prefer real over mock.
- **NEVER run** `scripts/legacy/regenerate_mock_data.py` — it deletes ALL data in 4 tables (has safety guard but still dangerous).
- `EnrollmentPlan` uses `Major(code='AGGREGATE')` for college-level plans. `planned_count = SUM(toudang_lines.enrollment_count) + SUM(supplementary.vacancy_count)` grouped by `(year, college_id, batch_id, student_category)`.
- 2025 onward: 一本+二本 merged into 本科批B段. Year-aware logic in `main.py` batch mapping.
- **AppConfig**: 4 keys — `remote_locations`, `cold_hot_majors`, `expansion_majors`, `new_majors`. JSON arrays edited via tag-chip UI. Backend loads via `_load_config_set()` with 30s module-level cache; falls back to hardcoded defaults. No restart needed after save.

---

## Prediction Engine (Adaptive Learning)

Path: `backend/learning/predictor/`

| Component | File | Role |
|-----------|------|------|
| `RatioPredictor` | `core.py` | Main predictor — year-over-year ratio with multi-factor adjustments, rolling backtest correction. Also supports ARIMA via `learning_config.json` |
| `BiasAttributor` | `attribution.py` | Per-college per-factor bias tracking with confidence-weighted learning rate + regime change detection |
| `FeatureExtractor` | `features.py` | Extracts ranks, enrollment plans, batch qualified counts from DB |
| `CutoffPredictor` | `cutoff_predictor.py` | Backward-compat wrapper, singleton pattern for `get_predictor()` / `get_bias_corrector()` |

**Feedback loop** (Phase 1):
1. `predict()` creates `PredictionLog` entry with factors/confidence
2. Real data imported → `_run_adaptive_feedback` (hooks.py) fills `actual_rank`, triggers `BiasAttributor.update()`
3. No PredictionLog exists for (college, year, category) → auto-creates one using prior year as prediction
4. Bias state saved to `bias_state` table after each update

**Confidence-weighted learning** (Phase 2):
- `BiasAttributor._compute_confidence()` uses CV of error history: CV<0.3→high(β×0.5), CV<0.6→mid(β×1.0), else→low(β×1.8)
- Regime change: `|error| > 2×std(history)` → reset bias, boost learning rate 2× for 3 updates

**Rolling backtest** (Phase 3):
- Tests every year after the first 2 against older data
- Recency weighting: `1/(current_year - test_year)^2`
- Dampening: correction × `max(0.3, 1.0 - CV×0.5)`

**PredictionLog columns**: `id`, `college_id`, `major_id`, `target_year`, `category`, `predicted_rank`, `predicted_score`, `actual_rank`, `actual_score`, `k_value`, `t_value` (legacy), `bias_correction`, `factors` (JSON), `confidence` (high/mid/low), `err_rank`, `err_score_rate`, `created_at`, `feedback_at`

**BiasState table**: `bias_state` — per (college_id, category) JSON blob; loaded at startup, updated after each feedback. Prevents cold-start bias loss.

---

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Serve frontend dashboard.html |
| GET | `/colleges` | Paginated college list (name/level/location filter) |
| GET | `/toudang-lines` | Historical cutoff data with rank conversion |
| GET | `/enrollment-plans` | Enrollment plans (multi-filter) |
| GET | `/supplementary` | Supplementary recruitment data |
| GET | `/convert` | Score↔rank via 一分一段表 |
| GET | `/analysis/probability` | Admission probability per college |
| GET | `/analysis/trends/{college_id}` | College enrollment trends |
| GET | `/analysis/trends/{college_id}/plans` | Per-category enrollment plan breakdown |
| GET | `/analysis/bargain` | Paginated bargain analysis (page/size) |
| POST | `/analysis/recommend` | 冲稳保 strategy (years, user_rank, filters, reach_ratio/safety_ratio, offsets) |
| POST | `/plans/simulate` | 模拟录取 simulation |
| GET | `/predictions/{id}/cutoff` | CutoffPredictor dual-category prediction |
| GET | `/predictions/cutoff-batch` | Paginated batch predictions |
| GET | `/learning/score-rank` | Score↔rank via ScoreRankModel (more precise than `/convert`) |
| GET/POST/PUT/DELETE | `/api/data/{table}[/{id}]` | Generic CRUD for all TABLE_INFO tables |
| GET | `/api/data/provenance` | Data lineage log |
| GET | `/api/data/provenance/{id}` | Provenance detail with field changes diff |

---

## Frontend

`frontend/dashboard.html` — Single-Page Application (~4750 lines).

### Page Structure

| Nav | Page ID | Content |
|-----|---------|---------|
| 院校查询 | `page-colleges` | College list, detail, major scores |
| 投档线 | `page-toudang` | Historical cutoff data table |
| 招生计划 | `page-plans` | Enrollment plan data |
| 一分一段 | `page-rank` | Score-rank segment table |
| 冲稳保 | `page-strategy` | 冲稳保 recommendation + 换一批 |
| 模拟录取 | `page-simulation` | Plan simulation |
| 捡漏分析 | `page-bargain` | Bargain picks + 捡漏分析配置 |
| 数据分析 | `page-analysis` | Trends, distribution charts |
| 预测准确性 | `page-accuracy` | Prediction accuracy evaluation |
| 数据维护 | `page-maintenance` | Browse/edit/import/crawl provenance |
| 数据溯源 | `page-provenance` | Data lineage log + detail modal |

### Key Patterns

- `.page{display:none}` + `.page.active{display:block}` — nav handler sets inline `style.display`
- `#strategyResults` must be inside `#page-strategy`
- Nav z-index=1001 > overlay z-index=1000. Do NOT add `pointer-events:none` to overlays.
- Paginated endpoints return `{total, page, size, rows}`; non-paginated return bare arrays.
- `_lastStrategyData` caches last strategy response for CSV/doc export + 换一批 offset tracking.
- Subject filter checkbox uses client-side filtering (no re-fetch), but calls `doStrategyAnalyze()` to reset offsets.

---

## Feature Status

| 功能 | 状态 | 位置 |
|------|------|------|
| 院校查询/详情 | ✅ 完成 | `/colleges`, `page-colleges` |
| 投档线数据展示 | ✅ 完成 | `/toudang-lines`, `page-toudang` |
| 招生计划浏览 | ✅ 完成 | `/enrollment-plans`, `page-plans` |
| 一分一段表查询与转换 | ✅ 完成 | `/convert`, `page-rank` |
| 冲稳保推荐 | ✅ 完成 | `POST /analysis/recommend` → `engine.py` |
| 冲稳保——换一批（独立翻页） | ✅ 完成 | `shiftStrategy()`, offset_reach/match/safety |
| 冲稳保——位次范围百分比筛选 | ✅ 完成 | `reach_ratio`/`safety_ratio` + 预过滤 + classify_strategy |
| 冲稳保——选科匹配过滤 | ✅ 完成 | `subject_matcher.py`, 3+1+2 互斥逻辑 |
| 捡漏分析 | ✅ 完成 | `GET /analysis/bargain`（分页） |
| 捡漏分析——可编辑配置 | ✅ 完成 | `app_config` + tag-chip editor UI |
| 模拟录取 | ✅ 完成 | `POST /plans/simulate` |
| 停复招检测 | ✅ 完成 | `engine.py` `detect_alternation()` |
| 录取概率计算 | ✅ 完成 | `probability.py` (sigmoid CDF + hybrid z-score) |
| 趋势分析（院校/专业） | ✅ 完成 | `/analysis/trends/{college_id}` |
| 数据维护 CRUD | ✅ 完成 | `/api/data/{table}[/{id}]` |
| 数据维护——subject_requirements 编辑器 | ✅ 完成 | JSON widget in manual entry |
| 数据溯源 | ✅ 完成 | `/api/data/provenance` + detail modal |
| OCR 导入（图片 PDF） | ✅ 完成 | `scripts/data/import_swfu_202*.py` |
| 一分一段爬虫 | ✅ 完成 | `crawl_score_segments.py`（dakao100/dxsbb/xuexili） |
| 一分一段插值补全 | ✅ 完成 | `fill_score_segments.py` |
| 预测引擎——基础预测 | ✅ 完成 | `RatioPredictor.predict()` |
| 预测引擎——偏置纠正 | ✅ 完成 | `BiasAttributor` (Phases 1-4) |
| 预测引擎——自适应反馈 | ✅ 完成 | `hooks.py`, `auto_update.py` |
| 预测引擎——专业级预测 | ✅ 完成 | `predict_major()` college-anchored |
| ARIMA 增强预测 | 🔄 预留（代码岛） | `_fit_arima`/`_predict_arima` in core.py, 未接入主流程 |
| 科类感知的选科种子 | ✅ 完成 | `seed_subjects.py` (3+1+2 / 3+3) |
| 预过滤优化（性能） | ✅ 完成 | Pre-filter college_list with expanded rank range |
| 批量写 PredictionLog | ✅ 完成 | `_batch_buffer`/`_flush_logs()` in core.py |

---

## Gotchas

- **ConnectionResetError on Windows**: 启动服务器后日志出现 `ConnectionResetError: [WinError 10054]` — 这是 asyncio proactor 的良性问题。客户端断开时 IOCP 回调尝试关闭已关闭的 socket。可忽略，或添加 `asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())` 消除。
- **IQR implementation**: unified in `helpers.py:compute_iqr()` — exclusive Tukey hinges (median excluded for odd n). All callers (`bias_corrector.py`, `attribution.py`, `anomaly_detector.py`) import from the same function. Difference: `bias_corrector.py`/`attribution.py` use `multiplier=3.0`, `anomaly_detector.py` uses `1.5`.
- **prediction_log**: ~482k rows, ~30MB disk. Cleaned on startup via `cleanup_prediction_log()` (deletes >365 days old, caps at 50 per group). BiasCorrector loads from `bias_state` table (faster), falls back to PredictionLog replay.
- **Prediction cache**: `RatioPredictor` has 5-min TTLCache (`_predict_cache`) keyed by `(college_id, target_year, category)`. Cleared on data import via `hooks._invalidate_prediction_cache`. Ensures "换一批" pagination is near-instant.
- **Bias write optimization**: `BiasAttributor.save_state_to_db(dirty_only=True)` only persists changed keys. Feedback loops call it once per batch, not per-row.
- **Edit password**: env var `EDIT_PASSWORD` (default `admin123`). Token-based auth (1h window, hour + prev hour).
- **Batch name encoding**: Chinese names stored correctly in DB but display garbled in PowerShell terminal (cosmetic).
- **Location filtering**: uses hardcoded `PROVINCE_CITIES` dict (province→city list); unmatched strings queried as city names via LIKE.
- **Lifespan startup**: runs `auto_update.run_all()` in a daemon thread (failures silently swallowed).
- **`app-config` filtered from manual entry** dropdown in frontend (`initMaintenance` skips it — edited via dedicated tag UI instead).
- **N+1 fix in recommend loop**: ToudangLine records for recommendations now batch-queried once before the loop, assigned via dict lookup. No more per-college queries.
- **Bargain endpoint paginated**: `/analysis/bargain` accepts `page`/`size` params, returns `total_colleges`.
- **选科匹配 3+1+2**: `EnrollmentPlan.subject_requirements` JSON 列（标准化格式 `{"type":"required"|"any_of"|"none", "subjects":["物理",...]}`），匹配链 `EnrollmentPlan → Major → none`。`Major.subject_requirements` 保留为兜底。匹配逻辑在 `backend/core/subject_matcher.py` (`resolve_requirements` + `match_subjects`)。
- **科类感知的选科种子**：`scripts/data/seed_subjects.py` 根据 `Province.policy_doc.gaokao_mode`（默认 "3+1+2"）调整。3+1+2 下 `历史`/`历史学` 科类自动过滤物理要求；`理工`保持原样；`艺术`/`体育`/未知科类降级为 none。3+3 模式不做首选科目约束。
- **EnrollmentPlan.subject_requirements 覆盖 6889 行**：多数 `{"type":"none"}`（AGGREGATE 院校级计划或非 STEM 专业），7 行含具体要求。新增导入脚本应利用此列写入实际选科要求。
- **ARIMA 代码岛**: `_fit_arima`/`_predict_arima`/`compare_recent_mse` 在 `core.py` 中但未被 `predict()` 或 `predict_all()` 调用。`learning_config.json` 的 `use_arima=true` 无实际效果。需积累 10+ 年数据后启用。

---

## Route Ordering Sensitivity

In `data_maintenance.py`, these routes **must** be defined before generic `/{table}`:
- `POST /verify-edit-password`, `POST /check-edit-token`
- `POST /upload`, `POST /import`
- `POST /crawler/run-advanced`
- `GET /provenance`

Generic `/{table}` and `/{table}/{row_id}` routes will swallow anything after them.

---

## Tool Scripts

All utility scripts under `scripts/`:

```
scripts/
├── data/          — import, seed, update scripts
├── mock/          — mock data generation/cleanup (safe, no DELETEs on real data)
├── audit/         — data verification and auditing
├── evaluate/      — model evaluation (MAE/MAPE)
└── legacy/        — archived historical scripts (reference only)
```

| Script | Purpose |
|--------|---------|
| `crawl_score_segments.py` | Crawl 2023-2025 一分一段 from dakao100/dxsbb/xuexili |
| `fill_score_segments.py` | Interpolate missing score gap records, recompute cumulative from top. Run after crawl. |
| `refresh_toudang_ranks.py` | One-time: recalc stored `min_rank` from ScoreRankSegment table |
| `scripts/data/seed_subjects.py` | Seed subject_requirements for all majors + plans |
| `scripts/data/import_swfu_2025.py` | Import SWFU 2025 data from XLSX |
| `scripts/data/import_swfu_2024.py` | Import SWFU 2024 data via OCR (paddleocr) |
| `scripts/data/import_swfu_2023.py` | Import SWFU 2023 data via OCR (paddleocr) |
| `scripts/data/import_kust_2025.py` | Import KUST 2025 data from PDF |
