"""建立一次執行的資料夾：輸出/<執行編號>/（含 來源證據/），不覆寫舊的。

用法：<python> new_run.py --kind primer|daily|whitelist-review [--base <產業追蹤資料夾>]
印出執行資料夾的完整路徑。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common import default_base, force_utf8_stdio, new_run_id


def main() -> int:
    force_utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(default_base()))
    ap.add_argument("--kind", choices=["primer", "daily", "whitelist-review"], required=True)
    args = ap.parse_args()
    root = Path(args.base) / "輸出"
    run_id = new_run_id(args.kind)
    d, n = root / run_id, 2
    while d.exists():
        d, n = root / f"{run_id}-{n}", n + 1
    (d / "來源證據").mkdir(parents=True)
    print(d.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
