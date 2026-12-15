# -*- coding: utf-8 -*-
"""纯逻辑回归断言：不碰界面、不联网、不改生产代码。
运行：python test_rili_logic.py（在 D:\\rili 目录下；无 pytest 依赖）。
覆盖：safe_float、美/欧夏令时判断、成交分组小结、时段归类。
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

print("== 成交分组小结 _summarize_group ==")
summarize = create.ClockWindow._summarize_group  # 未绑定调用，方法体不访问 self

def row(moment, fee, pnl, session="夜盘"):
    return ["", "", session, moment, "", "", "", "", fee, pnl]

odd = [row("21:00", 5, 100), row("21:10", 6, 200), row("21:20", 7, 300)]
r = summarize(None, odd)
check("奇数笔 n=3", r["n"] == 3)
check("奇数笔剔最早(dropped)", r["dropped"] is True)
check("奇数笔盈亏=200+300", r["pnl"] == 500)
check("奇数笔手续费=6+7", r["fee"] == 13)
check("奇数笔净盈亏=487", r["net"] == 487)
check("奇数笔点数=487/15", abs(r["points"] - 487 / 15.0) < 1e-6)

even = [row("21:00", 5, 100), row("21:10", 6, 200)]
r = summarize(None, even)
check("偶数笔 n=2", r["n"] == 2)
check("偶数笔全算(未剔)", r["dropped"] is False)
check("偶数笔盈亏=300", r["pnl"] == 300)
check("偶数笔手续费=11", r["fee"] == 11)
check("偶数笔净盈亏=289", r["net"] == 289)

empty = summarize(None, [])
check("空组 n=0", empty["n"] == 0)
check("空组净额=0", empty["net"] == 0.0)

thin = summarize(None, [["", "", "夜盘", "21:00"]])
check("缺列容错不崩", thin["n"] == 1 and thin["pnl"] == 0.0 and thin["fee"] == 0.0)

print("== 当日T汇总 _summarize_t ==")
summarize_t = create.ClockWindow._summarize_t

def trow(direction, price, lots, fee, pnl, oc="开"):
    return ["ag2702", "20261215", "日盘", "13:00", direction, oc, str(price), str(lots), str(fee), str(pnl)]

t1 = [trow("卖", 10203, 1, 11.49, 0), trow("买", 10168, 1, 11.45, -525, "平今")]
r = summarize_t(None, t1)
check("T 笔数=2", r["n"] == 2)
check("T 卖/买各1", r["sell_n"] == 1 and r["buy_n"] == 1)
check("T 毛点差=10203-10168=+35", r["gross_pts"] == 35.0)
check("T 盈亏=-525", r["pnl"] == -525.0)
check("T 手续费=22.94", abs(r["fee"] - 22.94) < 1e-6)
check("T 净额=-547.94", abs(r["net"] - (-547.94)) < 1e-6)
check("T 净额折点=净额/15", abs(r["net_points"] - (-547.94) / 15.0) < 1e-6)

t2 = [trow("卖", 10060, 2, 11.33, 0), trow("买", 10095, 1, 11.37, -525, "平今")]
r2 = summarize_t(None, t2)
check("T 手数加权毛点差=10060*2-10095=10025", r2["gross_pts"] == 10025.0)
check("T 多手卖笔数=1", r2["sell_n"] == 1)

t3 = t1 + [trow("买", 9901, 1, 11.35, 9165, "平昨")]
r3 = summarize_t(None, t3)
check("T 剔除平昨笔数=2", r3["n"] == 2)
check("T 剔除平昨盈亏不计", r3["pnl"] == -525.0)
check("T 剔除平昨手续费不计", abs(r3["fee"] - 22.94) < 1e-6)
check("T 毛点差买入腿含平昨", r3["buy_n"] == 2 and r3["gross_pts"] == 10203 - 10168 - 9901)

empty_t = summarize_t(None, [])
check("T 空组毛点差=0", empty_t["gross_pts"] == 0.0 and empty_t["net"] == 0.0)

print("== T 窗口冻结 _t_window_rows ==")
class _Stub:
    _classify_session = create.ClockWindow._classify_session

def wrow(date, session, moment):
    return ["ag2702", date, session, moment, "卖", "开", "10000", "1", "11", "0"]

wdeals = [
    wrow("20261215", "日盘", "10:00"),  # 今日日盘
    wrow("20261214", "夜盘", "22:00"),  # 昨夜盘
    wrow("20261215", "夜盘", "21:30"),  # 今晚新夜盘
    wrow("20261214", "日盘", "13:00"),  # 上一日日盘
    wrow("20261213", "夜盘", "22:00"),  # 前前夜盘
]
day_now = datetime.datetime(2026, 12, 15, 10, 0)
evening_now = datetime.datetime(2026, 12, 15, 21, 30)

r_day = create.ClockWindow._t_window_rows(_Stub(), wdeals, day_now)
check("日盘时段纳入今日日盘+昨夜盘", len(r_day) == 2)
check("日盘时段排除今晚新夜盘", all(x[1] != "20261215" or x[2] != "夜盘" for x in r_day))

r_ev = create.ClockWindow._t_window_rows(_Stub(), wdeals, evening_now)
ev_keys = sorted(str(x[1]) + x[2] for x in r_ev)
check("夜盘开盘后冻结到上一交易日", ev_keys == ["20261213夜盘", "20261214日盘"])
check("夜盘开盘后排除今晚新夜盘与今日日盘", all(x[1] != "20261215" for x in r_ev))

print("== 时段归类 _classify_session ==")
classify = create.ClockWindow._classify_session

def rec(session, moment):
    return ["", "", session, moment]

check("时段含夜", classify(None, rec("夜盘", "21:30")) == "夜盘")
check("时段含日", classify(None, rec("日盘", "10:00")) == "日盘")
check("时刻22:30归夜盘", classify(None, rec("", "22:30")) == "夜盘")
check("时刻01:10归夜盘", classify(None, rec("", "01:10")) == "夜盘")
check("时刻10:00归日盘", classify(None, rec("", "10:00")) == "日盘")
check("时刻16:00非交易时段", classify(None, rec("", "16:00")) is None)
check("时刻为空", classify(None, rec("", "")) is None)
check("时刻非法", classify(None, rec("", "abc")) is None)

print()
if FAIL:
    print("FAILED: %d 项 -> %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("OK：纯逻辑断言全部通过，共 %d 项" % PASS)
