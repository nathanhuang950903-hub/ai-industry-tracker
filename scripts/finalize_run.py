"""第 3 步收尾：檢查亂碼、審查意見、免責聲明與合規用語，再把報告的 SHA256 寫進審查紀錄。

用法：<python> finalize_run.py --run-dir <執行資料夾> [--checked]
  --checked：列出的可疑句子都逐句看過、確定沒有投資建議時才加。關鍵字只能抓明顯的問題，不能取代審查。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys

from common import checked_run_dir, force_utf8_stdio, now_iso

ADVICE = re.compile(r"值得買|值得投資|建議(買|賣|加碼|減碼|布局|進場|出場|持有)|(買進|賣出|加碼|減碼)(評等|建議|時機|訊號)"
                    r"|推薦(買|個股|股票|標的|哪)|逢低(買|布局|承接)|哪(支|檔|一檔|幾檔).{0,6}(買|推薦)|必買|穩賺|上車")
TARGET_OK = re.compile(r"〔市場預期(／傳聞)?〕.{1,40}報告（[^）]*\d[^）]*）指出目標價\s*[\d,.]+\s*元")
DISCLAIMER = "不構成投資建議"


def suspicious(text: str) -> list[str]:
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if ADVICE.search(line):
            out.append(f"第 {n} 行｜可能是投資建議｜{line.strip()[:80]}")
        if "目標價" in line and (not TARGET_OK.search(line) or re.search(r"現價|現在股價|目前股價|收盤價", line)):
            out.append(f"第 {n} 行｜目標價格式不符｜{line.strip()[:80]}")
    return out


def main() -> int:
    force_utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--checked", action="store_true", help="可疑句子已逐句確認")
    args = ap.parse_args()
    d = checked_run_dir(args.run_dir)
    report, log = d / "報告.md", d / "審查紀錄.md"
    if not report.exists() or not log.exists():
        print("缺少 報告.md 或 審查紀錄.md")
        return 1
    text = report.read_text(encoding="utf-8")
    bad = text.count("�")
    if bad:
        print(f"⚠ 報告裡有 {bad} 個亂碼字元，請先修正")
        return 1
    if not any(f.stat().st_size for f in d.glob("審查_*.md")):
        print("找不到獨立審查的意見（審查_codex.md／審查_gemini.md／審查_claude.md），第 2 步還沒完成")
        return 1
    if DISCLAIMER not in text:
        print(f"報告缺少免責聲明（要有「{DISCLAIMER}」）")
        return 1
    hits = suspicious(text)
    if hits:
        print("⚠ 這些句子要修改，或逐句確認沒有問題：\n" + "\n".join(hits))
        if not args.checked:
            print("修好再跑一次；確認不是投資建議才加 --checked。")
            return 1
    digest = hashlib.sha256(report.read_bytes()).hexdigest()
    with log.open("a", encoding="utf-8") as f:
        f.write(f"\n\n---\n報告 SHA256：{digest}\n定稿時間：{now_iso()}\n")
        if hits:
            f.write("人工確認過的可疑句子：\n" + "\n".join(f"- {h}" for h in hits) + "\n")
    print(f"完成。報告 SHA256：{digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
