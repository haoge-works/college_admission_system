"""
OCR test on the screenshot - extract Yunnan Finance 2025 major scores
"""
import sys, os, json

# Use the venv python interpreter
venv_python = r"E:\python_work\xuexienv\Scripts\python.exe"

img_path = r"E:\Download\屏幕截图_20-5-2026_211553_zlxt.ynufe.cloud.jpeg"

script = """
import easyocr, json
reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
results = reader.readtext('""" + img_path + """', detail=1, paragraph=False)
# Print all recognized text with coordinates
for r in results:
    bbox, text, conf = r
    print(f'{conf:.2f}\\t{bbox[0][0]:.0f},{bbox[0][1]:.0f}\\t{text}')
"""

import subprocess
proc = subprocess.run([venv_python, '-c', script], capture_output=True, text=True, timeout=120)
print(proc.stdout)
if proc.stderr:
    err = proc.stderr[:1000]
    print('STDERR:', err)
