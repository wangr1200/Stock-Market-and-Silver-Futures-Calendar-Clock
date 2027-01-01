# -*- coding: utf-8 -*-
"""rili 纯逻辑模块：不依赖 PyQt / 网络 / Windows API，可独立单测。

create.py 从这里导入并以原名再导出（safe_float、_trade_date 等），
保证旧调用点与旧测试的命名不变。PyInstaller onedir 打包时本文件与
create.py 同目录，普通 import 即可。
"""
import datetime
import math
import re

DEFAULT_AG_CONTRACT = "AG0"
DEFAULT_AU_CONTRACT = "AU0"
DEFAULT_AG_MULTIPLIER = 15.0

# 面板五时点快照槽位（沪银/伦敦银）
SNAP_SLOTS = ["02:30", "09:00", "11:30", "15:00", "21:00"]

# 行情新鲜度阈值（秒）：行情线程约 3 秒一轮
FRESH_MAX_AGE = 15.0
DELAYED_MAX_AGE = 60.0


# ---------------------------------------------------------------- 数值/合约
def safe_float(val, default=0.0):
    try:
        if val is None:
            return default
        if isinstance(val, (int, float)):
            f = float(val)
            return f if math.isfinite(f) else default
        s = str(val).replace(',', '').strip()
        if not s:
            return default
        f = float(s)
        return f if math.isfinite(f) else default
    except Exception:
        return default


def parse_trade_date(s):
    """成交日期解析：兼容 %Y%m%d 与 %Y-%m-%d，解析失败返回 None。"""
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except Exception:
            continue
    return None


def normalize_ag_contract(raw, default=DEFAULT_AG_CONTRACT):
    """归一化沪银合约：ag2704/AG2704 -> AG2704；非法值或主力连续 AG0 之外的脏值回退默认。"""
    c = str(raw or "").strip().upper()
    if re.match(r"^AG\d{4}$", c):
        return c
    return default


def normalize_au_contract(raw, default=DEFAULT_AU_CONTRACT):
    """归一化沪金合约：au2706 -> AU2706；AU0 主力连续保留；非法回退默认。"""
    c = str(raw or "").strip().upper()
    if re.match(r"^AU\d{4}$", c) or c == "AU0":
        return c
    return default


def pct_change(cur, base):
    """涨跌幅百分比数值；基准无效返回 None。"""
    cur = safe_float(cur, 0.0)
    base = safe_float(base, 0.0)
    if cur <= 0 or base <= 0:
        return None
    return (cur - base) / base * 100.0


def parse_pct(val):
    """解析 '+1.23%' / '-0.37%' / 数值 -> float；解析失败返回 None。"""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace('%', '').replace(',', '')
    if not s or s == '--':
        return None
    try:
        return float(s)
    except Exception:
        return None


def pct_direction(val):
    """涨跌方向：'up' 红 / 'down' 绿 / 'flat' 中性（0 或无效）。"""
    v = parse_pct(val)
    if v is None or v == 0:
        return 'flat'
    return 'up' if v > 0 else 'down'


# ---------------------------------------------------------------- 夏令时
def is_us_dst(dt):
    year = dt.year
    march_1 = datetime.datetime(year, 3, 1)
    march_second_sunday = 1 + (6 - march_1.weekday()) % 7 + 7
    dst_start = datetime.datetime(year, 3, march_second_sunday, 14, 0)
    nov_1 = datetime.datetime(year, 11, 1)
    nov_first_sunday = 1 + (6 - nov_1.weekday()) % 7
    dst_end = datetime.datetime(year, 11, nov_first_sunday, 14, 0)
    return dst_start <= dt < dst_end


def is_eu_dst(dt):
    year = dt.year
    march_31 = datetime.datetime(year, 3, 31)
    march_last_sunday = 31 - (march_31.weekday() + 1) % 7
    dst_start = datetime.datetime(year, 3, march_last_sunday, 9, 0)
    oct_31 = datetime.datetime(year, 10, 31)
    oct_last_sunday = 31 - (oct_31.weekday() + 1) % 7
    dst_end = datetime.datetime(year, 10, oct_last_sunday, 10, 0)
    return dst_start <= dt < dst_end


# ---------------------------------------------------------------- 交易日/时段
def next_workday(dt):
    """日期顺延到下一工作日：周六 +2 天到周一，周日 +1 天到周一，其余不动。"""
    w = dt.weekday()
    if w == 5:
        dt += datetime.timedelta(days=2)
    elif w == 6:
        dt += datetime.timedelta(days=1)
    return dt


def trade_date(date, session, moment=""):
    """期货交易日还原：夜盘晚段（21:00–23:59）归次一交易日，凌晨段（00:00–02:30）归当日；
    日盘归当日。date 为台账留存的 YYYYMMDD 自然日，moment 为 HH:MM:SS。"""
    try:
        dt = datetime.datetime.strptime(str(date), "%Y%m%d")
        if session == "夜盘":
            hh = None
            try:
                hh = int(str(moment).strip().split(":")[0])
            except Exception:
                hh = None
            # 凌晨段（00:00–02:30）属于前一晚开盘、交易日即当日；晚段或时刻缺失才顺延次一工作日
            if hh is None or hh >= 3:
                dt = next_workday(dt + datetime.timedelta(days=1))
        return dt.strftime("%Y%m%d")
    except Exception:
        return date


def deal_time_key(d):
    """成交排序键：夜盘跨午夜，凌晨 00:00–02:30 归一到当晚 21:00 之后（小时 +24）。"""
    try:
        date = str(d[1]).strip()
        session = str(d[2]).strip() if len(d) > 2 else ""
        hh, mm, ss = str(d[3]).strip().split(":")
        hh, mm, ss = int(hh), int(mm), int(ss)
        if session == "夜盘" and hh < 3:
            hh += 24
        return (date, hh, mm, ss)
    except Exception:
        return ("", -1, -1, -1)


def session_lots(deals):
    """按 (期货交易日, 时段) 聚合卖开/买平手数。返回 {(trade_date, session): (sell, buy)}。"""
    agg = {}
    for d in deals:
        try:
            date = str(d[1]).strip()
            session = str(d[2]).strip() or "未知"
            trade = trade_date(date, session, d[3])
            direction = str(d[4]).strip()
            oc = str(d[5]).strip()
            lots = safe_float(d[7])
        except Exception:
            continue
        if direction not in ("买", "卖"):
            continue
        cell = agg.setdefault((trade, session), [0.0, 0.0])
        if direction == "卖" and oc == "开":
            cell[0] += lots
        elif direction == "买" and oc in ("平今", "平昨"):
            cell[1] += lots
    return {k: (int(v[0]), int(v[1])) for k, v in agg.items()}


def session_pnl_groups(deals):
    """按交易日归一化后的夜盘/日盘平仓盈亏分组。
    返回 {交易日YYYYMMDD: {"夜盘":盈亏, "日盘":盈亏, "nn":夜盘腿数, "dn":日盘腿数}}。"""
    groups = {}
    for d in deals:
        try:
            date = str(d[1]).strip()
            s = str(d[2]).strip()
            pnl = float(str(d[9]).replace(",", ""))
        except Exception:
            continue
        td = trade_date(date, s, d[3])
        key = "夜盘" if s == "夜盘" else "日盘"
        g = groups.setdefault(td, {"夜盘": 0.0, "日盘": 0.0, "nn": 0, "dn": 0})
        g[key] += pnl
        if key == "夜盘":
            g["nn"] += 1
        else:
            g["dn"] += 1
    return groups


def night_session_label(trade_day_yyyymmdd):
    """夜盘盈亏行日期标注：交易日 MM/DD 夜盘，并注明实际开盘的自然日晚。
    例：交易日 20261221（周一）-> '12/21 夜盘(12/18晚)'（周五晚开盘）。"""
    try:
        td = datetime.datetime.strptime(str(trade_day_yyyymmdd), "%Y%m%d").date()
    except Exception:
        return str(trade_day_yyyymmdd)
    # 夜盘自然日 = 交易日前一工作日晚：周一交易日对应上周五晚
    prev = td - datetime.timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= datetime.timedelta(days=1)
    return "%02d/%02d 夜盘(%02d/%02d晚)" % (td.month, td.day, prev.month, prev.day)


# ---------------------------------------------------------------- 台账纯解析
def parse_positions(values):
    """解析持仓表二维数组（含表头，表内最新在上）。
    history 每项 (date, direction, night, day)；
    latest 为第一条有效行 (date, direction, night, day, night_has, day_has) 或 None。"""
    history = []
    latest = None
    for row in values[1:]:
        if not row or len(row) < 2 or row[1] in (None, ""):
            continue
        try:
            direction = str(row[1]).strip()
            night_raw = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
            day_raw = str(row[3]).strip() if len(row) > 3 and row[3] is not None else ""
            night_has = night_raw not in ("", "None")
            day_has = day_raw not in ("", "None")
            night = int(float(night_raw)) if night_has else 0
            day = int(float(day_raw)) if day_has else 0
        except Exception:
            continue
        if not night_has and not day_has:
            continue
        date = str(row[0]) if len(row) > 0 and row[0] is not None else ""
        history.append((date, direction, night, day))
        if latest is None:
            latest = (date, direction, night, day, night_has, day_has)
    return history, latest


def pick_current_lots(latest):
    """从 parse_positions 的 latest 六元组取当前持仓手数。
    日盘列（15:00 收盘快照）晚于夜盘列（02:30 收盘快照）：日盘有记录优先日盘，
    日盘未记（空）再回退夜盘；latest 为 None 时返回 0。"""
    if latest is None:
        return 0
    _date, _direction, night, day, _night_has, day_has = latest
    return day if day_has else night


def commission_per_side(rows):
    """rows: [(date, time, direction, fee)]；取买卖各自最新成交时刻那笔手续费。
    返回 {"buy_one": x|None, "sell_one": y|None}。"""
    def _latest(direction):
        best_key = ""
        best_fee = None
        for date, t, d, fee in rows:
            if d != direction:
                continue
            key = str(date) + " " + str(t)
            if best_fee is None or key >= best_key:
                best_key = key
                best_fee = fee
        return best_fee
    return {"buy_one": _latest("买"), "sell_one": _latest("卖")}


def roundtrip_commission(buy_one, sell_one):
    """单手来回佣金 = 最新买手续费 + 最新卖手续费；任一缺失返回 None。"""
    if buy_one is None or sell_one is None:
        return None
    return float(buy_one) + float(sell_one)


# ---------------------------------------------------------------- 节假日
def _as_date(v):
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    try:
        return datetime.date.fromisoformat(str(v)[:10])
    except Exception:
        return None


def is_market_holiday(schedule, day, mtype):
    d = _as_date(day)
    if d is None:
        return False
    info = (schedule or {}).get(d.strftime("%Y-%m-%d"))
    return bool(info and mtype in info.get("types", []))


def holiday_name(reason):
    """从休市 reason 里提取节假日名：'春节假期休市'->'春节'，'元旦休市'->'元旦'。"""
    s = str(reason or "").strip()
    if "农历新年前夕" in s:
        return "春节"
    for suf in ("假期休市", "休市", "半日市"):
        if suf in s:
            s = s.split(suf)[0]
            break
    s = s.strip(" ；;，,、")
    # 去掉括号补充与市场限定词尾巴
    s = re.split(r"[（(；;]", s)[0].strip()
    return s or "节假日"


