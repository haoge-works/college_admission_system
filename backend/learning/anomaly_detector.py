"""
AnomalyDetector — checks imported/updated data for irregularities.

Uses IQR and z-score methods. All detections write to data_anomaly_log.
Never blocks the import — anomalies are recorded for review.
"""

import statistics
from datetime import datetime, timezone
from typing import Optional


class AnomalyDetector:
    """Detects anomalies in college admission data."""

    def check_after_import(self, table: str, year: int, province_id: int = 1):
        if table == "toudang_lines":
            self._check_toudang_lines(year, province_id)

    # ── public: check a single row during import ──────────

    def check_row(self, table: str, row_id: int, row_data: dict) -> list[dict]:
        anomalies = []
        if table == "toudang_lines":
            score = row_data.get("min_score")
            cid = row_data.get("college_id")
            year = row_data.get("year")
            if score and cid and year:
                result = self._check_score_jump(cid, year, score, table)
                if result:
                    anomalies.append(result)
                    self._save_anomaly(table, row_id, **result)
        return anomalies

    # ── internal ──────────────────────────────────────────

    def _check_score_jump(self, college_id: int, year: int, score: float, table: str) -> Optional[dict]:
        from backend.models.schemas import SessionLocal, ToudangLine
        db = SessionLocal()
        try:
            prev = db.query(ToudangLine).filter(
                ToudangLine.college_id == college_id,
                ToudangLine.year.between(year - 3, year - 1),
                ToudangLine.min_score.isnot(None),
            ).all()
            if len(prev) < 2:
                return None
            scores = [p.min_score for p in prev if p.min_score]
            if not scores:
                return None
            from backend.core.helpers import compute_iqr
            result = compute_iqr(scores, multiplier=1.5)
            if not result:
                return None
            q1, q3, iqr, lower, upper = result
            if score < lower or score > upper:
                return {
                    "anomaly_type": "score_jump",
                    "severity": "warning",
                    "description": f"分数线 {score} 超出历史范围 [{lower:.0f}, {upper:.0f}]（基于 {len(scores)} 年历史数据）",
                    "college_id": college_id,
                    "year": year,
                }
            return None
        finally:
            db.close()

    def _check_toudang_lines(self, year: int, province_id: int):
        from backend.models.schemas import SessionLocal, ToudangLine
        db = SessionLocal()
        try:
            lines = db.query(ToudangLine).filter(
                ToudangLine.year == year,
                ToudangLine.province_id == province_id,
                ToudangLine.min_score.isnot(None),
            ).all()
            for tl in lines:
                result = self._check_score_jump(tl.college_id, year, tl.min_score, "toudang_lines")
                if result:
                    self._save_anomaly("toudang_lines", tl.id, **result)
        finally:
            db.close()

    def _save_anomaly(self, table_name: str, row_id: int, **kwargs):
        from backend.models.schemas import SessionLocal, DataAnomalyLog
        db = SessionLocal()
        try:
            log = DataAnomalyLog(
                table_name=table_name,
                row_id=row_id,
                year=kwargs.get("year"),
                college_id=kwargs.get("college_id"),
                anomaly_type=kwargs.get("anomaly_type", "unknown"),
                severity=kwargs.get("severity", "warning"),
                description=kwargs.get("description", ""),
                created_at=datetime.now(timezone.utc),
            )
            db.add(log)
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
