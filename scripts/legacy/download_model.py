"""Download OCR models"""
import urllib.request, os

model_dir = os.path.expanduser('~/.EasyOCR/model')
os.makedirs(model_dir, exist_ok=True)

urls = [
    'https://paddleocr.bj.bcebos.com/rec/ch/ch_PP-OCRv4_rec_infer.tar',
    'https://github.com/JaidedAI/EasyOCR/releases/download/v1.3/chinese_sim.zip',
]

for url in urls:
    fname = url.split('/')[-1]
    dest = os.path.join(model_dir, fname)
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        print(f'{fname}: {os.path.getsize(dest)} bytes OK')
        continue
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        data = urllib.request.urlopen(req, timeout=30).read()
        with open(dest, 'wb') as f:
            f.write(data)
        print(f'{fname}: {len(data)} bytes')
    except Exception as e:
        print(f'{fname}: {str(e)[:60]}')
