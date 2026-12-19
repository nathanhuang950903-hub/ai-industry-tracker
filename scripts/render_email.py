"""產生信件版（簡易版 v0.1，2026-12-10）：信件.html（靜態、內嵌樣式、沒有腳本）＋ 走勢圖.png。

用法：python render_email.py --run-dir "<執行資料夾>"
- 內容和 報告.html 一樣來自 報告.md 與 來源證據/，不上網、不寄信。
- 走勢圖用電腦上的 Edge 或 Chrome（無頭模式）把圖轉成 PNG；找不到瀏覽器就改用表格列出數字。
- 信件.html 裡的圖片寫成 cid:att0，寄信時把 走勢圖.png 當第 1 個「內嵌附件」，報告.html 當一般附件。
"""
from __future__ import annotations

import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_html import (  # noqa: E402
    DATE_RE, industry_name, card_of, chart_svg, glossary, inline, news_items, plain, questions, revenue_series, upcoming,
)
import re  # noqa: E402

C = {"bg": "#030b1a", "panel": "#071a33", "line": "#1d5f8f", "cyan": "#4fd8ff", "gold": "#E8B000",
     "text": "#dcecf7", "dim": "#8fb0c7", "green": "#4fe0a0", "orange": "#ffb454", "gray": "#9aa7b4"}
LINK_HINT = "想聽語音、看動畫版：打開附件「報告.html」。"
CHIP = {"c-fact": C["green"], "c-inf": C["cyan"], "c-rum": C["orange"], "c-unv": C["gray"], "c-wis": C["gold"], "c-oth": C["text"]}


def mail_inline(text: str) -> str:
    h = inline(text)
    h = re.sub(r'<span class="chip (c-\w+)">', lambda m: f'<span style="border:1px solid {CHIP[m.group(1)]};color:{CHIP[m.group(1)]};padding:0 6px;font-size:13px;white-space:nowrap">', h)
    h = h.replace('<a href=', f'<a style="color:{C["dim"]};font-size:13px" href=')
    return h


def panel(content: str, left: str = "", bg: str = "") -> str:
    """Gmail 會拿掉 body 和 <style> 的背景：每個區塊都用表格＋bgcolor 屬性＋行內 background-color 雙重指定。"""
    bg = bg or C["panel"]
    bl = f"border-left:3px solid {left};" if left else ""
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{bg}" '
            f'style="background-color:{bg};border:1px solid {C["line"]};{bl}border-collapse:separate;margin:0 0 12px 0">'
            f'<tr><td bgcolor="{bg}" style="background-color:{bg};padding:14px 16px;color:{C["text"]};font-size:15px;line-height:1.7">'
            f'{content}</td></tr></table>')


def link_button(run_dir: Path) -> str:
    """有 網頁連結.txt（報告發佈成 Claude 網頁後的網址）就放一顆按鈕；沒有就提示打開附件。"""
    f = run_dir / "網頁連結.txt"
    url = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    if url.startswith("https://claude.ai/"):
        return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-top:12px"><tr>'
                f'<td bgcolor="{C["gold"]}" style="background-color:{C["gold"]};border-radius:2px">'
                f'<a href="{html.escape(url)}" target="_blank" style="display:inline-block;padding:10px 22px;color:#03101f;font-weight:700;font-size:16px;text-decoration:none">▶ 打開動畫版＋念給我聽</a>'
                f'</td></tr></table><div style="color:{C["dim"]};font-size:13px;margin-top:6px">會在 Claude 打開（要登入你的 Claude 帳號），只有你看得到。</div>')
    return f'<div style="color:{C["dim"]};font-size:14px;margin-top:6px">{LINK_HINT}</div>'


def find_browser() -> str | None:
    cands = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    for n in ("msedge", "google-chrome", "chromium", "chrome"):
        p = shutil.which(n)
        if p:
            return p
    return None


def svg_to_png(svg: str, out: Path) -> bool:
    b = find_browser()
    if not b:
        return False
    td = tempfile.mkdtemp()
    if True:
        page = Path(td) / "c.html"
        page.write_text(f'<html><body style="margin:0;background:{C["panel"]}"><div style="width:600px">{svg}</div></body></html>', encoding="utf-8")
        try:
            subprocess.run([b, "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={Path(td) / 'p'}",
                            "--window-size=600,250", f"--screenshot={Path(td) / 'c.png'}", page.as_uri()],
                           capture_output=True, timeout=60)
            shot = Path(td) / "c.png"
            import time
            for _ in range(40):  # Edge 會先結束主程式、稍後才寫出截圖
                if shot.exists() and shot.stat().st_size > 1000:
                    time.sleep(0.3)
                    break
                time.sleep(0.5)
            if shot.exists():
                shutil.copyfile(shot, out)
        except Exception:
            pass
    shutil.rmtree(td, ignore_errors=True)
    return out.exists() and out.stat().st_size > 1000


