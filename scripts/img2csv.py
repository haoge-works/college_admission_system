"""
图片表格识别 → CSV 输出。

用法:
    python scripts/img2csv.py 截图.png
    python scripts/img2csv.py 截图.png --output data.csv
"""

import sys
import os
import argparse


def main():
    parser = argparse.ArgumentParser(description="图片表格识别 → CSV")
    parser.add_argument("image", help="图片文件路径")
    parser.add_argument("--output", "-o", help="输出 CSV 路径（默认打印到终端）")
    args = parser.parse_args()

    if not os.path.exists(args.image):
        print(f"文件不存在: {args.image}")
        sys.exit(1)

    import easyocr
    reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)

    result = reader.readtext(args.image, paragraph=False)

    # 收集所有识别结果，按Y坐标分组（行）
    rows = {}
    for box, text, score in result:
        if score < 0.3:
            continue
        y_center = (box[0][1] + box[2][1]) / 2
        x_center = (box[0][0] + box[1][0]) / 2
        row_key = round(y_center / 20) * 20
        if row_key not in rows:
            rows[row_key] = []
        rows[row_key].append((x_center, text))

    if not rows:
        print("未识别到文字")
        return

    sorted_rows = []
    for y in sorted(rows.keys()):
        cells = sorted(rows[y], key=lambda c: c[0])
        sorted_rows.append([c[1] for c in cells])

    header = sorted_rows[0]
    data_rows = sorted_rows[1:]

    csv_lines = [",".join(f'"{h}"' for h in header)]
    for row in data_rows:
        padded = row[:len(header)]
        while len(padded) < len(header):
            padded.append("")
        csv_lines.append(",".join(f'"{c}"' for c in padded))

    csv_content = "\n".join(csv_lines)

    if args.output:
        with open(args.output, "w", encoding="utf-8-sig") as f:
            f.write(csv_content)
        print(f"已保存: {args.output} ({len(data_rows)} 行)")
    else:
        print(csv_content)


if __name__ == "__main__":
    main()
