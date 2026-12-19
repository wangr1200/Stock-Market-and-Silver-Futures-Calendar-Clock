# -*- coding: utf-8 -*-
"""定时采集伦敦银/伦敦金现货现价，按五时点落盘到 data/snapshots.csv。

数据源：新浪现货 hq.sinajs.cn（hf_XAG / hf_XAU），失败回退外汇现货分钟线最新根。
休市过滤：周日全天；周六 02:30 后不再采样。
"""
import csv
import datetime
import os
import re
import sys
import urllib.request

SLOTS = ["02:30", "09:00", "11:30", "15:00", "21:00"]
DATA = os.path.join(os.path.dirname(__file__), "..", "data", "snapshots.csv")
HEADERS = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}


def now_bj():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=8)


def fetch_hq():
    url = "https://hq.sinajs.cn/list=hf_XAG,hf_XAU"
    req = urllib.request.Request(url, headers=HEADERS)
    txt = urllib.request.urlopen(req, timeout=10).read().decode("gbk", "ignore")
    out = {}
    for line in txt.splitlines():
        m = re.match(r'var hq_str_hf_(XAG|XAU)="(.*)";', line)
        if not m:
            continue
        sym, body = m.group(1), m.group(2)
        if not body:
            continue
        v = body.split(",")
        price = float(v[0])
        if price > 0:
            out[sym] = price
    return out


def fetch_fx():
    """回退：外汇现货 1 分钟线最新一根收盘价。"""
    out = {}
    fx = {"XAG": "fx_sxagusd", "XAU": "fx_sxauusd"}
    for sym, code in fx.items():
        try:
            url = ("https://vip.stock.finance.sina.com.cn/forex/api/jsonp.php/var%20t1=/"
                   "NewForexService.getMinKline?symbol=%s&scale=1&datalen=240" % code)
            req = urllib.request.Request(url, headers=HEADERS)
            txt = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
            m = re.search(r"\((.*)\)", txt, re.S)
            if not m:
                continue
            arr = __import__("json").loads(m.group(1))
            if isinstance(arr, dict):
                arr = arr.get("result", {}).get("data", [])
            if arr:
                price = float(arr[-1].get("c", 0) or 0)
                if price > 0:
                    out[sym] = price
        except Exception:
            continue
    return out


def nearest_slot(hhmm):
    def mins(s):
        return int(s[:2]) * 60 + int(s[3:])

    cur = mins(hhmm)
    best, bd = None, 999
    for s in SLOTS:
        d = abs(cur - mins(s))
        if d < bd:
            best, bd = s, d
    return best if bd <= 5 else hhmm


def main():
    now = now_bj()
    wd = now.weekday()  # 0=Mon
    if wd == 6:
        print("closed: Sunday")
        return
    if wd == 5 and now.strftime("%H:%M") >= "02:30":
        print("closed: Saturday after 02:30")
        return

    prices = {}
    try:
        prices = fetch_hq()
    except Exception as e:
        print("hq failed:", e)
    if not prices:
        prices = fetch_fx()
    if not prices:
        print("no price from any source")
        sys.exit(1)

    day = now.strftime("%Y-%m-%d")
    slot = nearest_slot(now.strftime("%H:%M"))
    rows = []
    if os.path.exists(DATA):
        with open(DATA, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
    existing = {(r[0], r[1], r[2]) for r in rows[1:] if len(r) >= 3}
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    added = []
    for sym, price in prices.items():
        key = (day, slot, sym)
        if key in existing:
            continue
        dec = 3 if sym == "XAG" else 2
        rows.append([day, slot, sym, f"{price:.{dec}f}", now.strftime("%Y-%m-%d %H:%M:%S")])
        added.append(key)
    with open(DATA, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    print("added:", added)


if __name__ == "__main__":
    main()
