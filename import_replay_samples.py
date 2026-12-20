# -*- coding: utf-8 -*-
"""一次性/幂等工具：把 data/replay_samples.json 回放样本补全字段后并入 stall_log.json。

- 对齐实盘记录结构；触发前 2h 窗口高低点、4h 后价格从对应 CSV 重算（防前视）。
- 结局标签复用纯逻辑 stall_resolve_tag；回放记录 trade_key="replay"，实盘回填判跨日跳过，不被覆盖。
- 按 (source, dt, direction) 幂等去重；重复执行只补新样本。
"""
import csv
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rili_logic as L

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "rili")
LOG_PATH = os.path.join(CONFIG_DIR, "stall_log.json")
REPLAY_PATH = os.path.join(DATA, "replay_samples.json")


def bar_minutes(source):
    return 60 if str(source).endswith("_60") else 15


def load_csv(source):
    path = os.path.join(DATA, str(source) + ".csv")
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    idx = {r["datetime"]: i for i, r in enumerate(rows)}
    return rows, idx


def fnum(v):
    return L.safe_float(v, None)


def main():
    with open(REPLAY_PATH, encoding="utf-8") as f:
        samples = json.load(f)

    records = []
    if os.path.exists(LOG_PATH):
        try:
            with open(LOG_PATH, encoding="utf-8") as f:
                records = json.load(f)
            if not isinstance(records, list):
                records = []
        except Exception:
            records = []

    existing = {
        (str(r.get("source") or "").removeprefix("replay:"), str(r.get("dt") or ""), str(r.get("direction")))
        for r in records if isinstance(r, dict)
    }

    csv_cache = {}
    added = skipped = 0
    tag_stat = {"兑现": 0, "失效": 0, "未定": 0}

    for s in samples:
        direction = s.get("direction")
        if direction not in ("long", "short"):
            continue
        source = s.get("source")
        dt = s.get("dt")
        key = (str(source), str(dt), str(direction))
        if key in existing:
            skipped += 1
            continue

        try:
            dt_obj = datetime.datetime.strptime(str(dt), "%Y-%m-%d %H:%M:%S")
        except Exception:
            continue
        price = fnum(s.get("price"))
        if not price:
            continue

        if source not in csv_cache:
            csv_cache[source] = load_csv(source)
        rows, idx = csv_cache[source]
        i = idx.get(str(dt))
        bm = bar_minutes(source)
        pre_bars = max(1, int(round(120 / bm)))
        fwd_bars = int(round(240 / bm))

        hi = lo = later = None
        if i is not None:
            lo_i = max(0, i - pre_bars)
            window = rows[lo_i:i + 1]
            hs = [fnum(r["high"]) for r in window if fnum(r["high"]) is not None]
            ls = [fnum(r["low"]) for r in window if fnum(r["low"]) is not None]
            if hs:
                hi = max(hs)
            if ls:
                lo = min(ls)
            j = i + fwd_bars
            if j < len(rows):
                later = fnum(rows[j]["close"])

        feat = dict(s.get("features") or {})
        chg = fnum(feat.get("chg_pct"))
        prev_settle = None
        if chg is not None and price > 0:
            prev_settle = price / (1 + chg / 100.0)
        trend = L.stall_trend(price, prev_settle, direction)["trend"] if prev_settle else "震荡"
        session = L.stall_session_label(dt_obj)

        rec = {
            "ts": dt_obj.timestamp(),
            "dt": dt,
            "trade_key": "replay",
            "acc": 0.0,
            "direction": direction,
            "grade": "?",
            "score": None,
            "reasons": [],
            "price": price,
            "high": hi,
            "low": lo,
            "session": session,
            "source": "replay:" + str(source),
            "trend": trend,
            "features": feat,
            "outcome_1h": s.get("outcome_1h"),
            "outcome_4h": s.get("outcome_4h"),
            "outcome_tag": None,
            "review_note": "回放样本",
        }

        if later is not None and hi is not None and lo is not None:
            rec["outcome_tag"] = L.stall_resolve_tag(rec, later, 0.0, "replay")
        tag_stat[rec["outcome_tag"] if rec["outcome_tag"] in tag_stat else "未定"] += 1

        records.append(rec)
        existing.add(key)
        added += 1

    records = L.stall_log_append(records, None)  # 截断到上限
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = LOG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False)
    os.replace(tmp, LOG_PATH)

    print("并入 %d 条, 跳过重复 %d 条, 总计 %d 条" % (added, skipped, len(records)))
    print("标签: 兑现 %d  失效 %d  未定/空 %d" % (tag_stat["兑现"], tag_stat["失效"], tag_stat["未定"]))


if __name__ == "__main__":
    main()
