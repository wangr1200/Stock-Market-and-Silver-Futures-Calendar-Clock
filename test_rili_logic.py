# -*- coding: utf-8 -*-
"""纯逻辑回归断言：不碰界面、不联网、不改生产代码。
运行：python test_rili_logic.py（在 D:\\rili 目录下；无 pytest 依赖）。
覆盖：safe_float、美/欧夏令时判断。
"""
import os
import sys
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import create  # noqa: E402

FAIL = []
PASS = 0


def check(name, cond):
    global PASS
    if cond:
        PASS += 1
        print("  ok  %s" % name)
    else:
        FAIL.append(name)
        print("  FAIL %s" % name)


def dt(y, m, d, hh=0, mm=0):
    return datetime.datetime(y, m, d, hh, mm)


print("== safe_float ==")
check("None -> 0.0", create.safe_float(None) == 0.0)
check("int -> float", create.safe_float(9915) == 9915.0)
check("逗号千分位", create.safe_float("1,234.5") == 1234.5)
check("空串 -> default", create.safe_float("") == 0.0)
check("非法 -> default", create.safe_float("abc") == 0.0)
check("自定义 default", create.safe_float("xyz", -1.0) == -1.0)
check("数字串", create.safe_float("9915") == 9915.0)

print("== 美东夏令时 _is_us_dst ==")
check("1月非夏令时", create._is_us_dst(dt(2024, 1, 15, 12)) is False)
check("3月边界后入夏", create._is_us_dst(dt(2024, 3, 10, 15)) is True)
check("7月夏令时内", create._is_us_dst(dt(2024, 7, 1, 12)) is True)
check("11月边界后出夏", create._is_us_dst(dt(2024, 11, 3, 15)) is False)
check("12月非夏令时", create._is_us_dst(dt(2024, 12, 20, 12)) is False)
check("2025跨年1月非夏", create._is_us_dst(dt(2025, 1, 10, 12)) is False)
check("2025年7月夏令时内", create._is_us_dst(dt(2025, 7, 10, 12)) is True)

print("== 欧洲夏令时 _is_eu_dst ==")
check("1月非夏令时", create._is_eu_dst(dt(2024, 1, 15, 12)) is False)
check("3月边界后入夏", create._is_eu_dst(dt(2024, 3, 31, 10)) is True)
check("7月夏令时内", create._is_eu_dst(dt(2024, 7, 15, 12)) is True)
check("10月边界后出夏", create._is_eu_dst(dt(2024, 10, 27, 11)) is False)
check("12月非夏令时", create._is_eu_dst(dt(2024, 12, 10, 12)) is False)

print("== 对冲T小结 _t_offset_groups ==")
def _deal(date, session, direction, oc, lots, fee, pnl):
    return ("ag2702", date, session, "10:00:00", direction, oc, "10000",
            str(lots), ("%.2f" % fee), ("%.2f" % pnl))

# 夜盘对冲：2 卖开 对 2 买平（平今+平昨都算买）
deals_t = [
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "买", "平今", 1, 11.61, -660),
    _deal("20261215", "夜盘", "买", "平昨", 1, 11.55, 630),
    # 日盘不对冲：3 卖开 对 2 买平，应排除
    _deal("20261215", "日盘", "卖", "开", 1, 11.40, 0),
    _deal("20261215", "日盘", "卖", "开", 1, 11.39, 0),
    _deal("20261215", "日盘", "卖", "开", 1, 11.39, 0),
    _deal("20261215", "日盘", "买", "平今", 1, 11.37, -525),
    _deal("20261215", "日盘", "买", "平今", 1, 11.37, 495),
]
tg = create._t_offset_groups(deals_t)
check("仅对冲夜盘组入选", len(tg) == 1 and tg[0]["session"] == "夜盘")
check("卖开/买平各2手", tg and tg[0]["sell_lots"] == 2 and tg[0]["buy_lots"] == 2)
check("平仓盈亏 -30.00", tg and abs(tg[0]["pnl"] - (-30.0)) < 1e-6)
check("双边手续费 46.40", tg and abs(tg[0]["fee"] - 46.40) < 1e-6)
check("净赚 -76.40", tg and abs(tg[0]["net"] - (-76.40)) < 1e-6)
check("无成交返回空", create._t_offset_groups([]) == [])

print("== 期货交易日归并 _trade_date ==")
check("夜盘归次一交易日", create._trade_date("20261215", "夜盘") == "20261216")
check("日盘归当日", create._trade_date("20261215", "日盘") == "20261215")
check("周五夜盘顺延到下周一", create._trade_date("20261218", "夜盘") == "20261221")
check("周四夜盘归次日周五", create._trade_date("20261217", "夜盘") == "20261218")

deals_td = [
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "买", "平今", 1, 11.61, 100),
    _deal("20261215", "夜盘", "买", "平昨", 1, 11.55, 50),
    _deal("20261216", "日盘", "卖", "开", 1, 11.40, 0),
    _deal("20261216", "日盘", "卖", "开", 1, 11.39, 0),
    _deal("20261216", "日盘", "买", "平今", 1, 11.37, 200),
    _deal("20261216", "日盘", "买", "平今", 1, 11.37, -80),
]
tg2 = create._t_offset_groups(deals_td)
latest2 = max(g["trade_date"] for g in tg2)
tg2f = [g for g in tg2 if g["trade_date"] == latest2]
check("同交易日夜盘+日盘两行保留", len(tg2f) == 2)
check("日盘排在夜盘前", tg2f[0]["session"] == "日盘" and tg2f[1]["session"] == "夜盘")
check("两组都归 20261216", all(g["trade_date"] == "20261216" for g in tg2f))

