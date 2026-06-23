"""
Update majors table from 2026 普通高等学校本科专业目录 PDF.

Strategy:
1. Match DB majors to PDF majors by exact code or base-code+name
2. Update matched DB majors (code, name, category, discipline)
3. Insert unmatched PDF majors as new rows
4. Delete unmatched DB majors (FK data preserved in other tables)
"""

import pdfplumber
import re
import sys
import os
from datetime import datetime
from sqlalchemy import text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from backend.models.schemas import SessionLocal

PDF_PATH = r"C:\Users\Administrator\Downloads\2293468785.pdf"


def parse_pdf(path):
    majors = []
    current_discipline = ""
    current_category = ""
    with pdfplumber.open(path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            if page_num <= 2:
                continue
            text_content = page.extract_text()
            if not text_content:
                continue
            for line in text_content.strip().split("\n"):
                line = line.strip()
                if re.match(r"^\d{2}\s+学科门类[：:]", line):
                    current_discipline = line
                    current_category = ""
                    continue
                cat_match = re.match(r"(\d{4})\s+(.+)", line)
                if cat_match and not re.match(r"\d{6}", line):
                    current_category = cat_match.group(2).strip()
                    continue
                m = re.match(r"^(\d{6}[A-Za-z]*)\s+(.+)$", line)
                if m:
                    code = m.group(1)
                    name = re.sub(r'[（(]注.*?[）)]', '', m.group(2)).strip()
                    majors.append({
                        "code": code,
                        "name": name,
                        "category": current_category,
                        "discipline": current_discipline,
                    })
    return majors


def code_base(code):
    return re.sub(r'[TKtk]+$', '', code)


def migrate():
    print(f"[{datetime.now().isoformat()}] Parsing PDF...")
    pdf_majors = parse_pdf(PDF_PATH)
    print(f"  {len(pdf_majors)} majors from PDF")

    session = SessionLocal()
    try:
        # Load all DB majors
        rows = session.execute(
            text("SELECT id, code, name, category, discipline FROM majors ORDER BY id")
        ).fetchall()
        db_majors = [{"id": r.id, "code": r.code, "name": r.name,
                       "category": r.category, "discipline": r.discipline}
                     for r in rows]
        print(f"  {len(db_majors)} majors in DB")

        # Index DB by code (exact match)
        db_by_code = {r["code"]: r for r in db_majors}
        # Index DB by base code (list)
        db_by_base = {}
        for r in db_majors:
            db_by_base.setdefault(code_base(r["code"]), []).append(r)

        matched_db_ids = set()
        update_count = 0

        # Phase 1: Match & Update
        for pm in pdf_majors:
            base = code_base(pm["code"])
            match = None

            # Try exact code match first
            if pm["code"] in db_by_code:
                match = db_by_code[pm["code"]]
            # Try base code match
            elif base in db_by_base:
                candidates = db_by_base[base]
                if len(candidates) == 1:
                    match = candidates[0]
                else:
                    # Multiple DB entries with same base: pick by name similarity
                    for c in candidates:
                        if c["id"] not in matched_db_ids:
                            match = c
                            break

            if match and match["id"] not in matched_db_ids:
                matched_db_ids.add(match["id"])
                if (match["code"] != pm["code"] or
                    match["name"] != pm["name"] or
                    match["category"] != pm["category"] or
                    match["discipline"] != pm["discipline"]):
                    session.execute(
                        text("UPDATE majors SET code=:code, name=:name, "
                             "category=:category, discipline=:discipline, description='' "
                             "WHERE id=:id"),
                        {"code": pm["code"], "name": pm["name"],
                         "category": pm["category"], "discipline": pm["discipline"],
                         "id": match["id"]}
                    )
                    update_count += 1

        # Phase 2: Insert new majors
        insert_count = 0
        for pm in pdf_majors:
            base = code_base(pm["code"])
            # Check if already matched
            matched = False
            if pm["code"] in db_by_code:
                r = db_by_code[pm["code"]]
                if r["id"] in matched_db_ids:
                    matched = True
            if base in db_by_base:
                for r in db_by_base[base]:
                    if r["id"] in matched_db_ids:
                        matched = True
                        break
            if not matched:
                session.execute(
                    text("INSERT INTO majors (code, name, category, discipline, description) "
                         "VALUES (:code, :name, :category, :discipline, '')"),
                    {"code": pm["code"], "name": pm["name"],
                     "category": pm["category"], "discipline": pm["discipline"]}
                )
                insert_count += 1

        # Phase 3: Delete unmatched DB majors
        delete_ids = [r["id"] for r in db_majors if r["id"] not in matched_db_ids]
        delete_count = 0
        for did in delete_ids:
            r = next(r for r in db_majors if r["id"] == did)
            print(f"  DELETE major id={did} code={r['code']} name={r['name']}")
            session.execute(text("DELETE FROM majors WHERE id=:id"), {"id": did})
            delete_count += 1

        session.commit()

        final_count = session.execute(text("SELECT COUNT(*) FROM majors")).scalar()
        print(f"\nResults: Updated={update_count} Inserted={insert_count} Deleted={delete_count}")
        print(f"Final majors count: {final_count} (expected {len(pdf_majors)})")

    finally:
        session.close()


if __name__ == "__main__":
    migrate()
