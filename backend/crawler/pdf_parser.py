"""
云南省高考 PDF 数据解析器

处理格式:
  1. 普高录取日报 - 每日投档线（含院校代码、名称、最高分、最低分）
  2. 征集志愿招生计划 - 各轮征集计划（含院校、专业、缺额）
  
PDF格式不统一，采用策略模式应对不同布局。
"""

import sys
import re
import os
import json
import logging
from typing import List, Optional, Tuple
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from backend.models.schemas import (
    SessionLocal, Province, Batch, College, Major,
    ToudangLine, EnrollmentPlan, SupplementaryRecruitment,
)
from backend.core.constants import SOURCE_DOC_ROOT

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s %(message)s")
logger = logging.getLogger("yn_parser")


def clean_text(text) -> str:
    """清洗PDF提取的文本噪声"""
    if text is None:
        return ""
    t = str(text)
    # 去除多余的换行和空格
    t = t.replace("\n", "").replace("\r", "")
    # 去除随机插入的点/空格
    t = re.sub(r"\s+", "", t)
    # 去除孤立的单字母（如 'W\n'、'S\n' 等提取噪声）
    t = re.sub(r"^[A-Za-z]\s*", "", t)
    return t.strip()


def parse_score(value: str) -> Optional[float]:
    """解析分数"""
    v = clean_text(value)
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def parse_int(value: str) -> Optional[int]:
    """解析整数"""
    v = clean_text(value)
    if not v:
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


# ────────── 录取日报解析器 ──────────

class AdmissionReportParser:
    """
    解析 普高录取日报 PDF
    
    典型列: 批次, 科类, 院校代码, 院校名称, 计划数, 最高分, 最低分
    """

    # 批次映射
    BATCH_MAP = {
        "提前": "提前批",
        "国家专项": "国家专项",
        "地方专项": "地方专项",
        "优师专项": "提前批",
        "免费医学生": "提前批",
        "免费师范生": "提前批",
        "一本": "一本",
        "二本": "二本",
        "本科": "本科批B段",
        "专科": "专科",
        "高水平": "一本",
        "预科": "一本预科",
    }

    # 科类映射
    CATEGORY_MAP = {
        "文史": "文史",
        "理工": "理工",
        "体育": "体育",
        "艺术": "艺术",
        "历史": "历史类",
        "物理": "物理类",
    }

    def __init__(self, year: int, province_id: int, session):
        self.year = year
        self.province_id = province_id
        self.session = session
        self._college_cache = {}
        self._batch_cache = {}

    def parse_file(self, filepath: str) -> List[ToudangLine]:
        """解析单个录取日报PDF，返回ToudangLine列表"""
        import pdfplumber

        filename = os.path.basename(filepath)
        logger.info(f"解析: {filename}")

        lines = []
        try:
            with pdfplumber.open(filepath) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()
                    for table in tables:
                        page_lines = self._parse_table(table, filepath)
                        lines.extend(page_lines)
            # 每解析完一个文件就提交
            self.session.commit()
        except Exception as e:
            self.session.rollback()
            logger.error(f"解析失败 {filename}: {e}")

        logger.info(f"  {filename}: 提取 {len(lines)} 条投档线")
        return lines

    def _parse_table(self, table: List[List], source_url: str) -> List[ToudangLine]:
        """解析单个表格"""
        if not table or len(table) < 2:
            return []

        # 尝试检测表头行
        header_row = None
        data_start = 0
        for i, row in enumerate(table):
            row_text = " ".join([clean_text(c) for c in row])
            if "院校" in row_text and ("代码" in row_text or "名称" in row_text):
                header_row = row
                data_start = i + 1
                break
            if "最低分" in row_text or "最高分" in row_text:
                header_row = row
                data_start = i + 1
                break
            # 有些表没有表头，数据从第一行开始
            if i == 0 and self._is_data_row(row):
                data_start = 0
                break

        return self._extract_lines(table, data_start, source_url)

    def _is_data_row(self, row: List) -> bool:
        """判断是否是数据行（包含院校代码模式）"""
        for cell in row:
            text = clean_text(cell)
            if re.match(r"^\d{4}$", text):  # 4位院校代码
                return True
        return False

    def _extract_lines(self, table: List[List], start_row: int, source_url: str) -> List[ToudangLine]:
        """从数据行提取投档线"""
        lines = []

        for row in table[start_row:]:
            cells = [clean_text(c) for c in row]
            # 跳过空行
            if not any(cells):
                continue

            # 尝试定位各列的位置
            # 典型的录取日报列：批次, 科类, 院校代码, 院校名称, 计划数, 最高分, 最低分
            college_code = None
            college_name = None
            batch_name = None
            category = None
            min_score = None
            max_score = None
            min_rank = None

            # 策略1: 按列序解析（标准7列表）
            if len(cells) >= 7:
                batch_name = self._detect_batch(cells[0])
                category = self._detect_category(cells[1])
                college_code = cells[2] if re.match(r"^\d{3,5}", cells[2]) else None
                college_name = cells[3] if len(cells[3]) > 1 else None
                max_score = parse_score(cells[5]) if len(cells) > 5 else None
                min_score = parse_score(cells[6]) if len(cells) > 6 else None

            # 策略2: 按内容模式检测
            if not college_code or not college_name:
                for cell in cells:
                    if re.match(r"^\d{4}$", cell) and not college_code:
                        college_code = cell
                    elif len(cell) >= 4 and not college_name and not re.match(r"^\d+\.?\d*$", cell):
                        # 可能是院校名称
                        pass

            if not college_code or len(clean_text(str(college_code))) < 4:
                continue

            # 获取/创建院校
            college = self._get_college(college_code, college_name or "")

            # 获取批次
            batch = self._get_batch(batch_name or "一本")

            line = ToudangLine(
                year=self.year,
                province_id=self.province_id,
                college_id=college.id,
                batch_id=batch.id,
                student_category=category or "理工",
                min_score=min_score,
                min_rank=min_rank,
                max_score=max_score,
                source_url=source_url,
            )
            self.session.add(line)
            lines.append(line)

        return lines

    def _detect_batch(self, text: str) -> str:
        """从文本中检测批次"""
        t = clean_text(text)
        for key, val in self.BATCH_MAP.items():
            if key in t:
                return val
        return ""

    def _detect_category(self, text: str) -> str:
        """检测科类"""
        t = clean_text(text)
        for key, val in self.CATEGORY_MAP.items():
            if key in t:
                return val
        return ""

    def _get_college(self, code: str, name: str) -> College:
        code = code.strip()
        if code in self._college_cache:
            return self._college_cache[code]

        college = self.session.query(College).filter_by(code=code).first()
        if not college and name:
            college = College(name=name, code=code)
            self.session.add(college)
            self.session.flush()
        elif not college:
            college = College(name=f"院校{code}", code=code)
            self.session.add(college)
            self.session.flush()

        if college:
            self._college_cache[code] = college
        return college

    def _get_batch(self, name: str) -> Batch:
        if name in self._batch_cache:
            return self._batch_cache[name]

        batch = self.session.query(Batch).filter_by(name=name).first()
        if not batch:
            batch = Batch(name=name, code=name)
            self.session.add(batch)
            self.session.flush()

        self._batch_cache[name] = batch
        return batch


