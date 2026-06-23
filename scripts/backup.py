"""一键备份项目代码 + 数据库，排除虚拟环境/缓存/爬虫数据。"""
import os
import sys
import zipfile
import time
import glob
import argparse

# ── 项目根目录 ──
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUTPUT = os.path.join(PROJECT_ROOT, "backups")
DEFAULT_KEEP = 5

# ── 排除规则 ──
EXCLUDE_DIRS = {
    "ocr_env",
    "daily_reports",
    "raw",
    "uploads",
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".claude",
    "backups",
    "v",
    "node_modules",
}
EXCLUDE_FILES = {
    "data\\admission.db.bak",
    "server.log",
    "tmp_out2.txt",
    "article_sample.bin",
    "launch.py",
    "test_maintenance.py",
}
EXCLUDE_EXTS = {".pyc", ".pyo", ".log"}


def _should_include(path: str, rel: str) -> bool:
    parts = rel.split(os.sep)
    for p in parts:
        if p in EXCLUDE_DIRS:
            return False
    for exclude_file in EXCLUDE_FILES:
        if rel == exclude_file or rel.startswith(exclude_file + os.sep):
            return False
    _, ext = os.path.splitext(rel)
    if ext in EXCLUDE_EXTS:
        return False
    return True


def collect_files(root: str) -> list[tuple[str, str]]:
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        # Skip excluded directories by pruning dirnames in-place
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            rel = os.path.join(rel_dir, fn) if rel_dir != "." else fn
            if _should_include(os.path.join(dirpath, fn), rel):
                files.append((os.path.join(dirpath, fn), rel))
    return files


def get_existing_backups(output_dir: str) -> list[str]:
    pattern = os.path.join(output_dir, "backup_*.zip")
    backups = glob.glob(pattern)
    backups.sort(key=os.path.getmtime, reverse=True)
    return backups


def clean_old_backups(output_dir: str, keep: int):
    backups = get_existing_backups(output_dir)
    if len(backups) <= keep:
        return
    for old in backups[keep:]:
        try:
            os.remove(old)
            print(f"  删除旧备份: {os.path.basename(old)}")
        except OSError as e:
            print(f"  删除失败 {os.path.basename(old)}: {e}")


def create_backup(output_dir: str, keep: int) -> str:
    os.makedirs(output_dir, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    zip_name = f"backup_{timestamp}.zip"
    zip_path = os.path.join(output_dir, zip_name)

    print(f"扫描项目文件 ({PROJECT_ROOT}) ...")
    all_files = collect_files(PROJECT_ROOT)
    total = 0
    db_size = 0

    print(f"压缩到 {zip_path}")
    print(f"共 {len(all_files)} 个文件 ...")

    t0 = time.perf_counter()

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, (abs_path, rel_path) in enumerate(all_files):
            zf.write(abs_path, rel_path)
            size = os.path.getsize(abs_path)
            total += size
            if rel_path == "data\\admission.db" or rel_path == "data/admission.db":
                db_size = size

    elapsed = time.perf_counter() - t0
    final_size = os.path.getsize(zip_path)

    print(f"\n完成！")
    print(f"  ZIP: {zip_name}")
    print(f"  原始大小: {total/1024/1024:.1f} MB (其中数据库 {db_size/1024/1024:.1f} MB)")
    print(f"  压缩后:   {final_size/1024/1024:.1f} MB")
    print(f"  耗时:     {elapsed:.1f}s")

    clean_old_backups(output_dir, keep)

    return zip_path


def main():
    parser = argparse.ArgumentParser(description="一键备份项目代码 + 数据库")
    parser.add_argument("--dir", default=DEFAULT_OUTPUT,
                        help=f"备份输出目录（默认: {DEFAULT_OUTPUT}）")
    parser.add_argument("--keep", type=int, default=DEFAULT_KEEP,
                        help=f"保留最新 N 个备份（默认: {DEFAULT_KEEP}）")
    args = parser.parse_args()

    create_backup(os.path.abspath(args.dir), args.keep)


if __name__ == "__main__":
    main()