def next_holiday(schedule, today, mtypes=("A", "AG")):
    """从统一节假日表推导下一个节假日，返回 (date, name) 或 None。
    只看 mtypes 命中的条目（默认 A股/白银，港股单独休市不提示）；
    纯港股半日市不算节假日提示，A/AG 整日休市的除夕条目保留。"""
    t = _as_date(today)
    if t is None:
        return None
    best = None
    for k, info in (schedule or {}).items():
        d = _as_date(k)
        if d is None or d < t:
            continue
        types = (info or {}).get("types", [])
        if mtypes and not (set(types) & set(mtypes)):
            continue
        reason = str((info or {}).get("reason", ""))
        if "半日市" in reason and not (set(types) & {"A", "AG"}):
            continue
        if best is None or d < best[0]:
            best = (d, holiday_name(reason))
    return best


def schedule_max_date(schedule, extra_dates=()):
    dates = [d for d in (_as_date(k) for k in (schedule or {}).keys()) if d]
    dates += [d for d in (_as_date(x) for x in extra_dates) if d]
    return max(dates) if dates else None


def holiday_expiry_warning(schedule, today, extra_dates=(), warn_days=90):
    """节假日表临近过期（最晚日期距今 < warn_days，或已全部过期）返回提醒文案，否则 ''。
    extra_dates 用于同时核对第二份硬编码列表，取两者较早的最晚日期为准。"""
    t = _as_date(today)
    if t is None:
        return ""
    maxes = []
    m = schedule_max_date(schedule)
    if m:
        maxes.append(m)
    extra = [d for d in (_as_date(x) for x in extra_dates) if d]
    if extra:
        maxes.append(max(extra))
    if not maxes:
        return "节假日表为空，请更新"
    latest = min(maxes)
    if (latest - t).days < warn_days:
        return "节假日表将到期，请更新"
    return ""


# ---------------------------------------------------------------- 快照槽位
def ref_slot_now(hhmm, weekday):
    """按当前时间返回应对比的上一收盘时点 slot（15:00 段跨午夜；周末锚定最近收盘）。"""
    if weekday == 5:
        return "15:00" if hhmm < "02:30" else "02:30"
    if weekday == 6:
        return "02:30"
    if hhmm >= "15:00" or hhmm < "02:30":
        return "15:00"
    if "02:30" <= hhmm < "10:15":
        return "02:30"
    if "10:15" <= hhmm < "11:30":
        return "10:15"
    if "11:30" <= hhmm < "15:00":
        return "11:30"
    return None


def snapshot_grid_visible(weekday, is_holiday=False):
    """五时点快照格是否展示：周末或节假日休市时折叠（格内多为 --/定格价）。"""
    return weekday < 5 and not is_holiday


def snap_slot_due(slot, hhmm):
    """该收盘时点在当前墙上时间是否已到（纯分钟比较；跨午夜槽位的昨日残留由日期新鲜度另行过滤）。"""
    try:
        slot_min = int(slot[:2]) * 60 + int(slot[3:5])
        now_min = int(hhmm[:2]) * 60 + int(hhmm[3:5])
        return slot_min <= now_min
    except Exception:
        return True


def snap_cell_value(slot, hhmm, raw_price):
    """界面快照格取值：时点已到且当日已采到收盘价才返回该价；未到或缺值返回 None（界面显 --）。

    raw_price 须为已通过当日日期新鲜度校验的收盘价；本函数只定界面显示口径，
    不参与夜盘对比基准的内部计算。"""
    if raw_price is None:
        return None
    if not snap_slot_due(slot, hhmm):
        return None
    return raw_price


# 时点分钟线确认后多少分钟内仍做复核纠正；超过则锁定已存值，不再回改。
SLOT_REVIEW_WINDOW_MIN = 10
# 同 slot 目标收盘价与已存价的一致容差（0.05%），超差才判需纠正。
SLOT_PRICE_TOLERANCE_PCT = 0.0005


# 内盘期货新浪 1 分钟线开盘首根标签偏移：开盘时点首根不标槽位整点，而标到开盘后
# 第一分钟（日盘 09:00→09:01、夜盘 21:00→21:01）；收盘时点（02:30/11:30/15:00）
# 标签与槽位一致。精确标签缺失时通用回退到下一分钟首根收盘，不向前取前一根冒充。
# 下列别名表为历史遗留的静态额外回退，保留兼容。
SLOT_FALLBACK_LABELS = {"09:00": ["09:01"]}


def _next_hhmm(slot):
    """slot(hh:mm) 加一分钟后的 hh:mm；解析失败返回 None。"""
    try:
        m = int(slot[:2]) * 60 + int(slot[3:5])
        h, mm = divmod(m + 1, 60)
        return "%02d:%02d" % (h, mm)
    except Exception:
        return None


def pick_slot_close(slot, bars):
    """从标准化分钟线 bars=[(hhmm, price), ...] 取目标 slot 收盘价。

    仅当存在该时点分钟线时返回其收盘价；目标分钟线尚未生成（bars 只到前一根）
    返回 None，不拿前一根分钟线冒充。开盘首根标签偏移（整点→下一分钟）时，
    通用回退到下一分钟首根收盘，再走静态别名表。"""
    if not slot:
        return None
    label_map = {}
    for hhmm, price in bars or []:
        label_map.setdefault(str(hhmm), price)
    candidates = [slot]
    nxt = _next_hhmm(slot)
    if nxt:
        candidates.append(nxt)
    candidates.extend(SLOT_FALLBACK_LABELS.get(slot, []))
    for label in candidates:
        if label in label_map:
            p = safe_float(label_map[label], 0.0)
            return p if p > 0 else None
    return None


def slot_minutes_elapsed(slot, hhmm):
    """当前墙钟距 slot 已过分钟数；slot 未到返回负数；解析失败返回 None。"""
    try:
        s = int(slot[:2]) * 60 + int(slot[3:5])
        n = int(hhmm[:2]) * 60 + int(hhmm[3:5])
        return n - s
    except Exception:
        return None


def slot_price_needs_review(stored_price, confirmed_price, age_min,
                            window_min=SLOT_REVIEW_WINDOW_MIN,
                            tol_pct=SLOT_PRICE_TOLERANCE_PCT):
    """复核纠正判定：目标分钟线已生成（confirmed_price>0）、仍在复核窗口内，
    且与已存价偏差超容差 → True（用确认价纠正）。窗口外、已存价吻合或确认价缺失 → False。"""
    if confirmed_price is None:
        return False
    if safe_float(confirmed_price, 0.0) <= 0:
        return False
    if age_min is None or age_min < 0:
        return False
    if age_min > window_min:
        return False
    cur = safe_float(stored_price, 0.0)
    if cur <= 0:
        return True
    tol = cur * tol_pct
    return abs(confirmed_price - cur) > tol


# ---------------------------------------------------------------- 休市参考价
# 交易所休市（周末/节假日）期间，用 1 盎司实物金凭证（XAUT/USDT，Tether Gold）的 24h 撮合价折人民币/克，
# 只回答“休市期间大概什么价”。它是代币成交价，不是交易所盘价，不参与快照、基准、台账任何计算。
TROY_OZ_GRAMS = 31.1034768
CLOSED_REF_NOTE = "代币参考价·非盘价"


def cny_per_gram_from_usd_oz(usd_per_oz, usdcny, grams_per_oz=TROY_OZ_GRAMS):
    """美元/盎司 × 美元兑人民币 → 人民币元/克；任一入参无效返回 None。"""
    usd = safe_float(usd_per_oz, 0.0)
    fx = safe_float(usdcny, 0.0)
    gran = safe_float(grams_per_oz, 0.0)
    if usd <= 0 or fx <= 0 or gran <= 0:
        return None
    return usd * fx / gran


def closed_ref_needed(weekday, is_holiday=False):
    """周末或节假日休市 → 需要 24h 参考价顶位。"""
    return weekday >= 5 or bool(is_holiday)


def closed_ref_line(label, usd_per_oz, usdcny, source="", when="",
                    note=CLOSED_REF_NOTE, dec=2):
    """休市参考价展示串；价格或汇率无效时返回空串（界面据此不显示该行）。"""
    gram = cny_per_gram_from_usd_oz(usd_per_oz, usdcny)
    if gram is None:
        return ""
    usd = safe_float(usd_per_oz, 0.0)
    fx = safe_float(usdcny, 0.0)
    detail = ["%.2f USD/oz" % usd, "汇率 %.4f" % fx]
    if source:
        detail.append(str(source))
    if when:
        detail.append("%s 更新" % when)
    head = "%s %.*f 元/克" % (label, dec, gram)
    tail = "（%s）" % " · ".join(detail)
    return head + tail + ("[%s]" % note if note else "")


def gold_silver_ratio(gold_usd_oz, silver_usd_oz, lo=20.0, hi=160.0):
    """金银比 = 金价/银价。入参无效返回 None；比值越界（脏数据/串品种）同样返回 None。"""
    gold = safe_float(gold_usd_oz, 0.0)
    silver = safe_float(silver_usd_oz, 0.0)
    if gold <= 0 or silver <= 0:
        return None
    ratio = gold / silver
    if ratio < lo or ratio > hi:
        return None
    return ratio


def ratio_implied_cny_per_gram(gold_cny_per_gram, ratio):
    """银价（元/克）= 金价（元/克）/ 金银比；任一无效返回 None。"""
    gram = safe_float(gold_cny_per_gram, 0.0)
    r = safe_float(ratio, 0.0)
    if gram <= 0 or r <= 0:
        return None
    return gram / r


def _kline_close_map(rows):
    """新浪外盘日线 -> {YYYY-MM-DD: close}；脏行直接跳过。"""
    out = {}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        d = str(r.get("date") or "").strip()[:10]
        c = safe_float(r.get("close"), 0.0)
        if len(d) == 10 and c > 0:
            out[d] = c
    return out


def ratio_with_asof(xau_rows, xag_rows):
    """从金银日线里取最近一个同日收盘算金银比，返回 (比值, 'MM-DD')；取不到返回 (0.0, "")。

    休市期间比值来源只能是最近交易日收盘，asof 就是这个日线日期，天天可刷新。"""
    mx = _kline_close_map(xau_rows)
    ms = _kline_close_map(xag_rows)
    for d in sorted(set(mx) & set(ms), reverse=True):
        r = gold_silver_ratio(mx[d], ms[d])
        if r:
            return r, d[5:]
    return 0.0, ""


def closed_ref_sub_line(ratio, asof, when="", dec=1):
    """休市参考价的副行（小字）：金银比 xx.x · MM-DD 收盘推算 · HH:MM 更新 · 非盘价。"""
    r = safe_float(ratio, 0.0)
    parts = []
    _a = str(asof or "").strip()
    if r > 0:
        head = "金银比 %.*f" % (dec, r)
        parts.append(head + (" · %s 收盘推算" % _a if _a else ""))
    elif _a:
        parts.append("%s 收盘推算" % _a)
    _w = str(when or "").strip()
    if _w:
        parts.append("%s 更新" % _w.split()[-1])
    parts.append("非盘价")
    return " · ".join(parts)