print("== 交易日合并总盈亏 _trade_day_totals ==")
deals_tot = [
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "卖", "开", 1, 11.62, 0),
    _deal("20261215", "夜盘", "买", "平今", 1, 11.61, 100),
    _deal("20261215", "夜盘", "买", "平昨", 1, 11.55, 50),
    _deal("20261216", "日盘", "卖", "开", 1, 11.40, 0),
    _deal("20261216", "日盘", "买", "平今", 1, 11.37, -120),
    _deal("20261216", "日盘", "买", "平今", 1, 11.37, -80),
]
tot = create._trade_day_totals(deals_tot)
t16 = tot["20261216"]
check("合并平仓盈亏 -50.00", abs(t16["pnl"] - (-50.0)) < 1e-6)
check("合并双边费 80.54", abs(t16["fee"] - 80.54) < 1e-6)
check("合并净赚 -130.54", abs(t16["net"] - (-130.54)) < 1e-6)
check("合并不限对等: 卖3买4", t16["sell_lots"] == 3 and t16["buy_lots"] == 4)

print("== 持仓表成交腿数 _session_lots ==")
sl = create._session_lots(deals_tot)
check("夜盘归次一交易日 卖2买2", sl.get(("20261216", "夜盘")) == (2, 2))
check("日盘 卖1买2", sl.get(("20261216", "日盘")) == (1, 2))
check("空成交返回空", create._session_lots([]) == {})

print("== 成交排序键 _deal_time_key ==")
def _d(date, session, moment):
    return ("ag2702", date, session, moment, "卖", "开", "10000", "1", "0", "0")

d_night_late = _d("20261215", "夜盘", "23:45:58")
d_night_early = _d("20261215", "夜盘", "02:16:51")
d_day = _d("20261215", "日盘", "14:59:34")
order = sorted([d_night_late, d_night_early, d_day], key=create._deal_time_key, reverse=True)
check("夜盘凌晨02:16排在23:45之前", order[0] is d_night_early)
check("23:45 次之", order[1] is d_night_late)
check("日盘14:59 不跨午夜归一", order[2] is d_day)
check("凌晨键小时+24", create._deal_time_key(d_night_early)[1] == 26)
check("晚间键不加24", create._deal_time_key(d_night_late)[1] == 23)

print("== 持仓表夜盘/日盘两列 _parse_positions ==")
pos_values = [
    ["日期", "买卖", "夜盘持仓", "日盘持仓"],
    ["20261215", "卖", "12", "11"],
    ["20261216", "卖", "", "12"],
    ["20261214", "卖", "", ""],
]
ph, plast = create._parse_positions(pos_values)
check("空两手数行跳过", len(ph) == 2)
check("首行夜盘12日盘11", ph[0] == ("20261215", "卖", 12, 11))
check("次行夜盘0日盘12", ph[1] == ("20261216", "卖", 0, 12))
check("latest 取最后一条", plast == ("20261216", "卖", 0, 12))
lots_d = plast[3] if plast[3] > 0 else plast[2]
check("日盘优先取12", lots_d == 12)

pos_night_only = [
    ["日期", "买卖", "夜盘持仓", "日盘持仓"],
    ["20261216", "卖", "9", ""],
]
nh, nlast = create._parse_positions(pos_night_only)
n_lots = nlast[3] if nlast[3] > 0 else nlast[2]
check("日盘空回落夜盘9", n_lots == 9)

print("== 沪银合约归一化 _normalize_ag_contract ==")
check("小写 ag2704 -> AG2704", create._normalize_ag_contract("ag2704") == "AG2704")
check("大写 AG2704 -> AG2704", create._normalize_ag_contract("AG2704") == "AG2704")
check("非法值回退 AG0", create._normalize_ag_contract("xxx") == "AG0")
check("空串回退 AG0", create._normalize_ag_contract("") == "AG0")
check("主力连续 AG0 回退 AG0", create._normalize_ag_contract("AG0") == "AG0")

print("== Narwhal 公布值提取 _narwhal_pub ==")
_mock_ppi = {"values": [
    {"measure": "core_producer_price_change_yoy", "actual": 4.9, "consensus": 5.1, "unit": "percent", "transformation": "year_over_year"},
    {"measure": "producer_price_change_yoy", "actual": 5.7, "consensus": None, "unit": "percent", "transformation": "year_over_year"},
    {"measure": "producer_prices_yoy", "actual": None, "consensus": 5.9, "unit": "percent", "transformation": "year_over_year"},
]}
_pub = create._narwhal_pub(_mock_ppi, ["producer_price_change_yoy"])
check("PPI 年率实际值 5.7", str(_pub["actual"]) == "5.7")
check("预期回退总体 5.9（排除核心）", str(_pub["consensus"]) == "5.9")
check("unit percent 归一为 %", _pub["unit"] == "%")
check("无 actual 返回 None", create._narwhal_pub({"values": [{"measure": "x", "actual": None}]}, []) is None)
check("空 release 返回 None", create._narwhal_pub({}, []) is None)

print()
if FAIL:
    print("FAILED: %d 项 -> %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("OK：纯逻辑断言全部通过，共 %d 项" % PASS)