# ────────── 征集志愿解析器 ──────────

class SupplementaryParser:
    """
    解析 征集志愿招生计划 PDF

    典型列（9列）:
      院校代码, 院校名称, 专业代码, 专业名称, 科类, 计划数, 学费, 学制
    """

    def __init__(self, year: int, province_id: int, round_number: int, session):
        self.year = year
        self.province_id = province_id
        self.round_number = round_number
        self.session = session
        self._college_cache = {}
        self._major_cache = {}
        self._batch_cache = {}

    def parse_file(self, filepath: str) -> List[SupplementaryRecruitment]:
        import pdfplumber

        filename = os.path.basename(filepath)
        logger.info(f"解析征集志愿: {filename}")

        items = []
        try:
            with pdfplumber.open(filepath) as pdf:
                for page in pdf.pages:
                    tables = page.extract_tables()
                    for table in tables:
                        page_items = self._parse_table(table, filepath)
                        items.extend(page_items)
            self.session.commit()
        except Exception as e:
            self.session.rollback()
            logger.error(f"解析失败 {filename}: {e}")

        logger.info(f"  {filename}: 提取 {len(items)} 条")
        return items

    def _parse_table(self, table: List[List], source_url: str) -> List[SupplementaryRecruitment]:
        if not table or len(table) < 2:
            return []

        items = []
        for row in table:
            cells = [clean_text(c) for c in row]
            if not any(cells):
                continue

            # 查找院校代码（4-5位数字）
            college_code = None
            major_code = None
            major_name = None
            category = None
            plan_count = None
            tuition = None

            for i, cell in enumerate(cells):
                if re.match(r"^\d{3,5}$", cell):
                    college_code = cell
                    # 后面的单元格可能是专业名称或专业代码
                    if i + 1 < len(cells) and re.match(r"^\d{2,3}$", cells[i + 1]):
                        major_code = cells[i + 1]
                    if i + 2 < len(cells) and re.match(r"^[\u4e00-\u9fff]", cells[i + 2]):
                        major_name = cells[i + 2]
                    elif i + 1 < len(cells) and re.match(r"^[\u4e00-\u9fff]", cells[i + 1]):
                        major_name = cells[i + 1]
                    break

            if not college_code:
                continue

            # 找计划数和学费
            for cell in cells:
                if re.match(r"^\d+$", cell) and cell != college_code:
                    if plan_count is None:
                        plan_count = int(cell)
                    elif tuition is None:
                        tuition = int(cell)

            # 确定科类（从文件名推断）
            category = self._detect_category_from_filename(source_url)

            college = self._get_college(college_code, "")
            major = self._get_major(major_code or "", major_name or "")
            batch = self._get_batch("本科批B段")

            item = SupplementaryRecruitment(
                year=self.year,
                province_id=self.province_id,
                college_id=college.id,
                major_id=major.id,
                batch_id=batch.id,
                student_category=category,
                round_number=self.round_number,
                vacancy_count=plan_count or 1,
                score_requirement=None,
                source_url=source_url,
                announcement_date=datetime(self.year, 7, 1),
            )
            self.session.add(item)
            items.append(item)

        return items

    def _detect_category_from_filename(self, filepath: str) -> str:
        name = os.path.basename(filepath)
        if "文史" in name or "历史" in name:
            return "文史"
        if "理工" in name or "物理" in name:
            return "理工"
        if "艺术" in name:
            return "艺术"
        if "体育" in name:
            return "体育"
        if "三校" in name:
            return "三校生"
        return "综合"

    def _get_college(self, code: str, name: str) -> College:
        if code in self._college_cache:
            return self._college_cache[code]
        code = code.lstrip("0") or "0"
        college = self.session.query(College).filter_by(code=code).first()
        if not college:
            college = College(name=name or f"院校{code}", code=code)
            self.session.add(college)
            self.session.flush()
        self._college_cache[code] = college
        return college

    def _get_major(self, code: str, name: str) -> Major:
        if code and code in self._major_cache:
            return self._major_cache[code]
        
        # 生成唯一专业代码
        if not code and name:
            code = f"{self.year}{hash(name) % 10000:04d}"
        elif not code:
            code = f"{self.year}{len(self._major_cache):04d}"
        
        major = self.session.query(Major).filter_by(code=code).first() if code else None
        if not major and name:
            major = Major(name=name, code=code or name[:8], category=self._guess_category_from_name(name))
            self.session.add(major)
            self.session.flush()
        elif not major:
            major = Major(name=f"专业{code}", code=code or "0000")
            self.session.add(major)
            self.session.flush()
        self._major_cache[code or name] = major
        return major

    def _guess_category_from_name(self, name: str) -> str:
        eng_keywords = ["计算机", "软件", "电子", "机械", "土木", "电气", "自动化", "数学", "物理", "化学", "医学", "药学"]
        art_keywords = ["法学", "经济", "金融", "会计", "管理", "文学", "历史", "哲学", "教育", "新闻", "外语"]
        for kw in eng_keywords:
            if kw in name:
                return "理工类"
        for kw in art_keywords:
            if kw in name:
                return "文史类"
        return "综合类"

    def _get_batch(self, name: str) -> Batch:
        batch = self.session.query(Batch).filter_by(name=name).first()
        if not batch:
            batch = Batch(name=name, code=name)
            self.session.add(batch)
            self.session.flush()
        return batch