def candle_open_at(rows, day, hhmm, tz_hours=8):
    """从 Gate 现货 K 线里取「本地时点 hhmm 那根 K 线的开盘价」，即该时点瞬时价；取不到返回 0.0。

    Gate 返回行格式 [起始时间戳(UTC 秒), 计价成交额, 收盘, 高, 低, 开盘, 基础成交量, 是否收盘]，
    时间戳是 K 线起始时刻，所以开盘价正好对应当地时点那一刻。"""
    d = _as_date(day)
    if d is None:
        return 0.0
    try:
        hh, mm = [int(x) for x in str(hhmm).split(":")[:2]]
        target = (datetime.datetime(d.year, d.month, d.day, hh, mm)
                  - datetime.timedelta(hours=tz_hours))
        ts = int(target.replace(tzinfo=datetime.timezone.utc).timestamp())
    except Exception:
        return 0.0
    for r in rows or []:
        if not isinstance(r, (list, tuple)) or len(r) < 6:
            continue
        try:
            if int(float(r[0])) == ts:
                return safe_float(r[5], 0.0)
        except Exception:
            continue
    return 0.0


def slot_passed(hhmm, now_hhmm):
    """时点 hhmm 是否已到（含当分钟）。用于未到点显 --。"""
    try:
        a = int(str(hhmm).split(":")[0]) * 60 + int(str(hhmm).split(":")[1])
        b = int(str(now_hhmm).split(":")[0]) * 60 + int(str(now_hhmm).split(":")[1])
    except Exception:
        return False
    return b >= a


def closed_ref_gram_line(label, gram, detail="", note=CLOSED_REF_NOTE, dec=2):
    """已有元/克值的展示串（金银比推算等派生口径用）；值无效返回空串。"""
    val = safe_float(gram, 0.0)
    if val <= 0:
        return ""
    head = "%s %.*f 元/克" % (label, dec, val)
    tail = "（%s）" % detail if detail else ""
    return head + tail + ("[%s]" % note if note else "")


def prev_trading_day(day, is_holiday, max_back=15):
    """从 day 往前找最近一个交易日（非周六日、且不在节假日表里）；找不到返回 None。

    休市期间金银比只能用最近一个交易日收盘值，界面要如实标出这个"定格日"。"""
    if day is None:
        return None
    for i in range(1, int(max_back) + 1):
        cand = day - datetime.timedelta(days=i)
        if cand.weekday() >= 5:
            continue
        try:
            if is_holiday(cand):
                continue
        except Exception:
            pass
        return cand
    return None


def night_rollover_valid(day, is_holiday):
    """凌晨（≤02:30）的夜盘是否仍在延续：要求前一自然日（day-1）本身是交易日。

    周五晚 21:00 的夜盘会跨到周六凌晨 02:30，那种情况 day-1（周五）是交易日，返回 True；
    但若周五休市（如元旦），节前最后一个交易日的夜盘已取消，周六凌晨不该再算"交易中"，
    返回 False，调用方应落到周末/节假日休市分支。"""
    if day is None:
        return False
    prev = day - datetime.timedelta(days=1)
    if prev.weekday() >= 5:
        return False
    try:
        if is_holiday(prev):
            return False
    except Exception:
        pass
    return True


def prev_slot_values(refs, prev_day, max_day=None):
    """上一交易日各时点的价格 {slot: price}，供休市日未到点的格占位显示。

    日期取 [prev_day, max_day] 这段：休市日行情源的沿用写入会把上一交易日的价打成休市日当天的日期
    （如元旦当天仍写 01-01），只认 prev_day 会把整行拉空，所以把"上一交易日~昨天"都算进来；
    max_day 缺省等于 prev_day（只认那一天），传昨天即兼容沿用写入。"""
    out = {}
    if not refs or prev_day is None:
        return out
    lo = str(prev_day)[:10]
    hi = str(max_day or prev_day)[:10]
    for sl, cur in (refs or {}).items():
        try:
            d = str((cur or {}).get("date") or "")[:10]
            if not d or d < lo or d > hi:
                continue
            p = float((cur or {}).get("price"))
        except Exception:
            continue
        if p > 0:
            out[sl] = p
    return out


# ---------------------------------------------------------------- 新鲜度
def freshness_status(age_sec, market_open=True,
                     fresh_max=FRESH_MAX_AGE, delayed_max=DELAYED_MAX_AGE):
    """行情新鲜度分类：
    fresh 绿 / delayed 黄 / stale 灰（过期）/ closed 灰（休市定格）/ unknown 灰（从未成功）。"""
    if age_sec is None:
        return 'unknown'
    try:
        age = float(age_sec)
    except Exception:
        return 'unknown'
    if age < 0:
        age = 0.0
    if not market_open:
        return 'closed'
    if age <= fresh_max:
        return 'fresh'
    if age <= delayed_max:
        return 'delayed'
    return 'stale'


FRESHNESS_DOT = {
    'fresh': '#22c55e',
    'delayed': '#eab308',
    'stale': '#6b7280',
    'closed': '#6b7280',
    'unknown': '#6b7280',
}
FRESHNESS_LABEL = {
    'fresh': '实时',
    'delayed': '延迟',
    'stale': '已过期',
    'closed': '休市定格',
    'unknown': '未取到',
}

# ---------------------------------------------------------------- 停滞（2h 未创新高/新低）
STALL_WINDOW_SEC = 2 * 3600
# 判定容差：采样间隔数秒，最早点/极值点距窗口边界总有几秒误差，
# 留 60s 容差避免边界上 enough/stale 恒为假。
STALL_TOLERANCE_SEC = 60
# 序列多保留的余量：让已满 2h 的老高点/低点仍留在序列内参与统计，
# 否则过滤窗口把 2h 前的点裁掉后，极值点不可能老于窗口。
STALL_KEEP_MARGIN_SEC = 300
# 贴高/贴低横盘阈值（%）：现价距区间高/低点小于该值视为横盘，否则记回撤/反弹
STALL_NEAR_PCT = 0.1
# 信号分级阈值（只评质量，不改变方向、不抑制弹窗）
STALL_GRADE_RETRACE_MAX_PCT = 0.8   # 回撤/反弹超过此值视为已走远
STALL_GRADE_RANGE_WIDE_PCT = 0.35   # 区间宽度够
STALL_GRADE_RANGE_NARROW_PCT = 0.2  # 区间过窄，噪音
STALL_GRADE_VOL_CONTRACT = 0.7      # 近30分钟量/分钟 < 前90分钟的0.7倍 = 萎缩
STALL_GRADE_VOL_EXPAND = 1.3        # >1.3倍 = 放大
# 评分权重：结构、重心各 2 分，其余（回撤幅度/区间宽度/量能/关键位/外盘）各 1 分
STALL_WEIGHT_STRUCTURE = 2
STALL_WEIGHT_GRAVITY = 2
# 方向不对称：白银下跌衰竭快、上涨常阴涨蓄势且有逼空风险，
# 做多信号含金量高于做空；做空 A 级门槛更高且必须结构+重心同时配合
STALL_GRADE_LONG_A_SCORE = 4
STALL_GRADE_LONG_B_SCORE = 2
STALL_GRADE_SHORT_A_SCORE = 5
STALL_GRADE_SHORT_B_SCORE = 3
STALL_GRADE_KEY_LEVEL_NEAR_PCT = 0.15  # 极值距关键位(昨结等)在此内加分
STALL_GRADE_EXT_DEADBAND_PCT = 0.05    # 外盘涨跌幅死区，小于此视为平
STALL_BREAKOUT_BUFFER_PCT = 0.05       # 箱体突破缓冲，破沿超过此才算突破
STALL_LOG_CAP = 5000                    # 触发记录最多保留条数
# 阈值自适应波动：因子=近2h实现波动/基准，上下限钳制，固定值作兜底
STALL_ADAPT_BASE_PCT = 0.35
STALL_ADAPT_FACTOR_MIN = 0.6
STALL_ADAPT_FACTOR_MAX = 1.6
STALL_TARGET_PCT = 0.3                 # 兑现：顺向走出 0.3%
STALL_REASON_MAX = 4                   # 弹窗理由最多显示条数
STALL_LEVEL_STEP = 100                 # 沪银整数关口档位(元)
STALL_VOL_HOLD_SEC = 600               # 累计量连续不变满 10 分钟交易秒视为占位/无数据
STALL_MACRO_WINDOW_MIN = 30            # 宏观预警：未来30分钟内重磅数据降档
STALL_REPEAT_WINDOW_SEC = 2 * 3600    # 重复提醒：同方向再停滞满2h交易秒可再弹一次
STALL_IMPORTANT_KEYS = ("非农", "NFP", "CPI", "PPI", "PCE", "FOMC", "利率决议")
STALL_TREND_DEADBAND_PCT = 0.05  # 现价相对昨结 ±0.05% 内视为震荡（无趋势）
STALL_TREND_MAX_HOURS = 4.0      # 顺势信号：趋势已持续超此时长(交易小时)不再弹，避免追高/追空
STALL_MIN_CHANGE_PCT = 0.5       # 强顺势：当日涨跌幅绝对值低于此值(%)视为趋势太弱，不弹
STALL_DIR_MIN_SAMPLE = 3         # 弹窗展示方向历史胜率的最少结案样本数
# 外盘(伦敦银)休市/定格判定：只看新鲜度与价格变化，不硬编码日期
XAG_CLOSED_FETCH_MAX_AGE = 120.0   # 超 120s 没刷新到新价，视为外盘休市/定格
XAG_CLOSED_FLAT_TOL_PCT = 0.02     # 序列内报价波动 ≤0.02% 视为长时间不动
XAG_CLOSED_MIN_SAMPLE = 3           # 判价格定格所需最少有效报价点数


def ag_trade_key(now_dt):
    """期货交易日 key（YYYYMMDD）：夜盘 21:00 起归次一工作日，凌晨 00:00–02:30 归当日，其余归当日。"""
    d = now_dt.date()
    if now_dt.time() >= datetime.time(21, 0):
        d = next_workday(d + datetime.timedelta(days=1))
    return d.strftime("%Y%m%d")


def nat_trade_key(now_dt):
    """外盘按自然日 key（YYYYMMDD）。"""
    return now_dt.date().strftime("%Y%m%d")


def stall_window_filter(series, now_acc, window=STALL_WINDOW_SEC,
                        keep_margin=STALL_KEEP_MARGIN_SEC):
    """保留交易秒在 [now_acc-window-keep_margin, now_acc] 内的 (trade_sec, price)，价格须有效(>0)。"""
    if not series:
        return []
    cut = now_acc - window - keep_margin
    return [(float(t), float(p)) for t, p in series if t >= cut and safe_float(p, 0.0) > 0]


def stall_drawdown_pct(cur, ext):
    """现价相对区间高点回撤百分比；现价/高点无效返回 None。"""
    cur = safe_float(cur, 0.0)
    ext = safe_float(ext, 0.0)
    if cur <= 0 or ext <= 0:
        return None
    return (ext - cur) / ext * 100.0


def stall_bounce_pct(cur, ext):
    """现价相对区间低点反弹百分比；现价/低点无效返回 None。"""
    cur = safe_float(cur, 0.0)
    ext = safe_float(ext, 0.0)
    if cur <= 0 or ext <= 0:
        return None
    return (cur - ext) / ext * 100.0


