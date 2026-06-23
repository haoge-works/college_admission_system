"""
高考志愿填报专家 Skill — 可直接被 opencode 加载

加载方式:
  1. 在 opencode 会话中使用 skill 工具加载
  2. 或: 将此目录设置为 opencode 的插件路径

依赖于后端 API (http://localhost:8000)，需先启动 start_server.py
"""

import os
import json
import subprocess
from pathlib import Path

SKILL_NAME = "college-admission-expert"
SKILL_VERSION = "1.0.0"
SKILL_DESCRIPTION = "高考志愿填报专家 — 基于云南省2023-2025年真实录取数据(19,739条)，提供院校查询、志愿验证、录取模拟和专业推荐"

PLUGIN_DIR = Path(__file__).parent / ".claude-plugin"
PLUGIN_JSON = PLUGIN_DIR / "plugin.json"
SKILL_MD = PLUGIN_DIR / "skills" / "college_admission.md"


def load_skill_prompt() -> str:
    """返回完整的 Skill 系统提示词"""
    md = SKILL_MD.read_text(encoding="utf-8") if SKILL_MD.exists() else "(prompt file missing)"
    return md


def check_api_status() -> dict:
    """检查后端 API 是否运行"""
    try:
        import httpx
        r = httpx.get("http://localhost:8089/health", timeout=3)
        if r.status_code == 200:
            return {"status": "online", "data": r.json()}
        return {"status": "error", "message": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"status": "offline", "message": str(e)}


def get_system_info() -> dict:
    """获取系统数据统计"""
    try:
        import httpx
        c = httpx.Client(base_url="http://localhost:8089", timeout=5)

        colleges = c.get("/colleges")
        colleges_count = len(colleges.json()) if colleges.status_code == 200 else 0

        toudang_2023 = c.get("/toudang-lines?year=2023")
        t2023 = len(toudang_2023.json()) if toudang_2023.status_code == 200 else 0

        toudang_2024 = c.get("/toudang-lines?year=2024")
        t2024 = len(toudang_2024.json()) if toudang_2024.status_code == 200 else 0

        supp_2024 = c.get("/supplementary?year=2024")
        s2024 = len(supp_2024.json()) if supp_2024.status_code == 200 else 0

        supp_2025 = c.get("/supplementary?year=2025")
        s2025 = len(supp_2025.json()) if supp_2025.status_code == 200 else 0

        return {
            "colleges": colleges_count,
            "toudang_lines": {"2023": t2023, "2024": t2024},
            "supplementary": {"2024": s2024, "2025": s2025},
            "total_records": t2023 + t2024 + s2024 + s2025,
        }
    except Exception as e:
        return {"error": str(e)}


def get_manifest() -> dict:
    """返回 Skill 清单"""
    return {
        "name": SKILL_NAME,
        "version": SKILL_VERSION,
        "description": SKILL_DESCRIPTION,
        "plugin": {
            "path": str(PLUGIN_JSON),
            "exists": PLUGIN_JSON.exists(),
        },
        "api_status": check_api_status(),
        "system_info": get_system_info(),
    }


def start_api():
    """启动 API 服务"""
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "start_server.py")
    if os.path.exists(script):
        subprocess.Popen(["python", script], creationflags=subprocess.CREATE_NO_WINDOW)
        return "API 服务启动中..."
    return "start_server.py 未找到"


if __name__ == "__main__":
    import sys

    if "--manifest" in sys.argv:
        print(json.dumps(get_manifest(), ensure_ascii=False, indent=2))
    elif "--prompt" in sys.argv:
        print(load_skill_prompt())
    elif "--start" in sys.argv:
        print(start_api())
    elif "--info" in sys.argv:
        info = get_system_info()
        status = check_api_status()
        print(f"API 状态: {status['status']}")
        print(f"数据概览: {json.dumps(info, ensure_ascii=False)}")
    else:
        print(f"高考志愿填报专家 Skill v{SKILL_VERSION}")
        print(f"数据: {get_system_info()}")
        print(f"API: {check_api_status()}")
