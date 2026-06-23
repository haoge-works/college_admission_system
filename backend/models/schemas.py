import os
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime,
    ForeignKey, JSON, Boolean, Text, UniqueConstraint, Index,
)
from sqlalchemy.orm import declarative_base
from pydantic import ConfigDict
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sqlalchemy as sa

Base = declarative_base()

# 计算数据库路径（相对于本文件位置: backend/models/schemas.py → data/admission.db）
_db_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data")
_db_path = os.path.join(_db_dir, "admission.db")


class ConfigSettings(BaseSettings):
    DATABASE_URL: str = f"sqlite:///{_db_path}"
    SECRET_KEY: str = "change-this-in-production"

    model_config = ConfigDict(env_file=".env")


settings = ConfigSettings()
engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


# ────────── 基础数据 ──────────

class Province(Base):
    __tablename__ = "provinces"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    code = Column(String(10), unique=True, nullable=False)
    policy_doc = Column(JSON, nullable=True)


class College(Base):
    __tablename__ = "colleges"
    __table_args__ = (
        Index("ix_colleges_level", "level"),
    )
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    location = Column(String(100), nullable=True)
    website = Column(String(200), nullable=True)
    level = Column(String(20))  # 985, 211, 双一流, 普通
    nature = Column(String(50))  # 公办/民办/中外合作
    department = Column(String(100))  # 主管部门
    description = Column(Text, nullable=True)  # 高校特色描述
    featured_majors = Column(Text, nullable=True)  # 优势专业推荐


class Major(Base):
    __tablename__ = "majors"
    __table_args__ = (
        Index("ix_majors_code", "code"),
    )
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    category = Column(String(50))  # 专业类
    discipline = Column(String(100))  # 学科门类
    description = Column(Text, nullable=True)
    subject_requirements = Column(JSON, nullable=True)  # 选科要求，如 ["物理", "化学"]


class Batch(Base):
    """批次：提前批、国家专项、一本、二本、专科等"""
    __tablename__ = "batches"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    level = Column(Integer)  # 录取顺序优先级


# ────────── 招生计划 (Enrollment Plan) ──────────