def stall_box_position(cur, low, high):
    """现价在 [low, high] 箱体中的位置百分比 0(贴下沿)~100(贴上沿)；边界无效返回 None。"""
    cur = safe_float(cur, 0.0)
    low = safe_float(low, 0.0)
    high = safe_float(high, 0.0)
    if cur <= 0 or low <= 0 or high <= 0 or high <= low:
        return None
    return (cur - low) / (high - low) * 100.0


def stall_status(series, now_acc, window=STALL_WINDOW_SEC,
                 tolerance=STALL_TOLERANCE_SEC, current_price=None):
    """判定按累计交易秒（非墙钟）是否已满 window 未创新高 / 未创新低。

    series 每项 (trade_sec, price)，trade_sec 为当前交易日累计开市秒数；
    now_acc 为当前累计交易秒；current_price 为实时现价（可选，缺省回退序列末点）。
    返回 dict：
      enough      序列覆盖交易时长是否已满 window（不足不判，避免开机采样不足误报）
      high_price/high_ts, low_price/low_ts  窗口内最高/最低点及其交易秒
      high_stale  高点出现满 window 未被突破，且现价未再破高
      low_stale   低点出现满 window 未被突破，且现价未再破低
      high_pct/low_pct  现价距高点回撤% / 距低点反弹%
      box_pct           现价在区间 [low, high] 箱体中的位置 0~100
      high_tag/low_tag  贴高横盘/回撤后停滞；贴低横盘/反弹后停滞
    """
    pts = stall_window_filter(series, now_acc, window)
    res = {"enough": False, "high_price": None, "high_ts": None,
           "low_price": None, "low_ts": None,
           "high_stale": False, "low_stale": False,
           "high_pct": None, "low_pct": None, "box_pct": None,
           "high_tag": "", "low_tag": ""}
    if len(pts) < 2:
        return res
    res["enough"] = (now_acc - pts[0][0]) >= window - tolerance
    if not res["enough"]:
        return res
    high = max(pts, key=lambda x: x[1])
    low = min(pts, key=lambda x: x[1])
    res["high_price"], res["high_ts"] = high[1], high[0]
    res["low_price"], res["low_ts"] = low[1], low[0]
    rt = safe_float(current_price, 0.0)
    cur = rt if rt > 0 else pts[-1][1]
    res["high_stale"] = (now_acc - high[0]) >= window - tolerance and cur <= high[1]
    res["low_stale"] = (now_acc - low[0]) >= window - tolerance and cur >= low[1]
    res["high_pct"] = stall_drawdown_pct(cur, high[1])
    res["low_pct"] = stall_bounce_pct(cur, low[1])
    res["box_pct"] = stall_box_position(cur, low[1], high[1])
    if res["high_stale"]:
        near = res["high_pct"] is not None and res["high_pct"] < STALL_NEAR_PCT
        res["high_tag"] = "贴高横盘" if near else "回撤后停滞"
    if res["low_stale"]:
        near = res["low_pct"] is not None and res["low_pct"] < STALL_NEAR_PCT
        res["low_tag"] = "贴低横盘" if near else "反弹后停滞"
    return res


def stall_vol_placeholder(vol_series, hold_sec=STALL_VOL_HOLD_SEC):
    """累计量连续不变满 hold_sec 交易秒（兜底常量/占位）判定为占位/无数据。

    不再硬编码单个常量；最新累计量与 hold_sec 前持平即视为该段无真实增量。
    """
    pts = []
    for row in vol_series or []:
        try:
            t, v = float(row[0]), float(row[1])
        except Exception:
            continue
        if v > 0:
            pts.append((t, v))
    if len(pts) < 2:
        return False
    pts.sort(key=lambda x: x[0])
    t_end, v_end = pts[-1]
    ref = None
    for ts, v in pts:
        if ts <= t_end - hold_sec:
            ref = v
        else:
            break
    return ref is not None and v_end == ref


def _stall_vol_ratio(vol_series):
    """累计成交量序列 [(trade_sec, cumvol)] -> 近30分钟 vs 前90分钟每分钟量比。

    占位/连续不变、覆盖不足、增量为零或倒退均返回 None（无数据）。
    """
    if stall_vol_placeholder(vol_series):
        return None
    pts = []
    for row in vol_series or []:
        try:
            t, v = float(row[0]), float(row[1])
        except Exception:
            continue
        if v > 0:
            pts.append((t, v))
    if len(pts) < 3:
        return None
    pts.sort(key=lambda x: x[0])
    t_end, v_end = pts[-1]
    t_recent, t_prior = t_end - 1800, t_end - 7200
    if pts[0][0] > t_prior + 300:
        return None

    def cum_at(t):
        val = None
        for ts, v in pts:
            if ts <= t:
                val = v
            else:
                break
        return val

    v_recent, v_prior = cum_at(t_recent), cum_at(t_prior)
    if v_recent is None or v_prior is None:
        return None
    d_recent, d_prior = v_end - v_recent, v_recent - v_prior
    if d_recent < 0 or d_prior <= 0:
        return None
    return (d_recent / 30.0) / (d_prior / 90.0)


def stall_grade(series, st, direction, vol_series=None, key_levels=None, ext_trend=0,
                short_a_score=STALL_GRADE_SHORT_A_SCORE):
    """停滞信号质量分级 A/B/C：只评质量，不改变方向、不抑制弹窗。

    direction: 'long'（未创新低）/ 'short'（未创新高）。
    评分：结构 LH/HL、重心移动、回撤/反弹幅度、区间宽度、量能变化各 ±1。
    返回 {grade, score, reasons, range_pct, vol_ratio}。
    """
    pts = []
    for row in series or []:
        try:
            t, price = float(row[0]), float(row[1])
        except Exception:
            continue
        if price > 0:
            pts.append((t, price))
    pts.sort(key=lambda x: x[0])
    reasons, score, missing = [], 0, []
    structure_ok = gravity_ok = False
    high = safe_float((st or {}).get("high_price"), 0.0)
    low = safe_float((st or {}).get("low_price"), 0.0)
    range_pct = ((high - low) / low * 100.0) if high > low > 0 else None
    if len(pts) < 2 or direction not in ("long", "short"):
        return {"grade": "C", "score": 0, "reasons": ["数据不足"],
                "range_pct": range_pct, "vol_ratio": None, "missing": []}
    t0, t1 = pts[0][0], pts[-1][0]
    span = max(t1 - t0, 1.0)
    # 阈值按近2h实现波动自适应缩放，固定值经因子缩放后仍受上下限钳制
    factor = stall_adaptive_factor(pts)
    range_wide = STALL_GRADE_RANGE_WIDE_PCT * factor
    range_narrow = STALL_GRADE_RANGE_NARROW_PCT * factor
    retrace_max = STALL_GRADE_RETRACE_MAX_PCT * factor

    def _median(xs):
        xs = sorted(xs)
        n = len(xs)
        if n == 0:
            return None
        return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0

    def _rep_high(xs):
        """段内代表高点：次高值，剔除单根插针离群；不足两点回退单点极值。"""
        s = sorted(xs, reverse=True)
        return s[1] if len(s) >= 2 else s[0]

    def _rep_low(xs):
        """段内代表低点：次低值，剔除单根插针离群；不足两点回退单点极值。"""
        s = sorted(xs)
        return s[1] if len(s) >= 2 else s[0]

    # 结构：高低点逐级下移/上移（LH/HL 极值形态），代表值取次高/次低抗插针
    mid = t0 + span / 2.0
    first = [pr for t, pr in pts if t <= mid]
    second = [pr for t, pr in pts if t > mid]
    if first and second:
        if direction == "short":
            h1, h2 = _rep_high(first), _rep_high(second)
            if h2 < h1:
                score += STALL_WEIGHT_STRUCTURE; structure_ok = True; reasons.append("结构LH")
            else:
                reasons.append("结构未配合")
        else:
            l1, l2 = _rep_low(first), _rep_low(second)
            if l2 > l1:
                score += STALL_WEIGHT_STRUCTURE; structure_ok = True; reasons.append("结构HL")
            else:
                reasons.append("结构未配合")
    # 趋势重心：首尾三分之一中位数漂移，独立于结构形态；顺向/逆向对称 ±2
    gravity_dir = 0  # 1 顺向 / -1 逆向 / 0 中性
    head = [pr for t, pr in pts if t <= t0 + span / 3.0]
    tail = [pr for t, pr in pts if t >= t0 + span * 2.0 / 3.0]
    if head and tail:
        mh, mt = _median(head), _median(tail)
        drift = mt - mh
        if drift != 0:
            favorable = drift < 0 if direction == "short" else drift > 0
            gravity_dir = 1 if favorable else -1
            if favorable:
                score += STALL_WEIGHT_GRAVITY; gravity_ok = True
                reasons.append("重心下移" if direction == "short" else "重心上移")
            else:
                score -= STALL_WEIGHT_GRAVITY
                reasons.append("重心逆向")
    # 位置：回撤/反弹幅度（上限随波动自适应）
    pct = (st or {}).get("high_pct" if direction == "short" else "low_pct")
    if pct is not None:
        if STALL_NEAR_PCT <= pct <= retrace_max:
            score += 1
            reasons.append("回撤适中" if direction == "short" else "反弹适中")
        elif pct < STALL_NEAR_PCT:
            reasons.append("贴极值横盘")
        else:
            reasons.append("已走远,盈亏比压缩")
    # 区间宽度（波动背景，阈值随自适应因子缩放）
    if range_pct is not None:
        if range_pct >= range_wide:
            score += 1; reasons.append("区间宽度够")
        elif range_pct < range_narrow:
            score -= 1; reasons.append("区间过窄,噪音")
    # 量价联动：萎缩+重心顺向加分；萎缩+逆向不加分；放大+逆向扣分；放大顺向中性
    vol_ratio = _stall_vol_ratio(vol_series) if vol_series else None
    if not vol_series:
        missing.append("量能")
    elif vol_ratio is None:
        missing.append("量能")
        reasons.append("量能无数据")
    elif vol_ratio < STALL_GRADE_VOL_CONTRACT:
        if gravity_dir == 1:
            score += 1; reasons.append("缩量顺向")
        elif gravity_dir == -1:
            reasons.append("缩量逆向")
        else:
            reasons.append("量能萎缩")
    elif vol_ratio > STALL_GRADE_VOL_EXPAND:
        if gravity_dir == -1:
            score -= 1; reasons.append("放量逆向")
        else:
            reasons.append("放量顺向")
    # 关键位：极值贴近昨结/当日高低/整数关口等，写明具体是哪个
    ext_price = low if direction == "long" else high
    has_levels = bool(key_levels)
    if not has_levels:
        missing.append("关键位")
    elif ext_price > 0:
        near = stall_nearest_level(ext_price, key_levels)
        if near:
            tag = near["label"]
            score += 1
            reasons.append("关键位附近(%s)" % tag if tag else "关键位附近")
    # 外盘共振：伦敦金同向加分、逆向扣分；0 为持平/无数据，按中性不加减
    if ext_trend:
        aligned = (ext_trend > 0) == (direction == "long")
        if aligned:
            score += 1; reasons.append("外盘同向")
        else:
            score -= 1; reasons.append("外盘逆向")
    if direction == "long":
        grade = ("A" if score >= STALL_GRADE_LONG_A_SCORE
                 else "B" if score >= STALL_GRADE_LONG_B_SCORE else "C")
    else:
        reasons.append("做空信号偏弱,需更强确认")
        if score >= short_a_score and structure_ok and gravity_ok:
            grade = "A"
        elif score >= STALL_GRADE_SHORT_B_SCORE:
            grade = "B"
            if score >= short_a_score and not (structure_ok and gravity_ok):
                reasons.append("做空A级需结构+重心配合")
        else:
            grade = "C"
    if missing:
        reasons.append("数据不全(%s),等级仅供参考" % "、".join(missing))
    return {"grade": grade, "score": score, "reasons": reasons,
            "reasons_display": stall_trim_reasons(reasons),
            "range_pct": range_pct, "vol_ratio": vol_ratio, "missing": missing}


