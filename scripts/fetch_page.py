"""讀一個網頁（例如中央社列表頁、公司投資人關係頁），存純文字證據並記錄 HTTP 狀態與讀取時間。

只能打開允許名單裡的 HTTPS 網址（見 url_guard.py）；不在名單內會停下來，結束代碼 4。
遇到防機器人驗證（例如 "Just a moment..."）只回報，請使用者手動下載，不嘗試繞過。

用法：<python> fetch_page.py --run-dir <執行資料夾> <網址> [--links]
  --links：讀列表頁時，另外列出頁面上的「標題＋文章網址」（同網站的連結），存進同一份證據，方便下一步打開原文。
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.error

from common import (append_evidence_index, checked_run_dir, evidence_dir, force_utf8_stdio,
                    now_iso, print_untrusted, unique_path, write_text)
from url_guard import BlockedURL, safe_open


def to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def extract_links(raw: str, base: str) -> list[tuple[str, str]]:
    from urllib.parse import urljoin, urlparse
    host = urlparse(base).netloc
    seen, out = set(), []
    for href, inner in re.findall(r'(?is)<a\s[^>]*?href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', raw):
        title = to_text(inner)
        url = urljoin(base, html.unescape(href.strip()))
        if len(title) < 8 or urlparse(url).netloc != host or url in seen:
            continue
        seen.add(url)
        out.append((title[:120], url))
    return out[:80]


def decode(body: bytes, header_charset: str | None) -> str:
    """編碼依序看：HTTP 標頭 → 網頁裡的 charset → UTF-8 → Big5。"""
    m = re.search(rb"charset=[\"']?([A-Za-z0-9_-]+)", body[:3000])
    for enc in (header_charset, m.group(1).decode("ascii") if m else None, "utf-8", "cp950"):
        if enc:
            try:
                return body.decode(enc)
            except (LookupError, UnicodeDecodeError):
                continue
    return body.decode("utf-8", errors="replace")


def main() -> int:
    force_utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--links", action="store_true", help="另外列出頁面上的標題＋文章網址")
    args = ap.parse_args()

    checked_run_dir(args.run_dir)
    entry = {"type": "page", "url": args.url, "at": now_iso()}
    try:
        with safe_open(args.url) as r:
            raw = decode(r.read(), r.headers.get_content_charset())
            entry.update(final_url=r.geturl(), http_status=r.status)
    except BlockedURL as e:
        entry.update(error=f"沒有打開：{e}")
        append_evidence_index(args.run_dir, entry)
        print(f"沒有打開這個網址：{e}")
        print("如果是公司官網，先問使用者同不同意，再把網域加進 <資料夾>/允許網站.txt。不要自己加。")
        return 4
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        entry.update(final_url=args.url, http_status=e.code)
    except Exception as e:  # noqa: BLE001
        entry.update(error=str(e)[:200])
        append_evidence_index(args.run_dir, entry)
        print(f"讀取失敗：{entry['error']}")
        return 1

    blocked = "Just a moment" in raw[:5000] or "cf-challenge" in raw[:5000]
    entry["blocked_by_bot_check"] = blocked
    if blocked:
        append_evidence_index(args.run_dir, entry)
        print("⚠ 這個網站有防機器人驗證，AI 讀不到。請使用者用瀏覽器手動下載後交給 AI（不要嘗試繞過）。")
        return 3

    text = to_text(raw)
    links_txt = ""
    if args.links:
        links = extract_links(raw, entry["final_url"])
        entry["links"] = len(links)
        links_txt = "\n\n=== 頁面上的文章連結（標題｜網址） ===\n" + "\n".join(f"{t}｜{u}" for t, u in links)
    out = unique_path(evidence_dir(args.run_dir) / "網頁.txt")
    write_text(out, f"網址：{args.url}\n最終網址：{entry['final_url']}\nHTTP：{entry['http_status']}\n讀取時間：{entry['at']}\n\n{text}{links_txt}")
    entry["file"] = out.name
    append_evidence_index(args.run_dir, entry)
    print(f"HTTP {entry['http_status']}，存於 {out}")
    print_untrusted(text[:3000] + links_txt[:6000])
    return 0 if entry["http_status"] == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
