"""OCR image to JSON blocks. Called by data_maintenance.py via subprocess with OCR venv.

Usage: python ocr_runner.py <image_path>

Outputs JSON array of {text, conf, cx, cy} blocks to stdout.
"""
import sys, json
import numpy as np
from PIL import Image, ImageEnhance
from paddleocr import PaddleOCR

ocr = PaddleOCR(use_angle_cls=False, lang='ch', show_log=False)

path = sys.argv[1]
img = Image.open(path).convert('L')
img = ImageEnhance.Contrast(img).enhance(2.0)
img = ImageEnhance.Sharpness(img).enhance(3.0)
res = ocr.ocr(np.array(img), cls=False)

blocks = []
for r in (res[0] or []):
    blocks.append({
        'text': r[1][0], 'conf': r[1][1],
        'cx': round((r[0][0][0] + r[0][2][0]) / 2),
        'cy': round((r[0][0][1] + r[0][2][1]) / 2),
    })
json.dump(blocks, sys.stdout, ensure_ascii=False)
