"""
Migrate subject_requirements from old format to standardized format.
- Old: {"required":["物理"], "recommended":["化学"]}
- New: {"type":"required"|"any_of"|"none", "subjects":["物理",...]}

Copies Major.subject_requirements → EnrollmentPlan.subject_requirements (per-college-per-major).
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from backend.models.schemas import SessionLocal
from sqlalchemy import text

def _convert_old_to_new(old: dict) -> dict:
    if not old or not isinstance(old, dict):
        return {"type": "none", "subjects": []}
    required = old.get("required", [])
    if required:
        return {"type": "required", "subjects": list(required)}
    return {"type": "none", "subjects": []}

def _convert_any_of(old: dict) -> dict:
    """For any_of — set manually if any_of existed, otherwise use normal convert."""
    if not old or not isinstance(old, dict):
        return {"type": "none", "subjects": []}
    # Check if old format had any_of (legacy seed data never did)
    any_of = old.get("any_of", [])
    if any_of:
        return {"type": "any_of", "subjects": list(any_of)}
    return None  # fall through to normal convert

db = SessionLocal()
try:
    # Step 1: Ensure enrollment_plans has the column
    cols = [row[0] for row in db.execute(text("SELECT name FROM pragma_table_info('enrollment_plans')")).fetchall()]
    if "subject_requirements" not in cols:
        db.execute(text("ALTER TABLE enrollment_plans ADD COLUMN subject_requirements TEXT"))
        db.commit()
        print("Added subject_requirements column to enrollment_plans")

    # Step 2: Load all majors with their subject_requirements
    majors = db.execute(
        text("SELECT id, code, name, subject_requirements FROM majors WHERE subject_requirements IS NOT NULL")
    ).fetchall()
    major_req_map = {}
    for m in majors:
        try:
            sr = json.loads(m.subject_requirements) if isinstance(m.subject_requirements, str) else m.subject_requirements
        except (json.JSONDecodeError, TypeError):
            sr = None
        if sr:
            major_req_map[m.id] = sr

    print(f"Loaded {len(major_req_map)} majors with subject_requirements")

    # Step 3: For each EnrollmentPlan, set subject_requirements from its Major (if not already set)
    plans = db.execute(
        text("SELECT id, major_id, subject_requirements FROM enrollment_plans")
    ).fetchall()

    updated = 0
    skipped_already = 0
    any_of_manual = []

    for p in plans:
        if p.subject_requirements is not None:
            skipped_already += 1
            continue
        major_sr = major_req_map.get(p.major_id)
        if not major_sr:
            continue

        # Try any_of first (from legacy data, unlikely)
        new_sr = _convert_any_of(major_sr)
        if new_sr is None:
            new_sr = _convert_old_to_new(major_sr)

        if new_sr["type"] == "none":
            continue  # don't set if no requirements

        db.execute(
            text("UPDATE enrollment_plans SET subject_requirements=:sr WHERE id=:id"),
            {"sr": json.dumps(new_sr, ensure_ascii=False), "id": p.id}
        )
        updated += 1

    db.commit()
    print(f"Updated {updated} enrollment_plans with subject_requirements")
    print(f"Skipped (already set): {skipped_already}")
    if any_of_manual:
        print(f"Any_of cases needing manual review ({len(any_of_manual)}):")
        for pid, mid in any_of_manual:
            print(f"  Plan id={pid}, Major id={mid}: {major_req_map.get(mid)}")
    print("Migration complete")

finally:
    db.close()