def build(run_dir: Path) -> Path:
    md = (run_dir / "報告.md").read_text(encoding="utf-8")
    t = re.search(r"^#\s+(.+)$", md, re.M)
    title = t.group(1).strip() if t else "產業情報"
    industry = industry_name(run_dir, title)
    items = news_items(md)
    cards = [card_of(a, b) for a, b in items[:3]]
    p = []
    p.append(panel(f'<span style="color:{C["dim"]};font-size:13px"><b style="color:{C["cyan"]}">{html.escape(industry)}</b>｜每日更新</span>'))
    greet = f"早安。今天{industry}產業有 {len(items)} 件事值得你知道。" if "daily" in run_dir.name else f"你的{industry}產業入門報告：{len(items)} 個重點。"
    greet_h = html.escape(greet).replace(html.escape(industry), f'<span style="color:{C["gold"]}">{html.escape(industry)}</span>', 1)
    p.append(panel(f'<div style="font-size:22px;font-weight:700;color:#ffffff;line-height:1.4">{greet_h}</div>'
                   + link_button(run_dir), left=C["gold"]))
    for i, (tt, num, s, ch) in enumerate(cards):
        chm = re.search(r'class="chip (c-\w+)">([^<]+)<', ch)
        chip_html = f'<span style="border:1px solid {CHIP[chm.group(1)]};color:{CHIP[chm.group(1)]};padding:0 6px;font-size:13px">{chm.group(2)}</span>' if chm else ""
        p.append(panel(f'<div style="color:{C["gold"]};font-size:13px">重點 {i+1:02d}</div><div style="font-weight:700;color:#ffffff;font-size:16px">{mail_inline(tt)}</div>'
                       + (f'<div style="font-size:28px;font-weight:700;color:{C["cyan"]}">{html.escape(num)}</div>' if num else '') + f'<div style="font-size:15px;color:{C["text"]}">{html.escape(s)} {chip_html}</div>'))
    ch = chart_svg(run_dir)
    if ch:
        png = run_dir / "走勢圖.png"
        if svg_to_png(ch[1], png):
            body = f'<img src="cid:att0" width="560" alt="{html.escape(ch[0])}" style="display:block;max-width:100%">'
        else:
            r = revenue_series(run_dir)[0]
            body = "<table style='border-collapse:collapse;width:100%'>" + "".join(
                f"<tr><td style='padding:3px;border-bottom:1px solid {C['line']}'>{html.escape(k)}</td><td style='padding:3px;text-align:right;border-bottom:1px solid {C['line']}'>{float(v):,.1f}</td></tr>" for k, v in r["pts"]) + "</table>"
        p.append(panel(f'<div style="font-weight:700;color:#ffffff;margin-bottom:6px">📈 {html.escape(ch[0])}</div>{body}<div style="font-size:13px;color:{C["dim"]};margin-top:6px">{mail_inline("〔Wistock 數據〕")} {html.escape(re.sub("<span[^>]*>[^<]*</span>", "", ch[2]))}</div>'))
    else:
        p.append(panel(f'<div style="font-weight:700;color:#ffffff">📈 走勢圖</div><div style="color:{C["dim"]}">今日無資料</div>'))
    ev = upcoming(md)
    evh = "".join(f'<div style="padding:4px 0;border-bottom:1px dashed {C["line"]}"><span style="color:{C["gold"]}">{d}</span>　{html.escape(x)}</div>' for d, x in ev) or f'<div style="color:{C["dim"]}">今日無資料</div>'
    p.append(panel(f'<div style="font-weight:700;color:#ffffff;margin-bottom:6px">📅 接下來的事件</div>{evh}'))
    for tt, b in items:
        lines = "".join(f'<li style="margin:4px 0;color:{C["text"]}">{mail_inline(re.sub(r"^\s*([-*]|\d+\.)\s+", "", l))}</li>' for l in b.splitlines() if l.strip())
        p.append(panel(f'<div style="font-weight:700;color:#ffffff">{mail_inline(tt)}</div><ul style="padding-left:18px;margin:6px 0;color:{C["text"]}">{lines}</ul>'))
    gl = glossary(md)
    if gl:
        p.append(panel(f'<b style="color:#ffffff">名詞小幫手</b>　{mail_inline(gl)}', left=C["gold"]))
    qs = questions(md)
    if qs:
        p.append(panel(f'<div style="font-weight:700;color:#ffffff;margin-bottom:6px">把這 3 題拿去問 Wistock AI</div>' + "".join(f"<div style='padding:4px 0;color:{C['text']}'>{i+1}. {html.escape(q)}</div>" for i, q in enumerate(qs))))
    p.append(panel(f'<div style="color:{C["gold"]};text-align:center">本內容為資訊整理，不構成投資建議；符合條件不等於推薦。</div>'))
    font = "'Noto Sans TC','Microsoft JhengHei','PingFang TC',sans-serif"
    doc = (f'<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="color-scheme" content="dark"><title>{html.escape(title)}</title></head>'
           f'<body bgcolor="{C["bg"]}" style="margin:0;padding:0;background-color:{C["bg"]}">'
           f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{C["bg"]}" style="background-color:{C["bg"]}"><tr><td align="center" bgcolor="{C["bg"]}" style="background-color:{C["bg"]};padding:16px 8px">'
           f'<table role="presentation" width="640" cellpadding="0" cellspacing="0" border="0" bgcolor="{C["bg"]}" style="width:100%;max-width:640px;background-color:{C["bg"]};font-family:{font};color:{C["text"]}"><tr><td bgcolor="{C["bg"]}" style="background-color:{C["bg"]}">'
           + "".join(p) + "</td></tr></table></td></tr></table></body></html>")
    out = run_dir / "信件.html"
    out.write_text(doc, encoding="utf-8")
    return out


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    rd = Path(ap.parse_args().run_dir)
    if not (rd / "報告.md").exists():
        print("找不到 報告.md")
        sys.exit(1)
    print(build(rd))
