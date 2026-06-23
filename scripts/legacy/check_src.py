import os

base = r'E:\高考数据收�?
for sub in os.listdir(base):
    subpath = os.path.join(base, sub)
    print(f'\n=== {sub} ===')
    if os.path.isdir(subpath):
        for f in os.listdir(subpath):
            fp = os.path.join(subpath, f)
            sz = os.path.getsize(fp) if os.path.isfile(fp) else 0
            print(f'  {f} ({sz} bytes)')
    else:
        print(f'  (file, {os.path.getsize(subpath)} bytes)')

