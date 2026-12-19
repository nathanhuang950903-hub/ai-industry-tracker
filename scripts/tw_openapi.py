"""讀證交所／櫃買中心 OpenAPI（官方結構化資料），原始回應存成證據。

用法：
  <python> tw_openapi.py --run-dir <執行資料夾> --dataset twse_monthly_revenue [--codes 2330,2303]
  <python> tw_openapi.py --list
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

from common import (network_hint, UA, append_evidence_index, evidence_dir, force_utf8_stdio,
                    now_iso, unique_path, write_json)

DATASETS = {
    "twse_monthly_revenue": ("上市公司每月營業收入彙總表", "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"),
    "tpex_monthly_revenue": ("上櫃公司每月營業收入彙總表", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"),
    "twse_company_profile": ("上市公司基本資料", "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"),
    # 2026-12-02 加：給「Wistock 數字和證交所比對」用（見 references/來源白名單_共用.md）
    "twse_daily_quotes": ("上市個股日成交資訊（收盤價、成交量）", "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"),
    "twse_pe_ratio": ("上市個股本益比、殖利率、股價淨值比", "https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL"),
    "twse_income_statement": ("上市公司綜合損益表（一般業，單位：千元）", "https://openapi.twse.com.tw/v1/opendata/t187ap06_L_ci"),
    "tpex_daily_quotes": ("上櫃個股收盤行情", "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"),
    "tpex_pe_ratio": ("上櫃個股本益比、殖利率、股價淨值比", "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis"),
    # 2026-12-03 加：三大法人買賣超（單位：股）。上市的不在 OpenAPI，改讀證交所網站的「三大法人買賣超日報」。
    "twse_institutional": ("上市個股三大法人買賣超日報（單位：股）",
                           "https://www.twse.com.tw/rwd/zh/fund/T86?selectType=ALLBUT0999&response=json"),
    "tpex_institutional": ("上櫃個股三大法人買賣超日報（單位：股）", "https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading"),
}
# 這些資料集可以用 --date 指定日期（YYYYMMDD）；不指定就是證交所最新一天。
DATED = {"twse_institutional"}


def _to_rows(payload):
    """OpenAPI 直接回傳清單；證交所網站回傳 {stat, date, fields, data}，轉成和 OpenAPI 一樣的清單。"""
    if isinstance(payload, list):
        return payload, None
    if payload.get("stat") != "OK":
        raise ValueError(f"證交所回應：{payload.get('stat')}（可能是假日、還沒公布或日期錯誤）")
    fields = [f.strip() for f in payload.get("fields", [])]
    rows = [{k: (v.strip() if isinstance(v, str) else v) for k, v in zip(fields, r)} for r in payload.get("data", [])]
    for x in rows:
        x["資料日期"] = payload.get("date")
        if "證券代號" in x:
            x["公司代號"] = x["證券代號"]
    return rows, payload.get("date")


def main() -> int:
    force_utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir")
    ap.add_argument("--dataset", choices=sorted(DATASETS))
    ap.add_argument("--codes", default="", help="只保留這些公司代號，逗號分隔")
    ap.add_argument("--date", default="", help="只有 twse_institutional 用：YYYYMMDD")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list or not args.dataset:
        for k, (name, url) in DATASETS.items():
            print(f"{k}: {name} {url}")
        return 0
    if not args.run_dir:
        print("需要 --run-dir", file=sys.stderr)
        return 2

    name, url = DATASETS[args.dataset]
    if args.date:
        if args.dataset not in DATED or not (len(args.date) == 8 and args.date.isdigit()):
            print("--date 只能用在 twse_institutional，格式 YYYYMMDD", file=sys.stderr)
            return 2
        url = f"{url}&date={args.date}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status = r.status
            try:
                rows, _ = _to_rows(json.loads(r.read().decode("utf-8-sig")))
            except ValueError as e:
                print(f"{name}：{e}", file=sys.stderr)
                return 1
    except (urllib.error.URLError, OSError) as e:
        print(f"{name}：讀不到官方資料。{network_hint(e)}", file=sys.stderr)
        print("可以改讀公開資訊觀測站，或把這部分標〔無法查證〕。", file=sys.stderr)
        return 3

    codes = {c.strip() for c in args.codes.split(",") if c.strip()}
    if codes:
        rows = [x for x in rows
                if str(x.get("公司代號") or x.get("SecuritiesCompanyCode") or x.get("Code") or "").strip() in codes]

    out = unique_path(evidence_dir(args.run_dir) / f"openapi_{args.dataset}.json")
    write_json(out, {"dataset": name, "url": url, "http_status": status, "fetched_at": now_iso(),
                     "count": len(rows), "rows": rows})
    append_evidence_index(args.run_dir, {"type": "openapi", "dataset": args.dataset, "url": url,
                                         "file": out.name, "at": now_iso(), "http_status": status})
    print(f"{name}：{len(rows)} 筆，HTTP {status}，存於 {out}")
    for x in rows[:20]:
        print(json.dumps(x, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