def stall_serialize(series, alerted, acc, trade_key, vol=None, box=None):
    """持久化序列/已提醒方向/累计交易秒/交易日 key 为可 JSON 化结构。

    vol 为可选累计成交量序列 [(trade_sec, cumvol)]，旧文件无此字段可正常恢复。
    """
    payload = {
        "trade_key": str(trade_key or ""),
        "acc": round(float(acc), 3),
        "series": [[round(float(s), 3), float(p)] for s, p in series],
        "alerted": sorted(set(str(x) for x in (alerted or []))),
    }
    if vol is not None:
        payload["vol"] = [[round(float(s), 3), float(v)] for s, v in vol]
    if box:
        payload["box"] = {"high": float(box["high"]), "low": float(box["low"]),
                          "trade_key": str(box.get("trade_key") or "")}
    return payload


def stall_restore(payload, today_key):
    """校验持久化结构与交易日一致；返回 {trade_key, acc, series, alerted}，否则 None。

    跨交易日、文件损坏、series 非法均丢弃（返回 None）。
    """
    if not isinstance(payload, dict):
        return None
    tk = str(payload.get("trade_key") or "")
    if not tk or tk != str(today_key or ""):
        return None
    raw = payload.get("series")
    if not isinstance(raw, list):
        return None
    series = []
    for row in raw:
        try:
            s = float(row[0])
            p = float(row[1])
            if p > 0:
                series.append((s, p))
        except Exception:
            continue
    if not series:
        return None
    al = payload.get("alerted")
    alerted = {x for x in (al or []) if x in ("high", "low")} if isinstance(al, list) else set()
    vol = []
    raw_vol = payload.get("vol")
    if isinstance(raw_vol, list):
        for row in raw_vol:
            try:
                s_, v_ = float(row[0]), float(row[1])
                if v_ > 0:
                    vol.append((s_, v_))
            except Exception:
                continue
    box = None
    raw_box = payload.get("box")
    if isinstance(raw_box, dict):
        bh = safe_float(raw_box.get("high"), 0.0)
        bl = safe_float(raw_box.get("low"), 0.0)
        if bh > bl > 0 and str(raw_box.get("trade_key") or "") == tk:
            box = {"high": bh, "low": bl, "trade_key": tk}
    return {
        "trade_key": tk,
        "acc": safe_float(payload.get("acc", 0.0), 0.0),
        "series": series,
        "alerted": alerted,
        "vol": vol,
        "box": box,
    }


def stall_breakout(box, price, buffer_pct=STALL_BREAKOUT_BUFFER_PCT):
    """箱体突破判定：破上沿超缓冲='up'，破下沿超缓冲='down'，否则 None。"""
    if not isinstance(box, dict):
        return None
    high = safe_float(box.get("high"), 0.0)
    low = safe_float(box.get("low"), 0.0)
    price = safe_float(price, 0.0)
    if not (high > low > 0 and price > 0):
        return None
    if price > high * (1.0 + buffer_pct / 100.0):
        return "up"
    if price < low * (1.0 - buffer_pct / 100.0):
        return "down"
    return None


def stall_invalidated(direction, box, price, buffer_pct=STALL_BREAKOUT_BUFFER_PCT):
    """顺势信号失效：价格反向突破触发时 2h 区间的另一边。

    direction: long(做多)/short(做空)。long 失效=下破区间下沿；short 失效=上破区间上沿。
    box: {high, low}；price 现价。返回 True 表示反向破位、信号失效。
    """
    brk = stall_breakout(box, price, buffer_pct)
    if brk is None:
        return False
    if direction == "long":
        return brk == "down"
    if direction == "short":
        return brk == "up"
    return False


def stall_xag_diverge(direction, ext_status):
    """伦敦银背离判定：沪银停滞信号时，伦敦银同窗口内仍顺势走（未停滞）。

    long 做多：伦敦银低点未停滞（仍在创新低）-> 背离；
    short 做空：伦敦银高点未停滞（仍在创新高）-> 背离。
    ext_status 为 stall_status(伦敦银序列) 的结果 dict；数据不足/缺字段不降级。
    返回 {"diverge": bool, "note": str|None}。
    """
    if not isinstance(ext_status, dict) or not ext_status.get("enough"):
        return {"diverge": False, "note": None}
    if direction == "long":
        still_moving = not ext_status.get("low_stale", True)
    elif direction == "short":
        still_moving = not ext_status.get("high_stale", True)
    else:
        return {"diverge": False, "note": None}
    if still_moving:
        return {"diverge": True, "note": "伦敦银未停滞"}
    return {"diverge": False, "note": None}


def stall_xag_market_closed(series, fetched_age_sec,
                           flat_tol_pct=XAG_CLOSED_FLAT_TOL_PCT,
                           fetch_max_age=XAG_CLOSED_FETCH_MAX_AGE,
                           min_sample=XAG_CLOSED_MIN_SAMPLE):
    """判定伦敦银外盘是否休市/价格定格（不按日期硬编码）。

    依据两条可观测信号，任一成立即视为休市：
      1) 数据陈旧：行情戳距现在超过 fetch_max_age 秒，或从未拿到价；
      2) 价格定格：序列内有效报价在 flat_tol_pct 内长时间不动。
    series: [(ts, price)]；fetched_age_sec: _fetched_at 距现在秒数，None=从未成功。
    返回 {"closed": bool, "reason": str|None}。
    """
    if fetched_age_sec is None:
        return {"closed": True, "reason": "外盘无数据"}
    try:
        age = float(fetched_age_sec)
    except Exception:
        return {"closed": True, "reason": "外盘数据异常"}
    if age > fetch_max_age:
        return {"closed": True, "reason": "外盘数据陈旧"}
    prices = []
    if isinstance(series, list):
        for _, p in series:
            v = safe_float(p, 0.0)
            if v > 0:
                prices.append(v)
    if len(prices) >= min_sample:
        lo, hi, base = min(prices), max(prices), prices[-1]
        if base > 0 and (hi - lo) / base * 100.0 <= flat_tol_pct:
            return {"closed": True, "reason": "外盘价格定格"}
    return {"closed": False, "reason": None}


def stall_log_append(records, rec, cap=STALL_LOG_CAP):
    """触发记录追加并截断到最近 cap 条；records 非 list 时从空开始。"""
    out = list(records) if isinstance(records, list) else []
    if isinstance(rec, dict):
        out.append(rec)
    if cap and len(out) > cap:
        out = out[-cap:]
    return out


def stall_outcome(rec, later_price):
    """触发后收益%：按信号方向计（做多涨为正、做空跌为正、双停滞按原始涨跌）。"""
    if not isinstance(rec, dict):
        return None
    base = safe_float(rec.get("price"), 0.0)
    later = safe_float(later_price, 0.0)
    if base <= 0 or later <= 0:
        return None
    pct = (later - base) / base * 100.0
    return -pct if rec.get("direction") == "short" else pct


def stall_adaptive_factor(series, base_pct=STALL_ADAPT_BASE_PCT):
    """近2h实现波动(振幅%) -> 阈值缩放因子，钳制 [MIN,MAX]；样本不足回退 1.0。"""
    pts = []
    for row in series or []:
        try:
            p = float(row[1])
        except Exception:
            continue
        if p > 0:
            pts.append(p)
    if len(pts) < 3:
        return 1.0
    hi, lo = max(pts), min(pts)
    if lo <= 0:
        return 1.0
    amp = (hi - lo) / lo * 100.0
    if amp <= 0:
        return STALL_ADAPT_FACTOR_MIN
    factor = amp / base_pct
    return min(STALL_ADAPT_FACTOR_MAX, max(STALL_ADAPT_FACTOR_MIN, factor))


def stall_round_level(price, step=STALL_LEVEL_STEP):
    """最近整数关口（沪银每 step 元一档）；非法返回 None。"""
    p = safe_float(price, 0.0)
    if p <= 0:
        return None
    return round(p / step) * step


def stall_nearest_level(ext_price, levels, near_pct=STALL_GRADE_KEY_LEVEL_NEAR_PCT):
    """极值在任一关键位 near_pct 内，返回 {label, price, pct}；否则 None。

    levels 元素为 (价位, 标签) 或裸价位；裸价位标签留空。
    """
    ext = safe_float(ext_price, 0.0)
    if ext <= 0:
        return None
    best, best_lv, best_pct = None, 0.0, None
    for item in levels or []:
        if isinstance(item, (tuple, list)):
            lv, label = safe_float(item[0], 0.0), str(item[1] or "")
        else:
            lv, label = safe_float(item, 0.0), ""
        if lv <= 0:
            continue
        d = abs(ext - lv) / lv * 100.0
        if best_pct is None or d < best_pct:
            best, best_lv, best_pct = label, lv, d
    if best is not None and best_pct <= near_pct:
        return {"label": best, "price": best_lv, "pct": best_pct}
    return None


def stall_trim_reasons(reasons, limit=STALL_REASON_MAX):
    """弹窗理由精简：结构/重心优先，其余按原序补齐，最多 limit 条。"""
    rs = list(reasons or [])
    if len(rs) <= limit:
        return rs
    pri = [r for r in rs if ("结构" in r or "重心" in r)]
    rest = [r for r in rs if r not in pri]
    return (pri + rest)[:limit]


def stall_resolve_tag(rec, later_price, now_acc, today_key,
                      target_pct=STALL_TARGET_PCT,
                      buffer_pct=STALL_BREAKOUT_BUFFER_PCT, prev_tag=None):
    """结局打标：4h 交易秒内先破极值=失效，先顺向走出 target_pct=兑现，否则未定。

    跨交易日/旧记录(无 acc)返回 None；方向仅 long/short 参与打标。
    prev_tag 已为 兑现/失效 时先到先得，直接锁定结案，互不翻转。
    """
    if prev_tag in ("兑现", "失效"):
        return prev_tag
    if not isinstance(rec, dict):
        return None
    rk = str(rec.get("trade_key") or "")
    if rk and rk != str(today_key or ""):
        return None
    if "acc" not in rec or rec.get("acc") is None:
        return None
    later = safe_float(later_price, 0.0)
    base = safe_float(rec.get("price"), 0.0)
    high = safe_float(rec.get("high"), 0.0)
    low = safe_float(rec.get("low"), 0.0)
    direction = rec.get("direction")
    if later <= 0 or base <= 0 or direction not in ("long", "short"):
        return None
    if direction == "long" and low > 0 and later < low * (1 - buffer_pct / 100.0):
        return "失效"
    if direction == "short" and high > 0 and later > high * (1 + buffer_pct / 100.0):
        return "失效"
    if direction == "long" and later >= base * (1 + target_pct / 100.0):
        return "兑现"
    if direction == "short" and later <= base * (1 - target_pct / 100.0):
        return "兑现"
    return "未定"


