import os

base = r'E:\高考数据收�?
for sub in sorted(os.listdir(base)):
    sp = os.path.join(base, sub)
    if not os.path.isdir(sp):
        continue
    print(f'\n=== {sub} ===')
    for f in sorted(os.listdir(sp)):
        if f.endswith('.pdf') and '普高录取日报' in f:
            print(f'  {f}')