# ────────── 批量处理 ──────────

def process_all_reports(data_root: str):
    """批量处理所有录取日报"""
    session = SessionLocal()
    province = session.query(Province).filter_by(name="云南省").first()
    if not province:
        print("请先运行 seed.py")
        return

    for year_dir in ["2023年高考数据收集", "2024年高考数据收集", "2025年高考数据收集"]:
        year_path = os.path.join(data_root, year_dir)
        if not os.path.isdir(year_path):
            continue

        year = int(year_dir[:4])

        # 处理普高录取日报
        parser = AdmissionReportParser(year, province.id, session)
        for fname in sorted(os.listdir(year_path)):
            if "录取日报" in fname and fname.endswith(".pdf"):
                fpath = os.path.join(year_path, fname)
                lines = parser.parse_file(fpath)
                for line in lines:
                    session.add(line)
                session.commit()
                logger.info(f"  ↳ 已入库 {len(lines)} 条")

        # 检测征集志愿轮次
        supp_files = {}
        for fname in os.listdir(year_path):
            if "征集志愿" in fname:
                # 提取轮次
                m = re.search(r"[第]?([一二三四五六七八九十]+)轮", fname)
                if m:
                    round_map = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9,"十":10}
                    round_num = round_map.get(m.group(1), 0)
                else:
                    m2 = re.search(r"[首]", fname)
                    round_num = 1 if m2 else 0

                if round_num > 0:
                    supp_files.setdefault(round_num, []).append(fname)

        for round_num in sorted(supp_files.keys()):
            s_parser = SupplementaryParser(year, province.id, round_num, session)
            for fname in supp_files[round_num]:
                fpath = os.path.join(year_path, fname)
                if fname.endswith(".pdf"):
                    items = s_parser.parse_file(fpath)
                    for item in items:
                        session.add(item)
                    session.commit()
                    logger.info(f"  ↳ 已入库 {len(items)} 条征集志愿")

    session.close()
    logger.info("全部处理完成!")


if __name__ == "__main__":
    process_all_reports(SOURCE_DOC_ROOT)
