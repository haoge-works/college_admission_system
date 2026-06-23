import os, shutil

src = r'E:\高考数据收�?
dst = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'daily_reports')
os.makedirs(dst, exist_ok=True)

for fname in os.listdir(src):
    src_path = os.path.join(src, fname)
    if os.path.isfile(src_path) and fname.endswith('.pdf'):
        dst_path = os.path.join(dst, fname)
        shutil.copy2(src_path, dst_path)
        print(f'Copied: {fname}')

