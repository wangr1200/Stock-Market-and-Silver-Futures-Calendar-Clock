# -*- coding: utf-8 -*-
"""沪银 K 线拉取（新浪财经公开接口，免账号）。

接口与深度（实测，固定约 1000 根，不能选时间范围）：
  - 分钟/小时线 InnerFuturesNewService.getFewMinLine，type=1/5/15/30/60
      1 分钟约近 2 天、5 分钟约 8 天、15 分钟约 1 个月、
      30 分钟约 2.5 个月、60 分钟约 5 个月。
  - 日线 InnerFuturesNewService.getDailyKLine，主连 AG0 自 2012 年至今。
  - 单合约（如 AG2704）历史仅上市以来；要长周期用主连 AG0。

字段：d 时间、o/h/l/c 开高低收、v 成交量、p 持仓量。

用法：
  python fetch_sina_futures.py [symbol] [period]
    symbol  合约，默认 AG0（白银主连）；单合约如 AG2704
    period  1/5/15/30/60 或 day，默认 60（小时线，复盘主周期）

输出：data/<symbol>_<period>.csv（utf-8-sig，时间升序）
"""
import csv
import json
import os
import re
import sys
import urllib.request
from datetime import datetime

BASE = "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20k=/"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", "ignore")


def _parse(content):
    m = re.search(r"\[.*\]", content)
    if not m:
        return []
    return json.loads(m.group(0))


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fetch(symbol, period):
    if period == "day":
        url = BASE + "InnerFuturesNewService.getDailyKLine?symbol=%s" % symbol
    else:
        url = BASE + "InnerFuturesNewService.getFewMinLine?symbol=%s&type=%s" % (
            symbol, period)
    rows = _parse(_get(url))

    records = []
    seen = set()
    for r in rows:
        dt = (r.get("d") or "").strip()
        close = _to_float(r.get("c"))
        if not dt or close is None:
            continue
        if dt in seen:
            continue
        seen.add(dt)
        records.append({
            "datetime": dt,
            "open": _to_float(r.get("o")),
            "high": _to_float(r.get("h")),
            "low": _to_float(r.get("l")),
            "close": close,
            "volume": _to_float(r.get("v")),
            "hold": _to_float(r.get("p")),
        })

    records.sort(key=lambda x: x["datetime"])

    # 剔除末尾休市后接口返回的未闭合占位根：与前一根间隔超过 3 小时。
    if len(records) >= 2:
        t_prev = datetime.strptime(records[-2]["datetime"], "%Y-%m-%d %H:%M:%S")
        t_last = datetime.strptime(records[-1]["datetime"], "%Y-%m-%d %H:%M:%S")
        if (t_last - t_prev).total_seconds() / 3600 > 3:
            records.pop()

    os.makedirs(OUT_DIR, exist_ok=True)
    tag = "day" if period == "day" else period
    out_csv = os.path.join(OUT_DIR, "%s_%s.csv" % (symbol, tag))
    cols = ["datetime", "open", "high", "low", "close", "volume", "hold"]
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(records)

    print("合约：%s  周期：%s" % (symbol, period))
    print("导出 %d 根 -> %s" % (len(records), out_csv))
    if records:
        print("区间：%s ~ %s" % (records[0]["datetime"], records[-1]["datetime"]))
    return out_csv, len(records)


if __name__ == "__main__":
    sym = sys.argv[1] if len(sys.argv) > 1 else "AG0"
    per = sys.argv[2] if len(sys.argv) > 2 else "60"
    fetch(sym, per)
