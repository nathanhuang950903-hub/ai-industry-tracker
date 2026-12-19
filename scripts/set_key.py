"""（選用）把 Gemini 金鑰存到自己的電腦。請使用者自己在終端機執行；輸入時畫面不會顯示。

用法：<python> set_key.py          存金鑰（會覆蓋舊的）
      <python> set_key.py --remove  移除金鑰
存放位置：Windows＝使用者環境變數 GEMINI_API_KEY；macOS／Linux＝~/.config/industry-tracker/gemini_key（只有自己能讀）。
兩種都是未加密的存法：共用電腦請不要存。
"""
from __future__ import annotations

import getpass
import os
import re
import sys

from common import KEY_FILE, force_utf8_stdio


def save(value: str | None) -> None:
    if sys.platform.startswith("win"):
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            if value:
                winreg.SetValueEx(k, "GEMINI_API_KEY", 0, winreg.REG_SZ, value)
            else:
                try:
                    winreg.DeleteValue(k, "GEMINI_API_KEY")
                except FileNotFoundError:
                    pass
        return
    if not value:
        KEY_FILE.unlink(missing_ok=True)
        return
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value)
    os.chmod(KEY_FILE, 0o600)


def main() -> int:
    force_utf8_stdio()
    if "--remove" in sys.argv[1:]:
        save(None)
        print("已移除這支程式存的金鑰。")
        return 0
    if not sys.stdin.isatty():
        print("請自己打開終端機執行這支程式，不要由 AI 代為輸入。")
        return 2
    value = getpass.getpass("貼上 Gemini 金鑰後按 Enter（畫面不會顯示）：").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{20,200}", value):
        print("看起來不是完整的金鑰，沒有儲存。請重新複製一次。")
        return 1
    save(value)
    print("已儲存。請完全關掉 Claude 再打開。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
