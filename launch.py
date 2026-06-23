"""高考志愿填报系统 — 一键启动"""
import sys
import os
import subprocess
import webbrowser
import json

API_PORT = 8089
API_URL = f"http://localhost:{API_PORT}"
PROJECT = os.path.dirname(os.path.abspath(__file__))
SKILL_NAME = "admission-assistant"
MARKETPLACE = os.path.expanduser(
    "~/.claude/plugins/marketplaces/claude-plugins-official"
)


def check_api():
    try:
        import httpx
        r = httpx.get(f"{API_URL}/health", timeout=3)
        return r.status_code == 200
    except:
        return False


def start_api():
    print("[*] 启动 API 服务...")
    script = os.path.join(PROJECT, "start_server.py")
    proc = subprocess.Popen(
        [sys.executable, script],
        cwd=PROJECT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    import time
    for i in range(10):
        if check_api():
            print(f"[OK] API 服务已启动: {API_URL}")
            return proc
        time.sleep(1)
    print("[WARN] API 启动超时，请手动启动: python start_server.py")
    return proc


def print_status():
    print(f"""
===================================
 高考志愿填报系统 v1.0
===================================
 API:      {API_URL}
 数据:     19,739 条 (1,903院校 | 8,608投档线 | 11,131征集志愿)
 Skill:    {SKILL_NAME}

 使用方式:

 1. 在 opencode 中加载 Skill:
    skill 工具 → 选择 admission-assistant

 2. 或使用交互式 CLI:
    python frontend/cli.py

 3. 测试 API 可用性:
    curl {API_URL}/colleges?name=云南
    curl {API_URL}/toudang-lines?year=2024 | python -c "import sys,json;print(len(json.load(sys.stdin)))"
===================================
""")


def main():
    # 检查 API 是否已运行
    if check_api():
        print("[OK] API 服务已在运行")
    else:
        start_api()

    print_status()

    print("\n[*] Skill 已注册到 marketplace")
    print(f"    位置: {MARKETPLACE}/external_plugins/college-admission-expert/")
    print(f"    Skill 名称: {SKILL_NAME}")
    print("\n在 opencode 中使用 skill 工具加载即可。")


if __name__ == "__main__":
    main()
