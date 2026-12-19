"""安裝後自我檢查：版本、檔案齊全、Python、資料夾可寫、中文讀寫、Codex、Gemini 金鑰（只回報有無）。

用法：<python 執行方式> setup_check.py [--json] [--online]
  --online：另外連一次證交所 OpenAPI，確認網路可用（不傳送個人資料）。
結束代碼：0 = 可以開始；1 = 有必要項目沒通過。2026-12-10 起搜尋改用 Claude 內建網路搜尋，Gemini 金鑰不再必備。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys

from common import SKILL_DIR, default_base, force_utf8_stdio, get_api_key

REQUIRED = [
    "SKILL.md", "VERSION", "references/來源白名單_共用.md", "references/可連線網域.txt", "references/提示詞.md",
    "references/審查指示.md", "references/安裝引導.md", "references/Wistock_MCP.md",
    *(f"scripts/{n}.py" for n in ("common", "url_guard", "fetch_page", "tw_openapi", "new_run", "codex_review",
                                  "gemini_review", "finalize_run", "make_voice", "render_html", "render_email")),
]


def skill_version() -> str:
    f = SKILL_DIR / "VERSION"
    return f.read_text(encoding="utf-8").strip() if f.exists() else "不明"


def check_write() -> str | None:
    """在資料夾寫一個中文測試檔再讀回來，最後刪掉。成功回傳 None。"""
    f = default_base() / ".寫入測試.txt"
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("中文測試：產業追蹤", encoding="utf-8")
        ok = f.read_text(encoding="utf-8") == "中文測試：產業追蹤"
        f.unlink()
        return None if ok else "中文讀回來不一樣"
    except OSError as e:
        return f"{type(e).__name__}：{e}"


def check_online() -> str | None:
    from url_guard import safe_open

    try:
        with safe_open("https://openapi.twse.com.tw/v1/opendata/t187ap03_L", timeout=30) as r:
            return None if r.status == 200 else f"HTTP {r.status}"
    except Exception as e:  # noqa: BLE001
        from common import network_hint
        return f"{type(e).__name__}：{e}｜{network_hint(e)}" if "CERTIFICATE" in str(e) else f"{type(e).__name__}：{e}"


def check_codex() -> dict:
    exe = shutil.which("codex")
    if not exe:
        return {"installed": False, "logged_in": False, "detail": "找不到 codex 指令"}
    try:
        out = subprocess.run(
            [exe, "login", "status"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30,
        )
        text = (out.stdout + out.stderr).strip()
        logged = out.returncode == 0 and "not logged" not in text.lower()
        return {"installed": True, "logged_in": logged, "detail": text[:200]}
    except Exception as e:  # noqa: BLE001
        return {"installed": True, "logged_in": False, "detail": f"無法確認登入狀態：{e}"}


def main() -> int:
    force_utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--online", action="store_true")
    args = ap.parse_args()

    py_ok = sys.version_info >= (3, 9)
    missing = [p for p in REQUIRED if not (SKILL_DIR / p).exists()]
    write_error = check_write()
    online_error = check_online() if args.online else None
    ok = py_ok and not missing and not write_error and not online_error
    codex = check_codex()
    has_key = get_api_key() is not None
    result = {
        "ok": ok,
        "version": skill_version(),
        "missing_files": missing,
        "write_error": write_error,
        "online_error": online_error,
        "python": {"version": sys.version.split()[0], "ok": py_ok, "executable": sys.executable},
        "codex": codex,
        "gemini_key_set": has_key,
        "platform": sys.platform,
        "base_dir": str(default_base()),
        "reviewer": "codex" if codex["installed"] and codex["logged_in"] else "claude-subagent",
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"工具包版本：{skill_version()}")
        print("檔案：齊全" if not missing else "檔案：缺少 " + "、".join(missing) + " → 請重新下載安裝")
        print(f"Python {result['python']['version']}：{'OK' if py_ok else '版本太舊，需要 3.9 以上'}")
        if codex["installed"] and codex["logged_in"]:
            print("Codex：已安裝並登入 → 第 2 步審查用 Codex")
        elif codex["installed"]:
            print("Codex：已安裝但未登入 → 先用 Claude 分身審查；想用 Codex 請執行 codex login")
        else:
            print("Codex：未安裝 → 先用 Claude 分身審查（可選擇安裝 Codex）")
        print(f"Gemini 金鑰：{'已設定（選用）' if has_key else '未設定（選用：有的話多一個 Gemini 審查員和 AI 語音）'}")
        print(f"作業系統：{'Windows' if sys.platform.startswith('win') else 'macOS' if sys.platform == 'darwin' else sys.platform}")
        print(f"Python 完整路徑：{sys.executable}")
        print(f"資料夾：{default_base()}（{'可以寫入，中文正常' if not write_error else '寫入失敗，' + write_error}）")
        if args.online:
            print("網路：可以連到證交所" if not online_error else f"網路：連不到證交所（{online_error}）")
        print("結果：可以開始" if ok else "結果：有項目沒通過，請先處理上面的問題")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
