# 工具脚本索引

使用前先在此查找，有现成的直接用，没有再新增或修改。

## data/ — 数据导入与基础数据

| 脚本 | 用途 | 用法例 |
|------|------|--------|
| `seed_base.py` | 插入省份和批次基础数据 | `python scripts/data/seed_base.py` |
| `seed_subjects.py` | 选科要求种子数据 | `python scripts/data/seed_subjects.py` |
| `import_toudang.py` | 投档线 CSV 文件导入 | `python scripts/data/import_toudang.py <file.csv>` |
| `import_supplementary.py` | 征集志愿 PDF 解析导入 | `python scripts/data/import_supplementary.py <file.pdf>` |
| `batch_import.py` | 批量处理报告数据 | `python scripts/data/batch_import.py` |
| `import_2024.py` | 提取并导入所有 2024 年日报 | `python scripts/data/import_2024.py` |
| `update_majors.py` | 更新专业目录（2026 版） | `python scripts/data/update_majors.py` |
| `parse_ranking.py` | 解析院校排名数据 | `python scripts/data/parse_ranking.py` |
| `parse_ranking_v2.py` | 解析院校排名数据 v2 | `python scripts/data/parse_ranking_v2.py` |
| `extract_daily_report.py` | 提取日常报告 | `python scripts/data/extract_daily_report.py` |
| `import_swfu_2025.py` | 导入西南林业大学 2025 专业录取分数 | `python scripts/data/import_swfu_2025.py` |
| `import_kust_2025.py` | 导入昆明理工大学 2025 专业录取分数（两个 PDF） | `python scripts/data/import_kust_2025.py` |

## mock/ — 模拟数据生成与清理

| 脚本 | 用途 | 用法例 |
|------|------|--------|
| `generate_learning_mock.py` | 生成学习引擎验证用模拟数据（仅 INSERT，不删除真实数据） | `python scripts/mock/generate_learning_mock.py` |
| `generate_learning_mock.py --cleanup` | 删除所有 `source_url='模拟数据'` 的行 | `python scripts/mock/generate_learning_mock.py --cleanup` |
| `clean_mock_data.py` | 清洗不真实数据 | `python scripts/mock/clean_mock_data.py` |

## audit/ — 数据校验与审计

| 脚本 | 用途 | 用法例 |
|------|------|--------|
| `audit_db.py` | 全库数据审计报告 | `python scripts/audit/audit_db.py` |
| `verify_db.py` | 验证数据质量 | `python scripts/audit/verify_db.py` |
| `verify_import.py` | 导入后验证 | `python scripts/audit/verify_import.py` |
| `check_data.py` | 数据一致性检查 | `python scripts/audit/check_data.py` |

## evaluate/ — 模型评估

| 脚本 | 用途 | 用法例 |
|------|------|--------|
| `evaluate_predictions.py` | 评估学习引擎预测精度（MAE/MAPE），按年份/科类/分段输出 | `python -m scripts.evaluate.evaluate_predictions` |

## legacy/ — 归档脚本（可参考但不推荐直接使用）

包含历史探索脚本、一次性测试脚本等，移入此处仅作参考，如有需要可从中提取代码后删除。

## 使用规则

1. 需要执行某个操作时，先查此 README
2. 有现成脚本 → 直接用
3. 有近似脚本 → 复制到对应子目录修改
4. 全新需求 → 在对应子目录新增脚本
5. 用完的临时脚本 → 移入 `legacy/` 而非直接删除