def stall_session_label(now_dt):
    """触发时段标注：夜盘 / 上午 / 下午 / 其他（休市段归其他）。入参 naive 北京时间。"""
    if not isinstance(now_dt, datetime.datetime):
        return "其他"
    hm = now_dt.hour * 60 + now_dt.minute
    if hm >= 21 * 60 or hm <= 2 * 60 + 30:
        return "夜盘"
    if 9 * 60 <= hm <= 11 * 60 + 30:
        return "上午"
    if 13 * 60 + 30 <= hm <= 15 * 60:
        return "下午"
    return "其他"


def stall_macro_alert(events, now, within_min=STALL_MACRO_WINDOW_MIN,
                      important=STALL_IMPORTANT_KEYS):
    """宏观预警：未来 within_min 分钟内有重磅数据 → 命中并给出打乱理由；无日历数据注明。

    events: [{name, short?, time: datetime}]；now: datetime。
    返回 {hit, label, reason, no_data}。
    """
    if not events:
        return {"hit": False, "label": None, "reason": "宏观日历无数据", "no_data": True}
    if now is None:
        return {"hit": False, "label": None, "reason": None, "no_data": False}
    win = within_min * 60.0
    best = None
    for ev in events:
        if not isinstance(ev, dict):
            continue
        t = ev.get("time")
        if not isinstance(t, datetime.datetime):
            continue
        delta = (t - now).total_seconds()
        if 0 <= delta <= win:
            name = str(ev.get("name") or "")
            if any(k in name for k in important):
                if best is None or delta < best[0]:
                    best = (delta, ev)
    if best is None:
        return {"hit": False, "label": None, "reason": None, "no_data": False}
    ev = best[1]
    short = str(ev.get("short") or ev.get("name") or "")
    return {"hit": True, "label": short,
            "reason": "%d分钟内有%s数据，信号易被打乱" % (within_min, short),
            "no_data": False}


def stall_downgrade(grade):
    """宏观扰动降一档：A→B、B→C，C 保持 C。"""
    return {"A": "B", "B": "C"}.get(grade, grade)


def stall_market_bias(price, prev_settle, deadband_pct=STALL_TREND_DEADBAND_PCT):
    """当日趋势偏向：现价高于昨结超死区=up，低于=down，±死区内=flat；基准无效返回 None。"""
    price = safe_float(price, 0.0)
    base = safe_float(prev_settle, 0.0)
    if price <= 0 or base <= 0:
        return None
    dev = (price - base) / base * 100.0
    if dev > deadband_pct:
        return "up"
    if dev < -deadband_pct:
        return "down"
    return "flat"


def stall_trend(price, prev_settle, direction, deadband_pct=STALL_TREND_DEADBAND_PCT):
    """顺势/逆势/震荡判定。

    direction: long/short。做多+涨势、做空+跌势=顺势；做多+跌势、做空+涨势=逆势；
    震荡不标注。返回 {"trend": 顺势/逆势/震荡, "bias": up/down/flat/None,
    "reason": 顺势信号/逆势信号，胜率低/None}。
    """
    bias = stall_market_bias(price, prev_settle, deadband_pct)
    if bias is None or direction not in ("long", "short"):
        return {"trend": "震荡", "bias": bias, "reason": None}
    if bias == "flat":
        return {"trend": "震荡", "bias": bias, "reason": None}
    aligned = (direction == "long" and bias == "up") or \
              (direction == "short" and bias == "down")
    if aligned:
        return {"trend": "顺势", "bias": bias, "reason": "顺势信号"}
    return {"trend": "逆势", "bias": bias, "reason": "逆势信号，胜率低"}


def stall_trend_adjust(grade, trend):
    """逆势信号降一档（A→B、B→C）；顺势/震荡不升档、不改级。"""
    if trend == "逆势":
        return stall_downgrade(grade)
    return grade


def stall_trend_age(trend_since, bias, acc, trade_key, max_hours=STALL_TREND_MAX_HOURS):
    """跟踪当前趋势已持续的交易小时数；bias 或交易日变化即重置计时。

    trend_since: 上轮 {"bias", "acc", "trade_key"}（交易秒累计），缺省为空。
    返回 {"since": 新状态, "hours": 已持续交易小时, "stale": 是否超 max_hours}。
    """
    old = trend_since if isinstance(trend_since, dict) else {}
    acc = safe_float(acc, 0.0)
    if old.get("bias") != bias or old.get("trade_key") != trade_key:
        since = {"bias": bias, "acc": acc, "trade_key": trade_key}
        hours = 0.0
    else:
        since = old
        hours = max(0.0, (acc - safe_float(old.get("acc"), 0.0)) / 3600.0)
    return {"since": since, "hours": hours, "stale": hours > max_hours}


def stall_position_note(direction, pos):
    """持仓关联标注：同向→已持有多/空单；反向→与当前持仓反向；无持仓/读不到返回 None。

    pos: {lots, is_long} 或 None。
    """
    if not isinstance(pos, dict):
        return None
    lots = safe_float(pos.get("lots"), 0.0)
    if lots <= 0:
        return None
    is_long = bool(pos.get("is_long"))
    if direction == "long":
        return "已持有多单" if is_long else "与当前持仓反向"
    if direction == "short":
        return "已持有空单" if not is_long else "与当前持仓反向"
    return None


def stall_repeat_check(state, direction, acc, breakout=False,
                       window_sec=STALL_REPEAT_WINDOW_SEC):
    """重复提醒状态机：同方向首次放行；再停滞满 window_sec 交易秒可再弹一次（持续停滞）；
    之后不再重复；breakout=True 突破极值后重置该方向计数。

    state: {direction: {acc, count}}；返回 {allow, repeated, state}（新 state 副本）。
    """
    state = dict(state or {})
    cur = dict(state.get(direction) or {"acc": None, "count": 0})
    if breakout:
        cur = {"acc": None, "count": 0}
        state[direction] = cur
        return {"allow": False, "repeated": False, "state": state}
    acc = safe_float(acc, 0.0)
    count = int(cur.get("count") or 0)
    first = cur.get("acc")
    if count == 0:
        state[direction] = {"acc": acc, "count": 1}
        return {"allow": True, "repeated": False, "state": state}
    if count < 2 and first is not None and acc >= safe_float(first, 0.0) + window_sec:
        state[direction] = {"acc": first, "count": 2}
        return {"allow": True, "repeated": True, "state": state}
    state[direction] = cur
    return {"allow": False, "repeated": False, "state": state}


def stall_source_note(source):
    """数据源标注：东财为新浪失败后的兜底源，提示价格可能延迟；其余返回 None。"""
    if str(source or "") == "东财":
        return "行情源为兜底，价格可能延迟"
    return None


def stall_review_summary(records):
    """按信号等级 A/B/C 分组复盘：条数、1h/4h 已出结果数、胜率、平均收益。

    records: [{grade, outcome_1h, outcome_4h}, ...]；坏条目、空结果跳过。
    返回 {grade: {n, n1, win1, winrate1, avg1, n4, win4, winrate4, avg4}, "total": ...}，
    样本不足时胜率/均值为 None。
    """
    def _bucket():
        return {"n": 0, "n1": 0, "win1": 0, "sum1": 0.0,
                "n4": 0, "win4": 0, "sum4": 0.0,
                "tag_win": 0, "tag_lose": 0}

    def _stats(b):
        resolved = b["tag_win"] + b["tag_lose"]
        return {
            "n": b["n"],
            "n1": b["n1"], "win1": b["win1"],
            "winrate1": (b["win1"] / b["n1"]) if b["n1"] else None,
            "avg1": (b["sum1"] / b["n1"]) if b["n1"] else None,
            "n4": b["n4"], "win4": b["win4"],
            "winrate4": (b["win4"] / b["n4"]) if b["n4"] else None,
            "avg4": (b["sum4"] / b["n4"]) if b["n4"] else None,
            "tag_win": b["tag_win"], "tag_lose": b["tag_lose"],
            "tag_resolved": resolved,
            "tag_rate": (b["tag_win"] / resolved) if resolved else None,
        }

    groups, tot = {}, _bucket()
    by_session, by_source, by_trend, by_dir = {}, {}, {}, {}

    def _fill(b, rec):
        tag = str(rec.get("outcome_tag") or "").strip()
        if tag == "兑现":
            b["tag_win"] += 1
        elif tag == "失效":
            b["tag_lose"] += 1
        for key, nk, wk, sk in (("outcome_1h", "n1", "win1", "sum1"),
                                ("outcome_4h", "n4", "win4", "sum4")):
            v = rec.get(key)
            v = safe_float(v, None) if v is not None else None
            if v is None:
                continue
            b[nk] += 1
            b[sk] += v
            if v > 0:
                b[wk] += 1

    for rec in records or []:
        if not isinstance(rec, dict):
            continue
        grade = str(rec.get("grade") or "?").strip() or "?"
        g = groups.setdefault(grade, _bucket())
        g["n"] += 1
        tot["n"] += 1
        _fill(g, rec)
        _fill(tot, rec)
        sess = str(rec.get("session") or "未知").strip() or "未知"
        bs = by_session.setdefault(sess, _bucket())
        bs["n"] += 1
        _fill(bs, rec)
        src = str(rec.get("source") or "未知").strip() or "未知"
        bsrc = by_source.setdefault(src, _bucket())
        bsrc["n"] += 1
        _fill(bsrc, rec)
        trend = str(rec.get("trend") or "未知").strip() or "未知"
        btr = by_trend.setdefault(trend, _bucket())
        btr["n"] += 1
        _fill(btr, rec)
        direction = str(rec.get("direction") or "").strip()
        if direction in ("long", "short"):
            bd = by_dir.setdefault(direction, _bucket())
            bd["n"] += 1
            _fill(bd, rec)
    out = {k: _stats(b) for k, b in groups.items()}
    out["total"] = _stats(tot)
    out["by_session"] = {k: _stats(b) for k, b in by_session.items()}
    out["by_source"] = {k: _stats(b) for k, b in by_source.items()}
    out["by_trend"] = {k: _stats(b) for k, b in by_trend.items()}
    out["by_dir"] = {k: _stats(b) for k, b in by_dir.items()}
    return out


def stall_review_due(rec, now_acc, today_key):
    """复盘回填到期判定（按交易秒，非墙钟）。

    返回 {"state": ..., "diff": 交易秒差或 None}：
      cross_day  记录属于其他交易日，不再回填，由上层标注跨日
      legacy     旧记录无 acc 字段，跳过不回填
      ok         同交易日，diff 为距触发时的交易秒差
    """
    if not isinstance(rec, dict):
        return {"state": "bad", "diff": None}
    rk = str(rec.get("trade_key") or "")
    if rk and rk != str(today_key or ""):
        return {"state": "cross_day", "diff": None}
    if "acc" not in rec or rec.get("acc") is None:
        return {"state": "legacy", "diff": None}
    diff = safe_float(now_acc, 0.0) - safe_float(rec.get("acc"), 0.0)
    return {"state": "ok", "diff": max(diff, 0.0)}