class EnrollmentPlan(Base):
    """招生计划：某年某高校在某省某批次某专业的计划招生人数"""
    __tablename__ = "enrollment_plans"
    __table_args__ = (
        UniqueConstraint("year", "province_id", "college_id", "major_id", "batch_id", "student_category"),
        Index("ix_enrollment_plans_college_id", "college_id"),
        Index("ix_enrollment_plans_batch_id", "batch_id"),
        Index("ix_enrollment_plans_major_id", "major_id"),
        Index("ix_enrollment_plans_province_id", "province_id"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False, index=True)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    student_category = Column(String(20))
    planned_count = Column(Integer, default=0)
    tuition_fee = Column(Integer, nullable=True)
    study_duration = Column(Integer, default=4)
    source_url = Column(String(500), nullable=True)
    source_type = Column(String(20), nullable=True)
    subject_requirements = Column(JSON, nullable=True)  # 选科要求，标准化格式 {"type":"required"|"any_of"|"none", "subjects":["物理",...]}
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ToudangLine(Base):
    """投档线：某年某高校在云南省某批次的最低投档分数和位次"""
    __tablename__ = "toudang_lines"
    __table_args__ = (
        Index("ix_toudang_lines_college_id_year", "college_id", "year"),
        Index("ix_toudang_lines_year_province", "year", "province_id"),
        Index("ix_toudang_lines_college_province", "college_id", "province_id"),
        Index("ix_toudang_lines_batch_id", "batch_id"),
        Index("ix_toudang_lines_min_score", "min_score"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    student_category = Column(String(20))
    min_score = Column(Float, nullable=True)
    min_rank = Column(Integer, nullable=True)
    max_score = Column(Float, nullable=True)
    avg_score = Column(Float, nullable=True)
    enrollment_count = Column(Integer, nullable=True)
    source_url = Column(String(500))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    source_type = Column(String(20), nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class MajorScoreLine(Base):
    """专业分数线：某年某高校某专业的录取分数"""
    __tablename__ = "major_score_lines"
    __table_args__ = (
        Index("ix_major_score_lines_college_id_year", "college_id", "year"),
        Index("ix_major_score_lines_major_id_college_id", "major_id", "college_id"),
        Index("ix_major_score_lines_year_province", "year", "province_id"),
        Index("ix_major_score_lines_college_province", "college_id", "province_id"),
        Index("ix_major_score_lines_batch_id", "batch_id"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    student_category = Column(String(20))
    min_score = Column(Float, nullable=True)
    min_rank = Column(Integer, nullable=True)
    max_score = Column(Float, nullable=True)
    max_rank = Column(Integer, nullable=True)
    avg_score = Column(Float, nullable=True)
    enrollment_count = Column(Integer, nullable=True)
    source_url = Column(String(500), nullable=True)
    source_type = Column(String(20), nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ────────── 征集志愿 (Supplementary Recruitment) ──────────

class SupplementaryRecruitment(Base):
    """
    征集志愿：某批次录取结束后，未完成招生计划的高校发布的征集志愿信息
    """
    __tablename__ = "supplementary_recruitments"
    __table_args__ = (
        Index("ix_supplementary_recruitments_college_id_year_batch", "college_id", "year", "batch_id"),
        Index("ix_supplementary_recruitments_year_province", "year", "province_id"),
        Index("ix_supplementary_recruitments_college_id", "college_id"),
        Index("ix_supplementary_recruitments_batch_id", "batch_id"),
        Index("ix_supplementary_recruitments_student_category", "student_category"),
        Index("ix_supplementary_recruitments_major_id", "major_id"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=True)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    student_category = Column(String(20))
    round_number = Column(Integer, default=1)  # 第几轮征集
    vacancy_count = Column(Integer, default=0)  # 缺额人数
    score_requirement = Column(Float, nullable=True)  # 征集分数要求
    rank_requirement = Column(Integer, nullable=True)  # 征集位次要求
    announcement_date = Column(Date, nullable=True)
    source_url = Column(String(500))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    source_type = Column(String(20), nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ────────── 数据采集日志 ──────────

class ScoreRankSegment(Base):
    """一分一段表：每年每科类每个分数段的考生人数和累计排名"""
    __tablename__ = "score_rank_segments"
    __table_args__ = (
        Index("ix_score_rank_segments_year_province_category_score", "year", "province_id", "category", "score"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    category = Column(String(20), nullable=False)  # 理工 / 文史
    score = Column(Integer, nullable=False)  # 分数（按实际分数记录，如 695）
    count = Column(Integer, default=0)  # 该分数人数
    cumulative = Column(Integer, default=0)  # 累计人数（位次）


class CrawlLog(Base):
    """爬虫采集日志"""
    __tablename__ = "crawl_logs"
    id = Column(Integer, primary_key=True)
    source_name = Column(String(100), nullable=False)  # 数据来源名称
    source_url = Column(String(500))
    crawl_type = Column(String(50))  # enrollment_plan / toudang_line / major_score / supplementary
    year = Column(Integer)
    province_id = Column(Integer, ForeignKey("provinces.id"))
    status = Column(String(20), default="pending")  # pending / running / success / failed
    total_records = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime)
    finished_at = Column(DateTime)
    source_hash = Column(String(64), index=True, nullable=True)  # 同批次爬取标识
    params_json = Column(Text, nullable=True)  # 爬取参数快照


# ────────── 用户数据 ──────────

class UserPlan(Base):
    __tablename__ = "user_plans"
    id = Column(Integer, primary_key=True)
    user_id = Column(String(100), nullable=False)
    plan_name = Column(String(200), nullable=False)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False)
    year = Column(Integer, nullable=False)
    choices = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Assessment(Base):
    __tablename__ = "assessments"
    id = Column(Integer, primary_key=True)
    user_id = Column(String(100), nullable=False)
    assessment_type = Column(String(50), nullable=False)  # Holland / MBTI
    results = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DataProvenance(Base):
    """数据溯源日志：记录每条数据的来源（手工录入/上传/爬取/编辑修改）"""
    __tablename__ = "data_provenance"
    __table_args__ = (
        Index("ix_data_provenance_table_row", "table_name", "row_id"),
    )
    id = Column(Integer, primary_key=True)
    table_name = Column(String(50), nullable=False, index=True)  # 表名
    row_id = Column(Integer, nullable=False, index=True)  # 该表中的记录ID
    action = Column(String(20), nullable=False)  # created / updated / deleted / imported / crawled
    source_type = Column(String(20), nullable=False)  # manual / upload / crawl / edit
    source_detail = Column(String(500), nullable=True)  # 来源详情（文件名/爬虫源名称/操作人）
    field_changes = Column(JSON, nullable=True)  # 变更字段（编辑时记录 old→new）
    source_hash = Column(String(64), nullable=True, index=True)  # 批次标识（爬取/导入批次）
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DataAnomalyLog(Base):
    """数据异常日志：导入/编辑时自动检测到的数据异常"""
    __tablename__ = "data_anomaly_log"
    id = Column(Integer, primary_key=True)
    table_name = Column(String(50), nullable=False, index=True)
    row_id = Column(Integer, nullable=True)
    year = Column(Integer, nullable=True, index=True)
    college_id = Column(Integer, nullable=True)
    anomaly_type = Column(String(50), nullable=False)  # score_jump / rank_jump / batch_conflict / duplicate
    severity = Column(String(20), nullable=False, default="warning")  # warning / error
    description = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class BatchQualifiedCount(Base):
    """各批次达线人数：根据官方录取控制线查一分一段表计算"""
    __tablename__ = "batch_qualified_counts"
    __table_args__ = (
        Index("ix_batch_qualified_counts_year_batch_category", "year", "batch_id", "category"),
    )
    id = Column(Integer, primary_key=True)
    year = Column(Integer, nullable=False, index=True)
    province_id = Column(Integer, ForeignKey("provinces.id"), nullable=False, default=1)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    category = Column(String(20), nullable=False)  # 理工 / 文史
    control_score = Column(Integer, nullable=False)  # 官方录取控制线分数
    qualified_count = Column(Integer, nullable=False)  # 达线人数（自动计算）
    source = Column(String(50), default="manual")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class PredictionLog(Base):
    """预测日志：记录每次预测及后续真实值（误差回传用）"""
    __tablename__ = "prediction_log"
    __table_args__ = (
        Index("ix_prediction_log_college_year_category", "college_id", "target_year", "category"),
        Index("ix_prediction_log_major_id", "major_id"),
    )
    id = Column(Integer, primary_key=True)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False, index=True)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=True)
    target_year = Column(Integer, nullable=False, index=True)
    category = Column(String(20), nullable=False)
    predicted_rank = Column(Integer, nullable=False)
    predicted_score = Column(Float, nullable=True)
    actual_rank = Column(Integer, nullable=True)
    actual_score = Column(Float, nullable=True)
    k_value = Column(Float, nullable=False, default=1.0)
    t_value = Column(Float, nullable=False, default=1.0)
    bias_correction = Column(Float, nullable=True)
    err_rank = Column(Integer, nullable=True)
    err_score_rate = Column(Float, nullable=True)
    factors = Column(JSON, nullable=True)  # 预测时各因子贡献值
    confidence = Column(String(10), nullable=True)  # high / mid / low
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    feedback_at = Column(DateTime, nullable=True)


class LearningCoefficient(Base):
    """自适应学习系数：每个院校独立维护 K/T"""
    __tablename__ = "learning_coefficients"
    id = Column(Integer, primary_key=True)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False, index=True)
    category = Column(String(20), nullable=False)
    k_value = Column(Float, nullable=False, default=1.0)
    t_value = Column(Float, nullable=False, default=1.0)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("college_id", "category", name="uq_learner_coef_college_cat"),)


class BiasState(Base):
    """偏置学习器状态持久化"""
    __tablename__ = "bias_state"
    id = Column(Integer, primary_key=True)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False, index=True)
    category = Column(String(20), nullable=False)
    state_data = Column(Text, nullable=False)  # JSON
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("college_id", "category", name="uq_bias_state_college_cat"),)


class AppConfig(Base):
    """系统配置项（可编辑的键值对，值存 JSON 字符串）"""
    __tablename__ = "app_config"
    id = Column(Integer, primary_key=True)
    config_key = Column(String(50), unique=True, nullable=False)
    config_label = Column(String(100))
    config_value = Column(Text, nullable=False)
    description = Column(String(500))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class MajorRanking(Base):
    """学科评估排名：某校某专业的教育部学科评估等级"""
    __tablename__ = "major_rankings"
    __table_args__ = (
        Index("ix_major_rankings_college_major", "college_id", "major_id"),
    )
    id = Column(Integer, primary_key=True)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    discipline = Column(String(100), nullable=True)  # 学科门类
    evaluation_round = Column(String(20), nullable=True)  # 评估轮次，如 "第五轮"
    grade = Column(String(10), nullable=True)  # A+, A, A-, B+, B, B-, C+, C, C-
    score = Column(Float, nullable=True)  # 评分（如有）
    rank_national = Column(Integer, nullable=True)  # 全国排名
    year = Column(Integer, nullable=True)  # 评估年份
    source = Column(String(100), nullable=True)  # 数据来源
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class MajorEmployment(Base):
    """专业就业数据：某校某专业毕业生的就业情况"""
    __tablename__ = "major_employment"
    __table_args__ = (
        Index("ix_major_employment_college_major_year", "college_id", "major_id", "year"),
    )
    id = Column(Integer, primary_key=True)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    year = Column(Integer, nullable=False)
    employment_rate = Column(Float, nullable=True)  # 就业率 0-100
    avg_salary = Column(Integer, nullable=True)  # 平均薪资（月薪，元）
    graduate_count = Column(Integer, nullable=True)  # 毕业生人数
    further_study_rate = Column(Float, nullable=True)  # 深造率 0-100
    top_employers = Column(Text, nullable=True)  # 主要就业单位（逗号分隔）
    source = Column(String(100), nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── 自动建表 ──
Base.metadata.create_all(engine)

# ── 为缺失溯源字段的表添加列（安全执行，重复运行不报错） ──
def _ensure_provenance_columns():
    """为 enrollment_plans, major_score_lines, toudang_lines, supplementary_recruitments 添加 source_type 和 updated_at"""
    import logging
    log = logging.getLogger("schema_provenance")
    conn = engine.connect()
    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('enrollment_plans')")).fetchall()}
    for col, col_type in [("source_type", "VARCHAR(20)"), ("updated_at", "DATETIME")]:
        if col not in existing:
            conn.execute(sa.text(f"ALTER TABLE enrollment_plans ADD COLUMN {col} {col_type}"))
            log.info(f"Added {col} to enrollment_plans")

    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('major_score_lines')")).fetchall()}
    for col, col_type in [("source_type", "VARCHAR(20)"), ("updated_at", "DATETIME")]:
        if col not in existing:
            conn.execute(sa.text(f"ALTER TABLE major_score_lines ADD COLUMN {col} {col_type}"))
            log.info(f"Added {col} to major_score_lines")

    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('toudang_lines')")).fetchall()}
    for col, col_type in [("source_type", "VARCHAR(20)"), ("updated_at", "DATETIME")]:
        if col not in existing:
            conn.execute(sa.text(f"ALTER TABLE toudang_lines ADD COLUMN {col} {col_type}"))
            log.info(f"Added {col} to toudang_lines")

    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('supplementary_recruitments')")).fetchall()}
    for col, col_type in [("source_type", "VARCHAR(20)"), ("updated_at", "DATETIME")]:
        if col not in existing:
            conn.execute(sa.text(f"ALTER TABLE supplementary_recruitments ADD COLUMN {col} {col_type}"))
            log.info(f"Added {col} to supplementary_recruitments")

    conn.close()

_ensure_provenance_columns()

# ── 为 majors 表添加选科字段（安全执行） ──
def _ensure_subject_requirements():
    conn = engine.connect()
    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('majors')")).fetchall()}
    if "subject_requirements" not in existing:
        conn.execute(sa.text("ALTER TABLE majors ADD COLUMN subject_requirements TEXT"))
        conn.commit()
        import logging
        logging.getLogger("schema_subject").info("Added subject_requirements to majors")
    conn.close()

_ensure_subject_requirements()

# ── 为 enrollment_plans 表添加选科字段 ──
def _ensure_ep_subject_requirements():
    conn = engine.connect()
    existing = {row[0] for row in conn.execute(sa.text("SELECT name FROM pragma_table_info('enrollment_plans')")).fetchall()}
    if "subject_requirements" not in existing:
        conn.execute(sa.text("ALTER TABLE enrollment_plans ADD COLUMN subject_requirements TEXT"))
        conn.commit()
        import logging
        logging.getLogger("schema_ep_subject").info("Added subject_requirements to enrollment_plans")
    conn.close()

_ensure_ep_subject_requirements()

def _ensure_bias_correction():
    """Add bias_correction column to prediction_log if not present."""
    conn = engine.connect()
    try:
        cols = [row[1] for row in conn.execute(sa.text("PRAGMA table_info(prediction_log)")).fetchall()]
        if "bias_correction" not in cols:
            conn.execute(sa.text("ALTER TABLE prediction_log ADD COLUMN bias_correction FLOAT"))
            conn.commit()
            import logging
            logging.getLogger("schema").info("Added bias_correction to prediction_log")
    finally:
        conn.close()

_ensure_bias_correction()

def _ensure_prediction_log_columns():
    """Add factors and confidence columns to prediction_log if not present."""
    conn = engine.connect()
    try:
        cols = [row[1] for row in conn.execute(sa.text("PRAGMA table_info(prediction_log)")).fetchall()]
        for col, col_type in [("factors", "TEXT"), ("confidence", "VARCHAR(10)")]:
            if col not in cols:
                conn.execute(sa.text(f"ALTER TABLE prediction_log ADD COLUMN {col} {col_type}"))
                conn.commit()
                import logging
                logging.getLogger("schema").info(f"Added {col} to prediction_log")
    finally:
        conn.close()

_ensure_prediction_log_columns()
