"""網址把關：打開任何網頁前、以及每次重新導向時都檢查。

只放行：HTTPS、標準連接埠、網域在允許名單內、而且不是本機或內部網路位址。
允許名單 = references/可連線網域.txt ＋ 白名單檔案裡寫出的網址 ＋ 使用者自己同意的 <資料夾>/允許網站.txt
"""
from __future__ import annotations

import ipaddress
import re
import socket
import urllib.request
from urllib.parse import urljoin, urlsplit

from common import SKILL_DIR, UA, default_base


class BlockedURL(Exception):
    """網址不符合規則，沒有連線。"""


def _read_domains(path) -> set[str]:
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        host = line.split("#", 1)[0].strip().lower().strip(".")
        if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host):
            out.add(host)
    return out


def allowed_domains() -> set[str]:
    refs = SKILL_DIR / "references"
    out = _read_domains(refs / "可連線網域.txt") | _read_domains(default_base() / "允許網站.txt")
    for f in [refs / "來源白名單_共用.md", *sorted((refs / "產業").glob("*.md"))]:
        if f.exists():
            for host in re.findall(r"https://([A-Za-z0-9.-]+)", f.read_text(encoding="utf-8")):
                out.add(re.sub(r"^www\.", "", host.lower().strip(".")))
    return out


def check_url(url: str, extra: tuple[str, ...] = ()) -> str:
    """合格就回傳網址，不合格丟出 BlockedURL。"""
    try:
        p = urlsplit(url)
        host, port = (p.hostname or "").lower().rstrip("."), p.port
    except ValueError:
        raise BlockedURL("網址格式不正確") from None
    if p.scheme != "https":
        raise BlockedURL("只能打開 https:// 開頭的網址")
    if p.username or p.password or port not in (None, 443):
        raise BlockedURL("網址含有帳號密碼或特殊連接埠")
    if not any(host == d or host.endswith("." + d) for d in allowed_domains() | set(extra)):
        raise BlockedURL(f"網域 {host} 不在允許名單")
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise BlockedURL(f"查不到網域 {host}") from None
    for info in infos:
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise BlockedURL(f"網域 {host} 指向本機或內部網路")
    return url


class _Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, extra: tuple[str, ...]):
        self.extra = extra

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urljoin(req.full_url, newurl)
        try:
            check_url(target, self.extra)
        except BlockedURL as e:
            raise BlockedURL(f"重新導向到 {target[:200]}：{e}") from None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def safe_open(url: str, timeout: int = 30, headers: dict | None = None, extra: tuple[str, ...] = ()):
    check_url(url, extra)
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    return urllib.request.build_opener(_Redirect(extra)).open(req, timeout=timeout)