def _fmt_pct(v):
    if v is None:
        return "--"
    return ("+%.2f%%" % v) if v >= 0 else ("%.2f%%" % v)


def _fmt_winrate(w):
    return "样本不足" if w is None else ("胜率%d%%" % round(w * 100))


def _fmt_tagrate(w):
    return "样本不足" if w is None else ("兑现率%d%%" % round(w * 100))


def stall_review_text(summary):
    """把 stall_review_summary 结果格式化为说人话的复盘文本（每行一个等级）。"""
    if not isinstance(summary, dict):
        return "暂无复盘样本"
    tot = summary.get("total") or {}
    if not tot.get("n"):
        return "暂无复盘样本"
    def _group_line(label, s):
        return "%s %d次，1小时%s 平均%s，4小时%s 平均%s，%s" % (
            label, s["n"], _fmt_winrate(s["winrate1"]), _fmt_pct(s.get("avg1")),
            _fmt_winrate(s["winrate4"]), _fmt_pct(s.get("avg4")),
            _fmt_tagrate(s.get("tag_rate")))

    order = ["A", "B", "C"]
    skip = ("total", "by_session", "by_source", "by_trend")
    grades = [g for g in order if g in summary]
    grades += [g for g in summary if g not in order and g not in skip]
    lines = []
    for g in grades:
        s = summary[g]
        if not s.get("n"):
            continue
        lines.append(_group_line("%s级" % g, s))
    by_sess = summary.get("by_session") or {}
    if by_sess:
        lines.append("—— 按时段 ——")
        sess_order = ["夜盘", "上午", "下午", "其他"]
        for k in sess_order:
            if k in by_sess:
                lines.append(_group_line(k, by_sess[k]))
        for k, s in by_sess.items():
            if k not in sess_order:
                lines.append(_group_line(k, s))
    by_src = summary.get("by_source") or {}
    if by_src:
        lines.append("—— 按数据源 ——")
        for k, s in by_src.items():
            lines.append(_group_line(k, s))
    by_tr = summary.get("by_trend") or {}
    if by_tr:
        lines.append("—— 按顺势/逆势 ——")
        tr_order = ["顺势", "逆势", "震荡", "未知"]
        for k in tr_order:
            if k in by_tr:
                lines.append(_group_line(k, by_tr[k]))
        for k, s in by_tr.items():
            if k not in tr_order:
                lines.append(_group_line(k, s))
    return "\n".join(lines) if lines else "暂无复盘样本"


# ================================================================ 可配置参数
STALL_CFG_DEFAULTS = {
    "window_sec": 2 * 3600,      # 停滞窗口（交易秒）
    "short_a_score": 5,          # 做空 A 级门槛（还需结构+重心配合）
    "macro_window_min": 30,      # 宏观预警：未来多少分钟内重磅数据降档
    "trend_max_hours": STALL_TREND_MAX_HOURS,  # 顺势趋势超此时长(交易小时)不再弹
    "min_change_pct": STALL_MIN_CHANGE_PCT,    # 强顺势：当日涨跌幅低于此值(%)不弹
}


def _stall_cfg_num(raw, key, default, lo, hi):
    v = safe_float(raw.get(key), None)
    if v is None:
        return default
    return int(max(lo, min(hi, round(v))))


def _stall_cfg_float(raw, key, default, lo, hi):
    v = safe_float(raw.get(key), None)
    if v is None:
        return default
    return float(max(lo, min(hi, v)))


def stall_load_config(cfg):
    """读取 config.json 的 stall 段；缺失/非法回退默认值，不抛异常。

    返回 {"window_sec": int, "short_a_score": int, "macro_window_min": int}。
    """
    out = dict(STALL_CFG_DEFAULTS)
    if not isinstance(cfg, dict):
        return out
    raw = cfg.get("stall")
    if not isinstance(raw, dict):
        return out
    out["window_sec"] = _stall_cfg_num(raw, "window_sec", out["window_sec"], 300, 8 * 3600)
    out["short_a_score"] = _stall_cfg_num(raw, "short_a_score", out["short_a_score"], 1, 10)
    out["macro_window_min"] = _stall_cfg_num(raw, "macro_window_min", out["macro_window_min"], 1, 240)
    out["trend_max_hours"] = _stall_cfg_float(raw, "trend_max_hours", out["trend_max_hours"], 0.5, 24.0)
    out["min_change_pct"] = _stall_cfg_float(raw, "min_change_pct", out["min_change_pct"], 0.0, 100.0)
    return out


# ================================================================ 等级校准提示
STALL_GRADE_MIN_SAMPLE = 10  # 每组结案样本少于此数不做区分度判断


def stall_grade_discrimination(summary):
    """检查 A/B/C 兑现率是否按 A≥B≥C 排序；只报告，不自动改参数。

    summary 顶层 A/B/C 桶需含 tag_resolved、tag_rate（来自 stall_review_summary）。
    返回 {"warn": bool, "note": str}：样本不足不判断；倒挂才写异常警告。
    """
    if not isinstance(summary, dict):
        return {"warn": False, "note": "样本不足"}
    rates = {}
    for g in ("A", "B", "C"):
        b = summary.get(g)
        if not isinstance(b, dict):
            return {"warn": False, "note": "样本不足"}
        resolved = b.get("tag_resolved") or 0
        if resolved < STALL_GRADE_MIN_SAMPLE:
            return {"warn": False, "note": "样本不足"}
        rate = b.get("tag_rate")
        if rate is None:
            return {"warn": False, "note": "样本不足"}
        rates[g] = rate
    inverted = rates["A"] < rates["B"] or rates["B"] < rates["C"]
    note = "等级区分度异常，建议检查评分权重" if inverted else "正常"
    return {"warn": inverted, "note": note}


# ================================================================ 弹窗疲劳统计
STALL_POPUP_LIMIT = 6  # 单日超过此次数标注弹窗偏多


def _rec_dt(rec):
    ts = safe_float((rec or {}).get("ts"), None)
    if ts is None:
        return None
    try:
        return datetime.datetime.fromtimestamp(ts)
    except Exception:
        return None


def stall_popup_day(ts):
    """时间戳(epoch 秒) -> 本地日期 YYYY-MM-DD；不可解析返回 None。"""
    dt = _rec_dt({"ts": ts})
    return dt.strftime("%Y-%m-%d") if dt else None


def stall_popup_bump(tally, ts):
    """弹窗计数 +1，返回新 dict（不改动入参）；tally 为 {日期: 次数}。"""
    out = dict(tally) if isinstance(tally, dict) else {}
    day = stall_popup_day(ts)
    if day:
        out[day] = int(out.get(day, 0)) + 1
    return out


def stall_popup_recent(tally, now_dt, days=7):
    """近 days 天每日弹窗数，按日期升序；无记录的日期 n=0。

    返回 [{date, n, over}]，over=True 表示该日超过 STALL_POPUP_LIMIT。
    """
    today = now_dt.date()
    res = []
    for i in range(days - 1, -1, -1):
        d = today - datetime.timedelta(days=i)
        key = d.strftime("%Y-%m-%d")
        n = int((tally or {}).get(key, 0))
        res.append({"date": key, "n": n, "over": n > STALL_POPUP_LIMIT})
    return res


def stall_popup_text(tally, now_dt, days=7):
    """近7天弹窗计数说人话文本；单日超 6 次标注“弹窗偏多”。"""
    rows = stall_popup_recent(tally, now_dt, days)
    if not rows:
        return "弹窗样本不足"
    parts = []
    for r in rows:
        mmdd = r["date"][5:].replace("-", "/")
        seg = "%s %d次" % (mmdd, r["n"])
        if r["over"]:
            seg += "(弹窗偏多，考虑提高门槛)"
        parts.append(seg)
    return "近%d天弹窗：%s" % (days, "、".join(parts))


# ================================================================ 周度复盘报告
def _last_week_bounds(now_dt):
    """上一周（周一 00:00 ~ 周日 23:59:59）的朴素本地时间边界。"""
    today = now_dt.date()
    monday_this = today - datetime.timedelta(days=today.weekday())
    prev_monday = monday_this - datetime.timedelta(days=7)
    prev_sunday = prev_monday + datetime.timedelta(days=6)
    start = datetime.datetime.combine(prev_monday, datetime.time())
    end = datetime.datetime.combine(prev_sunday, datetime.time(23, 59, 59))
    return start, end


def _stall_week_bucket():
    return {"n": 0, "n1": 0, "win1": 0, "sum1": 0.0,
            "n4": 0, "win4": 0, "sum4": 0.0,
            "tag_win": 0, "tag_lose": 0}


def _stall_week_stats(b):
    resolved = b["tag_win"] + b["tag_lose"]
    return {
        "n": b["n"],
        "n1": b["n1"], "win1": b["win1"],
        "winrate1": (b["win1"] / b["n1"]) if b["n1"] else None,
        "avg1": (b["sum1"] / b["n1"]) if b["n1"] else None,
        "n4": b["n4"], "win4": b["win4"],
        "winrate4": (b["win4"] / b["n4"]) if b["n4"] else None,
        "avg4": (b["sum4"] / b["n4"]) if b["n4"] else None,
        "tag_win": b["tag_win"], "tag_lose": b["tag_lose"],
        "tag_resolved": resolved,
        "tag_rate": (b["tag_win"] / resolved) if resolved else None,
    }


def _stall_week_fill(b, rec):
    b["n"] += 1
    tag = str(rec.get("outcome_tag") or "").strip()
    if tag == "兑现":
        b["tag_win"] += 1
    elif tag == "失效":
        b["tag_lose"] += 1
    for key, nk, wk, sk in (("outcome_1h", "n1", "win1", "sum1"),
                            ("outcome_4h", "n4", "win4", "sum4")):
        v = rec.get(key)
        v = safe_float(v, None) if v is not None else None
        if v is None:
            continue
        b[nk] += 1
        b[sk] += v
        if v > 0:
            b[wk] += 1


