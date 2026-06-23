"""
OCR-based extraction of 2025 ScoreRankSegment (一分一段表) from PNG.
Uses PaddleOCR with doubled image split into sections for processing.
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from PIL import Image
from paddleocr import PaddleOCR
from backend.core.constants import PROJECT_ROOT

PNG_PATH = os.path.join(PROJECT_ROOT, "data", "daily_reports", "2025年高考数据收集", "2025年云南高考一分一段表.png")
YEAR = 2025
PROVINCE_ID = 1

# Column groups by x-coordinate (doubled image 1024px wide)
WENSHI_SCORE_X = (10, 210)
WENSHI_COUNT_X = (215, 330)
WENSHI_CUM_X = (335, 460)
LIGONG_SCORE_X = (555, 750)
LIGONG_COUNT_X = (755, 870)
LIGONG_CUM_X = (910, 1020)

ROW_Y_TOLERANCE = 30

def assign_group(x, y):
    for name, xr in [('ws_score', WENSHI_SCORE_X), ('ws_count', WENSHI_COUNT_X),
                     ('ws_cum', WENSHI_CUM_X), ('lg_score', LIGONG_SCORE_X),
                     ('lg_count', LIGONG_COUNT_X), ('lg_cum', LIGONG_CUM_X)]:
        if xr[0] <= x <= xr[1]:
            return name
    return None

def clean_number(text):
    text = text.strip().replace(',', '').replace(' ', '')
    text = re.sub(r'[^0-9\.\-]', '', text)
    try: return int(float(text))
    except ValueError: return None

def main():
    print("Loading and doubling image...")
    img = Image.open(PNG_PATH).convert('RGB')
    w, h = img.size
    img2 = img.resize((w * 2, h * 2), Image.LANCZOS)
    print(f"Doubled size: {img2.size}")
    
    # Split into 1500px-tall sections with 200px overlap
    sw, sh = img2.size
    section_h = 1500
    overlap = 200
    sections = []
    y = 0
    while y < sh:
        sections.append(img2.crop((0, y, sw, min(y + section_h, sh))))
        y += section_h - overlap
    print(f"Split into {len(sections)} sections")
    
    ocr = PaddleOCR(use_angle_cls=True, lang='ch', show_log=False,
                    det_db_thresh=0.2, use_dilation=True)
    
    all_items = []
    for i, section in enumerate(sections):
        spath = r'C:\Users\zdz\AppData\Local\Temp\ocr_sect_%d.png' % i
        section.save(spath)
        print(f"  OCR section {i+1}/{len(sections)} ({section.size})...")
        result = ocr.ocr(spath, cls=True)
        if result and result[0]:
            y_offset = i * (section_h - overlap)
            for line in result[0]:
                box = line[0]
                text = line[1][0]
                conf = line[1][1]
                if conf < 0.5:
                    continue
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                cx = sum(xs) / len(xs)
                cy = sum(ys) / len(ys) + y_offset
                g = assign_group(cx, cy)
                if g:
                    all_items.append((cy, cx, g, text))
            print(f"    -> {len(result[0])} detections")
    
    print(f"\nTotal classified detections: {len(all_items)}")
    
    for cat_prefix, cat_display in [('ws', '文史'), ('lg', '理工')]:
        print(f"\n=== {cat_display} ===")
        
        cat_name = cat_display
        items = [(cy, cx, g, t) for cy, cx, g, t in all_items if g.startswith(cat_prefix)]
        items.sort(key=lambda x: (round(x[0] / ROW_Y_TOLERANCE), x[1]))
        
        # Group by row
        rows = []
        cur = []
        last_ry = -1000
        for cy, cx, g, t in items:
            ry = round(cy / ROW_Y_TOLERANCE)
            if cur and ry != last_ry:
                rows.append(cur)
                cur = []
            cur.append((cx, g, t))
            last_ry = ry
        if cur:
            rows.append(cur)
        
        print(f"  Rows: {len(rows)}")
        
        records = []
        for row in rows:
            s_text, cnt_text, cum_text = '', '', ''
            col_map = {'score': '', 'count': '', 'cum': ''}
            for cx, g, t in row:
                col = g.split('_')[1]
                col_map[col] += t
            
            s_text = col_map['score'].replace('以上', '').strip()
            score = clean_number(s_text)
            cnt = clean_number(col_map['count']) if col_map['count'] else 0
            cum = clean_number(col_map['cum']) if col_map['cum'] else None
            
            if score is not None and cum is not None and score < 1000:
                records.append((score, cnt, cum))
        
        # Dedup keeping highest cum
        seen = {}
        for s, c, u in records:
            if s not in seen or u > seen[s][1]:
                seen[s] = (c, u)
        sorted_items = sorted(seen.items(), key=lambda x: x[0])
        
        # Ensure monotonic cumulative (ascending with score)
        valid = []
        prev_u = 0
        for s, (c, u) in sorted_items:
            if u >= prev_u:
                valid.append((s, c, u))
                prev_u = u
        
        print(f"  Records: {len(sorted_items)}")
        if 570 in seen:
            print(f"  Score 570: cnt={seen[570][0]} cum={seen[570][1]}")
        
        # Write ALL records to CSV (not just monotonic - fix in import step)
        csv_path = r'C:\Users\zdz\AppData\Local\Temp\ocr_%s.csv' % cat_name
        with open(csv_path, 'w', encoding='utf-8') as f:
            f.write('score,count,cumulative\n')
            for s, (c, u) in sorted_items:
                f.write('%d,%d,%d\n' % (s, c, u))
        print(f"  Wrote {len(sorted_items)} records to {csv_path}")
    
    print("\nDone!")

if __name__ == '__main__':
    main()