def stall_weekly_report(records, now_dt):
    """汇总上周触发记录：等级/多空/时段分组的胜率、兑现率、平均收益。

    样本不足的桶胜率/兑现率/均值为 None；最佳/最差时段在无结案样本时为 None。
    返回结构化 dict，供 stall_weekly_text 渲染。
    """
    start, end = _last_week_bounds(now_dt)
    grades, dirs, sess = {}, {}, {}
    total = _stall_week_bucket()
    week_recs = []
    for rec in records or []:
        if not isinstance(rec, dict):
            continue
        dt = _rec_dt(rec)
        if dt is None or not (start <= dt <= end):
            continue
        week_recs.append(rec)
        g = str(rec.get("grade") or "?").strip() or "?"
        gb = grades.setdefault(g, _stall_week_bucket())
        _stall_week_fill(gb, rec)
        _stall_week_fill(total, rec)
        d = str(rec.get("direction") or "").strip()
        if d in ("long", "short"):
            db = dirs.setdefault(d, _stall_week_bucket())
            _stall_week_fill(db, rec)
        s = str(rec.get("session") or "未知").strip() or "未知"
        sb = sess.setdefault(s, _stall_week_bucket())
        _stall_week_fill(sb, rec)

    def _best_worst():
        rated = []
        for label, b in sess.items():
            st = _stall_week_stats(b)
            if st["tag_resolved"] > 0 and st["tag_rate"] is not None:
                rated.append((label, st["tag_rate"]))
        if not rated:
            return None, None
        rated.sort(key=lambda x: x[1])
        worst = {"label": rated[0][0], "tag_rate": rated[0][1]}
        best = {"label": rated[-1][0], "tag_rate": rated[-1][1]}
        return best, worst

    best, worst = _best_worst()
    return {
        "week_start": start.strftime("%Y-%m-%d"),
        "week_end": end.strftime("%Y-%m-%d"),
        "total": _stall_week_stats(total),
        "grades": {k: _stall_week_stats(b) for k, b in grades.items()},
        "dirs": {k: _stall_week_stats(b) for k, b in dirs.items()},
        "sessions": {k: _stall_week_stats(b) for k, b in sess.items()},
        "best_session": best,
        "worst_session": worst,
        "count": len(week_recs),
    }


def _stall_week_line(label, s):
    return "%s %d次，1小时%s 平均%s，4小时%s 平均%s，%s" % (
        label, s["n"], _fmt_winrate(s["winrate1"]), _fmt_pct(s["avg1"]),
        _fmt_winrate(s["winrate4"]), _fmt_pct(s["avg4"]), _fmt_tagrate(s.get("tag_rate")))


def stall_weekly_text(report):
    """周度复盘说人话文本；样本不足的项写“样本不足”，不硬算。"""
    if not isinstance(report, dict) or not report.get("count"):
        return "上周无停滞信号样本"
    lines = ["上周（%s~%s）触发 %d 次" % (
        report["week_start"], report["week_end"], report["count"])]
    for g in ("A", "B", "C"):
        s = report["grades"].get(g)
        if s and s["n"]:
            lines.append(_stall_week_line(g + "级", s))
    dmap = {"long": "做多", "short": "做空"}
    for d, label in dmap.items():
        s = report["dirs"].get(d)
        if s and s["n"]:
            lines.append(_stall_week_line(label, s))
        else:
            lines.append("%s：样本不足" % label)
    best, worst = report.get("best_session"), report.get("worst_session")
    if best:
        lines.append("最佳时段：%s 兑现率%d%%" % (
            best["label"], round(best["tag_rate"] * 100)))
    else:
        lines.append("最佳时段：样本不足")
    if worst:
        lines.append("最差时段：%s 兑现率%d%%" % (
            worst["label"], round(worst["tag_rate"] * 100)))
    else:
        lines.append("最差时段：样本不足")
    return "\n".join(lines)


# ---------------------------------------------------------------- 120分钟连跌提醒
TREND_DOWN_BARS = 3
# 回测参考（仅口径留档，不进主界面文案）：42 次，下一根跌 59.5%，平均 -0.185%


def _valid_close(v):
    f = safe_float(v, 0.0)
    return f if f > 0 and math.isfinite(f) else None


def falling_bars(closes, bars=TREND_DOWN_BARS):
    """一段升序收盘价序列（最新在尾），判定最近 bars 根是否严格一根比一根低。

    返回 {"trigger": bool, "closes": [三根(旧->新)]}；不足根、走平或走高不触发。
    """
    vals = [_valid_close(x) for x in (closes or [])]
    vals = [v for v in vals if v is not None]
    if len(vals) < bars:
        return {"trigger": False, "closes": []}
    last = vals[-bars:]
    down = all(last[i + 1] < last[i] for i in range(len(last) - 1))
    return {"trigger": down, "closes": last if down else []}


def trend_down_initial_state():
    """连跌提醒状态机初始态：{locked, prev, last3}。"""
    return {"locked": False, "prev": None, "last3": []}


def _tail_down_streak(last3):
    """last3（旧->新）尾部连续严格走低的根数；走平/走高处断开。"""
    if not last3:
        return 0
    n = 1
    for i in range(len(last3) - 1, 0, -1):
        if last3[i] < last3[i - 1]:
            n += 1
        else:
            break
    return n


def trend_down_feed(state, close, bars=TREND_DOWN_BARS):
    """喂入最新一根 120 分钟收盘价，推进连跌状态机。

    - 维护最近 bars 根收盘 last3（旧->新）；满 bars 且严格一根比一根低即构成连跌。
    - 最新一根 >= 前一根（走高/走平）：解锁重置，允许新一轮再触发；无效价不推进。
    - 连跌成立且未锁定：首次触发，locked=True；已锁定不再重复提醒。
    返回 {"fire", "closes", "streak", "locked", "state"}（state 为新副本）。
    """
    st = dict(state or {})
    st.setdefault("locked", False)
    st.setdefault("prev", None)
    st.setdefault("last3", [])
    c = _valid_close(close)
    if c is None:
        return {"fire": False, "closes": [], "streak": _tail_down_streak(st.get("last3") or []),
                "locked": bool(st.get("locked")), "state": st}
    prev = _valid_close(st.get("prev"))
    last3 = list(st.get("last3") or [])
    reset = prev is not None and c >= prev
    if reset:
        st["locked"] = False  # 走高或走平：重置解锁，断开旧序列
        last3 = []
    else:
        last3.append(c)
        last3 = last3[-bars:]
    down = len(last3) >= bars and all(
        last3[i + 1] < last3[i] for i in range(len(last3) - 1))
    locked = bool(st.get("locked"))
    fire = False
    closes = []
    if down and not locked:
        fire = True
        locked = True
        closes = list(last3)
    st["locked"] = locked
    st["prev"] = c
    st["last3"] = last3
    return {"fire": fire, "closes": closes, "streak": _tail_down_streak(last3),
            "locked": locked, "state": st}


# ---------------------------------------------------------------- 120分钟阴阳翻转
def reversal_candle_color(open_, close):
    """单根阴阳：收阳(close>open) 'up'，收阴(close<open) 'down'，走平/无效 'flat'/None。"""
    o = safe_float(open_, 0.0)
    c = safe_float(close, 0.0)
    if o <= 0 or c <= 0 or not math.isfinite(o) or not math.isfinite(c):
        return None
    if c > o:
        return "up"
    if c < o:
        return "down"
    return "flat"


def reversal_initial_state():
    """翻转状态机初始态：{last_bar}（仅记最新根，用于同根去重）。"""
    return {"last_bar": ""}


def reversal_feed(state, bars, bar_time=""):
    """喂入一段已收盘 120 分钟 K 线序列（旧->新），判定最新根是否触发。

    前提：连续 3 根同色后出现第一根反向才弹；连续不足 3 根的翻转不弹。
    - 连续 3 阳后第一根阴：fire，direction='short'（做空，绿）
    - 连续 3 阴后第一根阳：fire，direction='long'（做多，红）
    - 同向 / 走平 / 样本不足：不 fire
    - 同一 bar_time 重复喂入不重复弹；新收盘根推进后才允许下一次。
    bars: [(open, close), ...]，旧->新。
    返回 {"fire", "direction", "color", "state"}（state 为新副本）。
    """
    st = dict(state or {})
    st.setdefault("last_bar", "")
    if bar_time and bar_time == st.get("last_bar"):
        return {"fire": False, "direction": None, "color": None, "state": st}
    seq = list(bars or [])
    colors = [reversal_candle_color(o, c) for o, c in seq]
    n = len(colors)
    fire = False
    direction = None
    color = colors[-1] if n else None
    if n >= 3:
        cur, prev = colors[-1], colors[-2]
        if cur in ("up", "down") and prev in ("up", "down") and cur != prev:
            streak = 1
            i = n - 3
            while i >= 0 and colors[i] == prev:
                streak += 1
                i -= 1
            if streak >= 3:
                fire = True
                direction = "short" if cur == "down" else "long"
    if bar_time:
        st["last_bar"] = bar_time
    return {"fire": fire, "direction": direction, "color": color, "state": st}


# ---------------------------------------------------------------- 成交复盘统计
def _review_bucket():
    return {"n": 0, "pnl": 0.0, "win": 0, "loss": 0, "flat": 0}


def _review_view(b):
    return {"n": b["n"], "pnl": round(b["pnl"], 2), "win": b["win"],
            "loss": b["loss"], "win_rate": (b["win"] / b["n"]) if b["n"] else None}


def deal_review_stats(close_rows, small_loss=500.0):
    """成交复盘统计：基于平仓笔归一化行。

    close_rows: [(date, session, side, lots, pnl), ...]；缺盈亏/脏行跳过。
      side   买/卖；session 日盘/夜盘。
    small_loss: 小亏区间 [-small_loss, 0)，小于该值计为大亏。
    返回总览、方向分组、时段分组、盈亏区间分档；样本为空时比率/极值为 None。
    """
    total = _review_bucket()
    by_side = {"买": _review_bucket(), "卖": _review_bucket()}
    by_session = {"日盘": _review_bucket(), "夜盘": _review_bucket()}
    buckets = {"盈利": 0, "小亏": 0, "大亏": 0}
    max_win = None
    max_loss = None

    for row in close_rows or []:
        try:
            session = str(row[1]).strip() or "未知"
            side = str(row[2]).strip()
            pnl = safe_float(row[4], None)
        except Exception:
            continue
        if pnl is None:
            continue
        if side not in ("买", "卖"):
            side = "未知"
        if session not in ("日盘", "夜盘"):
            session = "未知"

        total["n"] += 1
        total["pnl"] += pnl
        if pnl > 0:
            total["win"] += 1
        elif pnl < 0:
            total["loss"] += 1
        else:
            total["flat"] += 1

        sg = by_side.setdefault(side, _review_bucket())
        sg["n"] += 1
        sg["pnl"] += pnl
        if pnl > 0:
            sg["win"] += 1
        elif pnl < 0:
            sg["loss"] += 1
        else:
            sg["flat"] += 1

        eg = by_session.setdefault(session, _review_bucket())
        eg["n"] += 1
        eg["pnl"] += pnl
        if pnl > 0:
            eg["win"] += 1
        elif pnl < 0:
            eg["loss"] += 1
        else:
            eg["flat"] += 1

        if pnl > 0:
            buckets["盈利"] += 1
        elif pnl < -small_loss:
            buckets["大亏"] += 1
        elif pnl == 0:
            pass  # 持平笔不计入盈亏区间桶（已计入 total.flat）
        else:
            buckets["小亏"] += 1

        if max_win is None or pnl > max_win:
            max_win = pnl
        if max_loss is None or pnl < max_loss:
            max_loss = pnl

    return {
        "n": total["n"],
        "total_pnl": round(total["pnl"], 2),
        "avg_pnl": (round(total["pnl"] / total["n"], 2) if total["n"] else None),
        "win": total["win"], "loss": total["loss"], "flat": total["flat"],
        "win_rate": (total["win"] / total["n"]) if total["n"] else None,
        "max_win": max_win,
        "max_loss": max_loss,
        "by_side": {k: _review_view(v) for k, v in by_side.items()},
        "by_session": {k: _review_view(v) for k, v in by_session.items()},
        "buckets": buckets,
    }
