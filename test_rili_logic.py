# -*- coding: utf-8 -*-
"""纯逻辑回归断言：只依赖 rili_logic，不碰界面、不联网、无 pytest 依赖。
运行：python test_rili_logic.py（任意目录均可；Windows/Linux 通用）。
覆盖：safe_float、夏令时、交易日/夜盘归属、合约归一化、佣金、盈亏拆分、
持仓解析、节假日统一表、快照槽位、涨跌幅颜色、新鲜度分类。
注：旧版测试里 _t_offset_groups/_trade_day_totals/_narwhal_pub 已不在
create.py 中（与现代码脱节），本次以 rili_logic 等价覆盖替代。
"""
import os
import sys
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rili_logic as L  # noqa: E402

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


def _deal(date, session, direction, oc, price, lots, fee, pnl="0",
          moment="10:00:00", contract="ag2704"):
    return (contract, date, session, moment, direction, oc, str(price),
            str(lots), ("%.2f" % L.safe_float(fee)), ("%.2f" % L.safe_float(pnl)))


print("== safe_float ==")
check("None -> 0.0", L.safe_float(None) == 0.0)
check("int -> float", L.safe_float(9915) == 9915.0)
check("逗号千分位", L.safe_float("1,234.5") == 1234.5)
check("空串 -> default", L.safe_float("") == 0.0)
check("非法 -> default", L.safe_float("abc") == 0.0)
check("自定义 default", L.safe_float("xyz", -1.0) == -1.0)
check("数字串", L.safe_float("9915") == 9915.0)
check("NaN 回退 default", L.safe_float(float("nan"), -1.0) == -1.0)
check("Inf 回退 default", L.safe_float("inf", -1.0) == -1.0)
check("成交日期两种格式", L.parse_trade_date("20261220") == datetime.date(2026, 12, 20)
      and L.parse_trade_date("2026-12-20") == datetime.date(2026, 12, 20)
      and L.parse_trade_date("bad") is None)

print("== 美东/欧洲夏令时 ==")
check("美1月非夏", L.is_us_dst(dt(2024, 1, 15, 12)) is False)
check("美3月边界后入夏", L.is_us_dst(dt(2024, 3, 10, 15)) is True)
check("美7月夏内", L.is_us_dst(dt(2024, 7, 1, 12)) is True)
check("美11月边界后出夏", L.is_us_dst(dt(2024, 11, 3, 15)) is False)
check("欧1月非夏", L.is_eu_dst(dt(2024, 1, 15, 12)) is False)
check("欧3月边界后入夏", L.is_eu_dst(dt(2024, 3, 31, 10)) is True)
check("欧7月夏内", L.is_eu_dst(dt(2024, 7, 15, 12)) is True)
check("欧10月边界后出夏", L.is_eu_dst(dt(2024, 10, 27, 11)) is False)

print("== 合约归一化 ==")
check("ag2704 -> AG2704", L.normalize_ag_contract("ag2704") == "AG2704")
check("AG2704 不变", L.normalize_ag_contract("AG2704") == "AG2704")
check("非法回退 AG0", L.normalize_ag_contract("xxx") == "AG0")
check("空串回退 AG0", L.normalize_ag_contract("") == "AG0")
check("AG0 回退 AG0", L.normalize_ag_contract("AG0") == "AG0")
check("自定义 default", L.normalize_ag_contract("bad", "") == "")
check("au2706 -> AU2706", L.normalize_au_contract("au2706") == "AU2706")
check("AU0 保留", L.normalize_au_contract("AU0") == "AU0")
check("沪金非法回退 AU0", L.normalize_au_contract("xx") == "AU0")

print("== 期货交易日归并 trade_date ==")
check("夜盘晚段归次一交易日", L.trade_date("20261215", "夜盘", "21:30:00") == "20261216")
check("日盘归当日", L.trade_date("20261215", "日盘", "10:00:00") == "20261215")
check("周五晚段顺延下周一", L.trade_date("20261218", "夜盘", "21:00:00") == "20261221")
check("周四晚段归周五", L.trade_date("20261217", "夜盘", "22:00:00") == "20261218")
check("夜盘凌晨段归当日", L.trade_date("20261222", "夜盘", "02:05:28") == "20261222")
check("夜盘凌晨01点归当日", L.trade_date("20261221", "夜盘", "01:00:00") == "20261221")
check("时刻缺失夜盘顺延次一工作日", L.trade_date("20261215", "夜盘") == "20261216")
check("坏日期原样返回", L.trade_date("bad", "夜盘", "21:30:00") == "bad")
check("夜盘标注周一交易日=周五晚", L.night_session_label("20261221") == "12/21 夜盘(12/18晚)")
check("夜盘标注普通日", L.night_session_label("20261216") == "12/16 夜盘(12/15晚)")

print("== 成交排序键 deal_time_key ==")
def _d(date, session, moment):
    return ("ag2702", date, session, moment, "卖", "开", "10000", "1", "0", "0")
d_night_late = _d("20261215", "夜盘", "23:45:58")
d_night_early = _d("20261215", "夜盘", "02:16:51")
d_day = _d("20261215", "日盘", "14:59:34")
order = sorted([d_night_late, d_night_early, d_day], key=L.deal_time_key, reverse=True)
check("夜盘凌晨02:16排在23:45之前", order[0] is d_night_early)
check("23:45 次之", order[1] is d_night_late)
check("日盘不跨午夜归一", order[2] is d_day)
check("凌晨键小时+24", L.deal_time_key(d_night_early)[1] == 26)

print("== 时段手数 session_lots ==")
deals_tot = [
    _deal("20261216", "日盘", "卖", "开", 10100, 1, 2.29, moment="09:30:00"),
    _deal("20261216", "日盘", "买", "平今", 10090, 1, 2.30, moment="10:00:00"),
    _deal("20261216", "日盘", "卖", "开", 10200, 1, 2.29, moment="10:30:00"),
    _deal("20261216", "日盘", "买", "平今", 10180, 1, 2.30, moment="11:00:00"),
]
check("日盘 卖开2 买平2", L.session_lots(deals_tot).get(("20261216", "日盘")) == (2, 2))
check("空成交返回空", L.session_lots([]) == {})
deals_night = [_deal("20261218", "夜盘", "卖", "开", 10100, 3, 2.29, moment="21:00:00")]
check("周五夜盘手数归下周一交易日",
      L.session_lots(deals_night).get(("20261221", "夜盘")) == (3, 0))
deals_night_early = [_deal("20261222", "夜盘", "卖", "开", 10052, 2, 2.29, moment="01:35:53")]
check("夜盘凌晨段手数归当日",
      L.session_lots(deals_night_early).get(("20261222", "夜盘")) == (2, 0))

print("== 夜盘/日盘盈亏拆分 session_pnl_groups ==")
deals_pnl = [
    _deal("20261218", "夜盘", "买", "平今", 10090, 1, 2.30, pnl="13455", moment="21:30:00"),
    _deal("20261221", "日盘", "买", "平今", 10090, 1, 2.30, pnl="-100", moment="10:00:00"),
    _deal("20261221", "日盘", "卖", "开", 10100, 1, 2.29, pnl="0", moment="09:30:00"),
    _deal("20261222", "夜盘", "买", "平今", 10052, 1, 2.30, pnl="90", moment="02:05:28"),
]
g = L.session_pnl_groups(deals_pnl)
check("周五夜盘盈亏归周一交易日夜盘列", g["20261221"]["夜盘"] == 13455.0 and g["20261221"]["nn"] == 1)
check("周一日盘盈亏独立", g["20261221"]["日盘"] == -100.0 and g["20261221"]["dn"] == 2)
check("夜盘凌晨段盈亏归当日夜盘列", g["20261222"]["夜盘"] == 90.0 and g["20261222"]["nn"] == 1)
check("空成交空分组", L.session_pnl_groups([]) == {})

print("== 佣金 commission ==")
rows = [("20261215", "09:30:00", "买", 2.29), ("20261216", "09:30:00", "买", 2.31),
        ("20261215", "10:00:00", "卖", 2.30), ("20261216", "08:00:00", "卖", 9.99)]
comm = L.commission_per_side(rows)
check("买取最新一笔", comm["buy_one"] == 2.31)
check("卖取最新时刻一笔", comm["sell_one"] == 9.99)
check("来回佣金=买+卖", abs(L.roundtrip_commission(2.31, 9.99) - 12.30) < 1e-9)
check("缺一侧返回 None", L.roundtrip_commission(None, 2.3) is None
      and L.commission_per_side([]) == {"buy_one": None, "sell_one": None})

print("== 持仓解析 parse_positions（现行语义：首行最新） ==")
pos_values = [
    ["日期", "买卖", "夜盘持仓", "日盘持仓"],
    ["20261216", "卖", "", "12"],
    ["20261215", "卖", "12", "11"],
    ["20261214", "卖", "", ""],
]
ph, plast = L.parse_positions(pos_values)
check("空两列行跳过", len(ph) == 2)
check("首行夜盘未记日盘12", ph[0] == ("20261216", "卖", 0, 12))
check("latest 为首条有效行6元组", plast == ("20261216", "卖", 0, 12, False, True))
nh, nlast = L.parse_positions([["日期", "买卖", "夜盘持仓", "日盘持仓"],
                               ["20261216", "卖", "9", ""]])
check("仅夜盘记录", nlast == ("20261216", "卖", 9, 0, True, False))
ch, clast = L.parse_positions([["日期", "买卖", "夜盘持仓", "日盘持仓"],
                               ["20261216", "卖", "0", ""]])
check("清仓0与未记可区分", clast == ("20261216", "卖", 0, 0, True, False))

print("== 持仓手数选取 pick_current_lots（日盘优先，日盘空回退夜盘） ==")
check("日夜盘都记取日盘", L.pick_current_lots(("20261223", "卖", 5, 1, True, True)) == 1)
check("仅夜盘回退夜盘", L.pick_current_lots(nlast) == 9)
check("仅日盘取日盘", L.pick_current_lots(plast) == 12)
check("latest 为 None 返回 0", L.pick_current_lots(None) == 0)

print("== 涨跌幅与颜色方向 ==")
check("pct_change 涨", abs(L.pct_change(101, 100) - 1.0) < 1e-9)
check("pct_change 跌", abs(L.pct_change(99, 100) + 1.0) < 1e-9)
check("基准无效 None", L.pct_change(100, 0) is None)
check("parse_pct 带符号", L.parse_pct("-0.37%") == -0.37 and L.parse_pct("+1.20%") == 1.20)
check("parse_pct 无效", L.parse_pct("--") is None and L.parse_pct(None) is None)
check("正=up红", L.pct_direction(0.01) == "up")
check("负=down绿", L.pct_direction(-0.03) == "down")
check("零=flat中性", L.pct_direction(0) == "flat" and L.pct_direction("+0.00%") == "flat")
check("无效=flat", L.pct_direction("--") == "flat")

print("== 新鲜度分类 freshness_status ==")
check("3秒=fresh", L.freshness_status(3) == "fresh")
check("15秒边界=fresh", L.freshness_status(15) == "fresh")
check("30秒=delayed", L.freshness_status(30) == "delayed")
check("60秒边界=delayed", L.freshness_status(60) == "delayed")
check("61秒=stale", L.freshness_status(61) == "stale")
check("从未成功=unknown", L.freshness_status(None) == "unknown")
check("休市老价=closed不定格过期", L.freshness_status(99999, market_open=False) == "closed")
check("负年龄钳制", L.freshness_status(-5) == "fresh")

print("== 节假日统一表 ==")
SCHED = {
    "2026-12-25": {"types": ["HK"], "reason": "圣诞节休市（港股）"},
    "2027-01-01": {"types": ["A", "HK", "AG"], "reason": "元旦休市"},
    "2027-02-05": {"types": ["A", "HK", "AG"],
                   "reason": "A股/白银休市；港股农历新年前夕半日市（12:00收市）"},
    "2027-02-08": {"types": ["A", "HK", "AG"], "reason": "春节假期休市（农历年初三）"},
    "2027-12-31": {"types": ["HK"], "reason": "新年前夕半日市（12:00收市，港股）"},
}
check("AG节假日命中", L.is_market_holiday(SCHED, datetime.date(2027, 1, 1), "AG") is True)
check("港股单独休市不算AG", L.is_market_holiday(SCHED, datetime.date(2026, 12, 25), "AG") is False)
check("下一节假日跳过港股圣诞", L.next_holiday(SCHED, datetime.date(2026, 12, 20))
      == (datetime.date(2027, 1, 1), "元旦"))
check("除夕条目识别为春节", L.next_holiday(SCHED, datetime.date(2027, 1, 2))
      == (datetime.date(2027, 2, 5), "春节"))
check("全部过期返回None", L.next_holiday(SCHED, datetime.date(2028, 1, 1)) is None)
check("表未临期无提醒", L.holiday_expiry_warning(SCHED, datetime.date(2026, 12, 20)) == "")
check("90天内提醒", L.holiday_expiry_warning(SCHED, datetime.date(2027, 11, 1)) != "")
check("已过期提醒", L.holiday_expiry_warning(SCHED, datetime.date(2028, 6, 1)) != "")
check("第二份列表更早到期也提醒",
      L.holiday_expiry_warning(SCHED, datetime.date(2026, 12, 20),
                               extra_dates=["2027-01-15"]) != "")

print("== 快照槽位 ==")
check("周六凌晨比15:00", L.ref_slot_now("01:00", 5) == "15:00")
check("周六白天比02:30", L.ref_slot_now("10:00", 5) == "02:30")
check("周日比02:30", L.ref_slot_now("10:00", 6) == "02:30")
check("工作日午间比11:30", L.ref_slot_now("12:00", 2) == "11:30")
check("工作日晚间比15:00", L.ref_slot_now("20:00", 2) == "15:00")
check("周末折叠快照格", L.snapshot_grid_visible(5) is False
      and L.snapshot_grid_visible(6) is False)
check("工作日展示快照格", L.snapshot_grid_visible(2) is True)
check("节假日折叠快照格", L.snapshot_grid_visible(2, is_holiday=True) is False)

# 界面快照格：未到时点显 --；已到显示当天价；缺值显 --（不沿用昨天/上一时点残留）
check("15:00前未到显--", L.snap_cell_value("15:00", "14:00", 10147.0) is None)
check("15:00后已到显示当天价", L.snap_cell_value("15:00", "15:30", 10147.0) == 10147.0)
check("11:30前未到显--", L.snap_cell_value("11:30", "11:00", 10122.0) is None)
check("11:30后已到显示当天价", L.snap_cell_value("11:30", "11:30", 10122.0) == 10122.0)
check("09:00前未到显--", L.snap_cell_value("09:00", "08:30", 10109.0) is None)
check("缺值显--", L.snap_cell_value("15:00", "15:30", None) is None)
check("时点边界已到", L.snap_slot_due("15:00", "15:00") is True)
check("时点边界未到", L.snap_slot_due("15:00", "14:59") is False)

print("== 休市参考价（24h 金价折算）==")
_g = L.cny_per_gram_from_usd_oz(3556.29, 6.665)
check("盎司折克：3556.29 USD/oz × 6.665", _g is not None and abs(_g - 762.06) < 0.01)
check("金衡盎司而非常衡盎司", _g is not None and abs(_g - 3556.29 * 6.665 / 28.3495) > 60)
check("金价缺失返回 None", L.cny_per_gram_from_usd_oz(0, 6.665) is None)
check("金价 None 返回 None", L.cny_per_gram_from_usd_oz(None, 6.665) is None)
check("汇率缺失返回 None", L.cny_per_gram_from_usd_oz(3556.29, 0) is None)
check("负价返回 None", L.cny_per_gram_from_usd_oz(-1, 6.665) is None)
check("字符串数字可解析", abs(L.cny_per_gram_from_usd_oz("3556.29", "6.665") - 762.06) < 0.01)
check("周末需要参考价", L.closed_ref_needed(5) is True and L.closed_ref_needed(6) is True)
check("工作日不需要参考价", L.closed_ref_needed(2) is False)
check("节假日需要参考价", L.closed_ref_needed(2, is_holiday=True) is True)
_line = L.closed_ref_line("休市参考·国际金", 3556.29, 6.665, source="Gate PAXG", when="01-01 21:29")
check("参考价串含元/克", "元/克" in _line and "762.06" in _line)
check("参考价串标注代币来源", "Gate PAXG" in _line and "01-01 21:29" in _line)
check("参考价串标注非盘价", L.CLOSED_REF_NOTE in _line)
check("参考价小数位可调", "762.059" in L.closed_ref_line("金", 3556.29, 6.665, dec=3))
check("参考价无效入参返回空串", L.closed_ref_line("金", 0, 6.665) == "")
check("参考价缺汇率返回空串", L.closed_ref_line("金", 3556.29, None) == "")

# 白银无 24h 直接源：用金价 ÷ 最新金银比推算，比值越界即拒绝（防串品种脏数据）
check("金银比 3556.29/51.46", abs(L.gold_silver_ratio(3556.29, 51.46) - 69.11) < 0.02)
check("金银比银价缺失返回 None", L.gold_silver_ratio(3556.29, 0) is None)
check("金银比金价缺失返回 None", L.gold_silver_ratio(None, 51.46) is None)
check("金银比过小拒绝", L.gold_silver_ratio(3556.29, 3556.29) is None)
check("金银比过大拒绝", L.gold_silver_ratio(3556.29, 0.01) is None)
_ratio = L.gold_silver_ratio(3556.29, 51.46)
check("银推算 762.06/69.11", abs(L.ratio_implied_cny_per_gram(762.06, _ratio) - 11.03) < 0.02)
check("银推算金价缺失返回 None", L.ratio_implied_cny_per_gram(None, _ratio) is None)
check("银推算比值缺失返回 None", L.ratio_implied_cny_per_gram(762.06, None) is None)
_ag_line = L.closed_ref_gram_line("休市参考·白银", 11.03, detail="按金银比 69.1 推算",
                                  note="金银比推算·非盘价")
check("银参考串含元/克与推算标注",
      "11.03 元/克" in _ag_line and "按金银比 69.1 推算" in _ag_line
      and "金银比推算·非盘价" in _ag_line)
check("银参考串无效值返回空串", L.closed_ref_gram_line("白银", 0) == "")
check("银参考串无detail时不带空括号", L.closed_ref_gram_line("白银", 11.03, note="") == "白银 11.03 元/克")

# 休市时金银比只能用最近交易日收盘，定格日要能算出来并写进备注
_no_hol = lambda d: False  # noqa: E731
check("周六往前取周五", L.prev_trading_day(datetime.date(2026, 12, 26), _no_hol) == datetime.date(2026, 12, 25))
check("周日往前取周五", L.prev_trading_day(datetime.date(2026, 12, 27), _no_hol) == datetime.date(2026, 12, 25))
_fri_hol = lambda d: d == datetime.date(2026, 12, 25)  # noqa: E731
check("周五是节假日则取周四", L.prev_trading_day(datetime.date(2026, 12, 26), _fri_hol) == datetime.date(2026, 12, 24))
_all_hol = lambda d: True  # noqa: E731
check("全假期找不到返回 None", L.prev_trading_day(datetime.date(2026, 12, 26), _all_hol) is None)
check("None 入参返回 None", L.prev_trading_day(None, _no_hol) is None)
check("元旦当天取到 12-31",
      L.prev_trading_day(datetime.date(2027, 1, 1),
                         lambda d: d.strftime("%m-%d") == "01-01") == datetime.date(2026, 12, 31))
check("节假日回调抛异常不中断",
      L.prev_trading_day(datetime.date(2026, 12, 26), lambda d: (_ for _ in ()).throw(ValueError()))
      == datetime.date(2026, 12, 25))

# 周六凌晨(≤02:30)只有在周五是交易日时才延续夜盘；元旦周五休市则不该显示交易中
check("普通周五后的周六凌晨仍在夜盘",
      L.night_rollover_valid(datetime.date(2026, 12, 26), _no_hol) is True)
check("元旦周五后的周六凌晨无夜盘",
      L.night_rollover_valid(datetime.date(2027, 1, 2),
                             lambda d: d.strftime("%m-%d") == "01-01") is False)
check("前一日为周末时夜盘不延续",
      L.night_rollover_valid(datetime.date(2026, 12, 27), _no_hol) is False)
check("夜盘延续判定对 None 返回 False", L.night_rollover_valid(None, _no_hol) is False)
check("夜盘延续判定回调异常时保持原判定",
      L.night_rollover_valid(datetime.date(2026, 12, 26),
                             lambda d: (_ for _ in ()).throw(ValueError())) is True)

# 休市日未到点的格用上一交易日同时点价占位
_refs = {"15:00": {"price": 10132.0, "date": "2026-12-31"}, "09:00": {"price": 9591.0, "date": "2026-12-31"},
         "21:00": {"price": 10040.0, "date": "2026-12-29"}, "02:30": {"price": 0, "date": "2026-12-31"},
         "11:30": {"price": 41.821, "date": "2027-01-01"}}
_v = L.prev_slot_values(_refs, datetime.date(2026, 12, 31))
check("上一交易日时点价只收该日", _v == {"15:00": 10132.0, "09:00": 9591.0})
check("过期时点不混入", "21:00" not in _v)
check("零价时点不混入", "02:30" not in _v)
_v2 = L.prev_slot_values(_refs, datetime.date(2026, 12, 31), datetime.date(2027, 1, 1))
check("沿用写入的休市日价可占位", _v2.get("11:30") == 41.821)
check("放宽后仍不混过期时点", "21:00" not in _v2)
check("空 refs 返回空 dict", L.prev_slot_values({}, datetime.date(2026, 12, 31)) == {})
check("None refs 返回空 dict", L.prev_slot_values(None, datetime.date(2026, 12, 31)) == {})
check("上一交易日为 None 返回空 dict", L.prev_slot_values(_refs, None) == {})
check("价格非法跳过", L.prev_slot_values({"15:00": {"price": "abc", "date": "2026-12-31"}},
                                         datetime.date(2026, 12, 31)) == {})

# 休市参考价副行：只留一眼能读的几个词，时间和来源细节不铺开
check("副行含比值与收盘日",
      L.closed_ref_sub_line(84.68, "12-31", "01-01 22:03")
      == "金银比 84.7 · 12-31 收盘推算 · 22:03 更新 · 非盘价")
check("副行时间只取时分", L.closed_ref_sub_line(84.68, "12-31", "01-01 22:03").count("01-01") == 0)
check("副行无比值时只写收盘日",
      L.closed_ref_sub_line(0, "12-31", "22:03") == "12-31 收盘推算 · 22:03 更新 · 非盘价")
check("副行全空只留非盘价", L.closed_ref_sub_line(0, "", "") == "非盘价")
check("副行无收盘日不出现空档",
      L.closed_ref_sub_line(84.68, "", "22:03") == "金银比 84.7 · 22:03 更新 · 非盘价")
check("副行无时间不出现更新字样",
      L.closed_ref_sub_line(84.68, "12-31", "") == "金银比 84.7 · 12-31 收盘推算 · 非盘价")

# 休市日补时点价：5m K 线取该时点那根的开盘价（本地 02:30 = 前一天 18:30 UTC）
_ts0230 = str(int(datetime.datetime(2026, 12, 31, 18, 30, tzinfo=datetime.timezone.utc).timestamp()))
_ts0900 = str(int(datetime.datetime(2027, 1, 1, 1, 0, tzinfo=datetime.timezone.utc).timestamp()))
_bars = [[_ts0230, "0", "3560", "3570", "3540", "3556.29", "1", True],
         [_ts0900, "0", "3580", "3590", "3570", "3577.03", "1", True]]
check("K 线取到 02:30 的开盘价", abs(L.candle_open_at(_bars, "2027-01-01", "02:30") - 3556.29) < 1e-6)
check("K 线取到 09:00 的开盘价", abs(L.candle_open_at(_bars, "2027-01-01", "09:00") - 3577.03) < 1e-6)
check("没有该时点返回 0", L.candle_open_at(_bars, "2027-01-01", "11:30") == 0.0)
check("K 线空返回 0", L.candle_open_at([], "2027-01-01", "02:30") == 0.0)
check("K 线脏行跳过",
      L.candle_open_at(["x", None, ["bad"], [1, 2]], "2027-01-01", "02:30") == 0.0)
check("K 线日期非法返回 0", L.candle_open_at(_bars, "not-a-date", "02:30") == 0.0)
check("K 线时点非法返回 0", L.candle_open_at(_bars, "2027-01-01", "xx") == 0.0)
check("时点已到", L.slot_passed("02:30", "09:00") is True)
check("时点当分钟算到", L.slot_passed("09:00", "09:00") is True)
check("时点未到", L.slot_passed("15:00", "09:00") is False)
check("时点串非法按未到", L.slot_passed("bad", "09:00") is False)



# 金银比日线刷新：取金银最近同一交易日收盘，并给出对应的收盘日
_xau = [{"date": "2026-12-30", "close": "3550"}, {"date": "2026-12-31", "close": "3577.03"}]
_xag = [{"date": "2026-12-30", "close": "41.5"}, {"date": "2026-12-31", "close": "42.241"}]
_r, _d = L.ratio_with_asof(_xau, _xag)
check("日线取到最近同日比值", abs(_r - 3577.03 / 42.241) < 1e-6)
check("日线比值带收盘日", _d == "12-31")
check("金银日线日期不重合时取更早的共同日",
      L.ratio_with_asof(_xau, [{"date": "2026-12-30", "close": "41.5"},
                               {"date": "2027-01-04", "close": "42.0"}])[1] == "12-30")
check("日线为空返回零值", L.ratio_with_asof([], _xag) == (0.0, ""))
check("日线脏行跳过", L.ratio_with_asof([{"date": "bad", "close": "1"}, "x"], _xag) == (0.0, ""))
check("日线收盘为 0 视为无效",
      L.ratio_with_asof([{"date": "2026-12-31", "close": "0"}],
                        [{"date": "2026-12-31", "close": "42.241"}]) == (0.0, ""))
check("日线比值越界拒绝",
      L.ratio_with_asof([{"date": "2026-12-31", "close": "100"}],
                        [{"date": "2026-12-31", "close": "42.241"}]) == (0.0, ""))
check("日线比值可反向推算银价",
      abs(L.ratio_implied_cny_per_gram(762.06, L.ratio_with_asof(_xau, _xag)[0]) - 9.00) < 0.02)




# 时点分钟线确认：未生成不落存（不拿前一根冒充）；生成后取该根收盘价；已存错价窗口内可纠正
_bars_missing = [("11:29", 10071.0), ("11:28", 10080.0)]
check("分钟线缺失不落存", L.pick_slot_close("11:30", _bars_missing) is None)
check("空bars不落存", L.pick_slot_close("11:30", []) is None)
_bars_ready = [("11:29", 10071.0), ("11:30", 10052.0)]
check("分钟线生成后存正确价", L.pick_slot_close("11:30", _bars_ready) == 10052.0)
_bars_zero = [("11:30", 0.0)]
check("目标分钟线零价不落存", L.pick_slot_close("11:30", _bars_zero) is None)
# 晚启动补抓：日盘 09:00 开盘首根被新浪标到 09:01，缺 09:00 标签时回退首根收盘
_bars_open_first = [("09:01", 9949.0)]
check("09:00缺标签回退09:01首根", L.pick_slot_close("09:00", _bars_open_first) == 9949.0)
_bars_open_both = [("09:00", 9930.0), ("09:01", 9949.0)]
check("09:00精确标签优先", L.pick_slot_close("09:00", _bars_open_both) == 9930.0)
check("09:00与09:01都缺才不落存", L.pick_slot_close("09:00", [("08:59", 9900.0)]) is None)
_bars_open_zero = [("09:01", 0.0)]
check("回退首根零价不落存", L.pick_slot_close("09:00", _bars_open_zero) is None)
check("非开盘槽位无别名回退", L.pick_slot_close("11:30", [("09:01", 9949.0)]) is None)
# 夜盘 21:00 开盘首根标 21:01，缺 21:00 标签时通用回退下一分钟首根收盘
_bars_night_first = [("21:01", 9905.0)]
check("21:00缺标签回退21:01首根", L.pick_slot_close("21:00", _bars_night_first) == 9905.0)
_bars_night_both = [("21:00", 9890.0), ("21:01", 9905.0)]
check("21:00精确标签优先", L.pick_slot_close("21:00", _bars_night_both) == 9890.0)
check("21:00与21:01都缺才不落存", L.pick_slot_close("21:00", [("20:59", 9880.0)]) is None)
# 错价纠正：10071 冒充价，确认收盘 10052，5 分钟内超容差 → 需纠正
check("已存错价窗口内纠正", L.slot_price_needs_review(10071, 10052, 5) is True)
check("窗口内吻合不纠正", L.slot_price_needs_review(10052, 10052, 5) is False)
check("超复核窗口锁定不回改", L.slot_price_needs_review(10071, 10052, 12) is False)
check("确认价缺失不纠正", L.slot_price_needs_review(10071, 0, 5) is False)
check("确认价None不纠正", L.slot_price_needs_review(10071, None, 5) is False)
check("无已存值可落存", L.slot_price_needs_review(0, 10052, 5) is True)
check("未到点不复核", L.slot_price_needs_review(10071, 10052, -1) is False)
check("距时点分钟数", L.slot_minutes_elapsed("11:30", "11:35") == 5)
check("未到点分钟数为负", L.slot_minutes_elapsed("11:30", "11:25") == -5)

print("== 2h 停滞 ==")
_N = 1_000_000
_W = L.STALL_WINDOW_SEC
check("采样不足2h不判", L.stall_status([(_N - 1000, 10400), (_N, 10450)], _N)["enough"] is False)
_s = [(_N - _W, 10500), (_N - 3600, 10400), (_N, 10300)]
_r = L.stall_status(_s, _N)
check("满2h未创新高", _r["high_stale"] is True and _r["low_stale"] is False)
_s2 = [(_N - _W, 10200), (_N - 3600, 10350), (_N, 10500)]
_r2 = L.stall_status(_s2, _N)
check("满2h未创新低", _r2["low_stale"] is True and _r2["high_stale"] is False)
_s3 = [(_N - _W, 10300), (_N - 100, 10500), (_N, 10490)]
check("刚创新高不算停滞", L.stall_status(_s3, _N)["high_stale"] is False)
_s4 = [(_N - _W, 10500), (_N, 10560)]
check("现价突破高点不算未新高", L.stall_status(_s4, _N)["high_stale"] is False)
# 边界回归：采样被裁后最早点/极值点差几秒满窗，容差内也应判停滞
_s5 = [(_N - _W + 3, 10500), (_N - 100, 10400), (_N, 10300)]
_r5 = L.stall_status(_s5, _N)
check("差几秒满窗 enough 仍判满", _r5["enough"] is True)
check("差几秒满窗高点算停滞", _r5["high_stale"] is True)
_s7 = [(_N - _W, 10400), (_N - 120, 10500), (_N, 10300)]
check("高点太年轻不算停滞", L.stall_status(_s7, _N)["high_stale"] is False)

# ---- 交易秒累计：午休不计时 / 跨段累计 ----
# 午休不计时：累计交易秒已满窗，但高点是午休前 100s 交易秒内出现的，
# 午休没被计入交易秒，下午开盘高点仍年轻，不应判停滞
_s_rest = [(0, 10400), (7100, 10500), (7200, 10400)]
_r_rest = L.stall_status(_s_rest, 7200)
check("午休不计秒高点不老", _r_rest["enough"] is True and _r_rest["high_stale"] is False)
# 跨段累计：夜盘段 0..3000 + 日盘段 3000..7200 连续编号，夜盘高点满窗未突破
_s_cross = [(0, 10500), (3000, 10400), (7200, 10300)]
_r_cross = L.stall_status(_s_cross, 7200)
check("夜盘日盘跨段累计满窗", _r_cross["enough"] is True and _r_cross["high_stale"] is True)

# ---- 分档：贴高/回撤、贴低/反弹 ----
_s_near_h = [(0, 10500), (7200, 10495)]
_r_near_h = L.stall_status(_s_near_h, 7200)
check("贴高横盘标签", _r_near_h["high_stale"] is True and _r_near_h["high_tag"] == "贴高横盘")
check("贴高回撤小于阈值", _r_near_h["high_pct"] is not None and _r_near_h["high_pct"] < L.STALL_NEAR_PCT)
_s_dd = [(0, 10500), (7200, 10400)]
_r_dd = L.stall_status(_s_dd, 7200)
check("回撤后停滞标签", _r_dd["high_stale"] is True and _r_dd["high_tag"] == "回撤后停滞")
check("回撤百分比已计算", _r_dd["high_pct"] is not None and abs(_r_dd["high_pct"] - (10500 - 10400) / 10500 * 100) < 1e-6)
_s_near_l = [(0, 10000), (7200, 10004)]
_r_near_l = L.stall_status(_s_near_l, 7200)
check("贴低横盘标签", _r_near_l["low_stale"] is True and _r_near_l["low_tag"] == "贴低横盘")
_s_bounce = [(0, 10000), (7200, 10100)]
_r_bounce = L.stall_status(_s_bounce, 7200)
check("反弹后停滞标签", _r_bounce["low_stale"] is True and _r_bounce["low_tag"] == "反弹后停滞")

# ---- 交易日 key 归属 ----
check("周一晚夜盘归周二", L.ag_trade_key(dt(2026, 12, 21, 21, 0)) == "20261222")
check("凌晨夜盘归当日", L.ag_trade_key(dt(2026, 12, 22, 1, 0)) == "20261222")
check("日盘归当日", L.ag_trade_key(dt(2026, 12, 22, 10, 0)) == "20261222")
check("周五晚夜盘归周一", L.ag_trade_key(dt(2026, 12, 18, 21, 0)) == "20261221")
check("外盘自然日 key", L.nat_trade_key(dt(2026, 12, 22, 15, 0)) == "20261222")

# ---- 持久化恢复 / 跨日丢弃 / 损坏丢弃 ----
_payload = {"trade_key": "20261220", "acc": 5000.0,
            "series": [[0, 10400], [5000, 10300]], "alerted": ["high"]}
_res = L.stall_restore(_payload, "20261220")
check("同交易日恢复", _res is not None and len(_res["series"]) == 2
      and _res["alerted"] == {"high"} and _res["acc"] == 5000.0)
check("跨交易日丢弃", L.stall_restore(_payload, "20261221") is None)
_bad = dict(_payload); _bad["series"] = "bad"
check("结构损坏丢弃", L.stall_restore(_bad, "20261220") is None)
check("非 dict 丢弃", L.stall_restore([1, 2], "20261220") is None)
_ser = [(0, 10400), (5000, 10300)]
_ser_payload = L.stall_serialize(_ser, {"high"}, 5000.0, "20261220")
_round = L.stall_restore(_ser_payload, "20261220")
check("序列化往返一致", _round is not None and _round["series"] == _ser)

# ---- 方向分组：只低 / 只高 / 双触发 ----
_lo = L.stall_status([(0, 10000), (7200, 10067)], 7200)
check("只触发未创新低", _lo["low_stale"] is True and _lo["high_stale"] is False)
check("只低反弹百分比", _lo["low_pct"] is not None and abs(_lo["low_pct"] - 0.67) < 0.01)
_hi = L.stall_status([(0, 10460), (7200, 10380)], 7200)
check("只触发未创新高", _hi["high_stale"] is True and _hi["low_stale"] is False)
check("只高回撤百分比", _hi["high_pct"] is not None and abs(_hi["high_pct"] - 0.76) < 0.01)
_both = L.stall_status([(0, 10380), (0, 10460), (7200, 10438)], 7200)
check("双触发高低都停滞", _both["high_stale"] is True and _both["low_stale"] is True)
check("箱体位置约72%", _both["box_pct"] is not None and abs(_both["box_pct"] - 72.5) < 0.01)
# 箱体位置边界：贴上沿 100，贴下沿 0，高低相等无效
check("贴上沿位置100", L.stall_box_position(10460, 10380, 10460) == 100.0)
check("贴下沿位置0", L.stall_box_position(10380, 10380, 10460) == 0.0)
check("高低相等位置无效", L.stall_box_position(100, 10000, 10000) is None)
# 实时现价入分级：传 current_price 用实时价算回撤/箱体，缺省回退序列末点
_rt = [(0, 10380), (7200, 10438)]
_rt_live = L.stall_status(_rt, 7200, current_price=10400)
_rt_last = L.stall_status(_rt, 7200)
check("实时价箱体位置", _rt_live["box_pct"] is not None and abs(_rt_live["box_pct"] - 34.48) < 0.1)
check("缺省回退末点箱体", _rt_last["box_pct"] is not None and abs(_rt_last["box_pct"] - 100.0) < 0.1)
check("实时价回撤百分比", _rt_live["high_pct"] is not None and abs(_rt_live["high_pct"] - 0.36) < 0.02)

# ---- 信号分级 stall_grade ----
# 强做空：LH + 重心下移 + 回撤适中 + 区间宽 + 量能萎缩 => A
_gs = [(0, 10500), (600, 10480), (1800, 10460), (3600, 10440),
       (5400, 10420), (7200, 10440)]
_gst = L.stall_status(_gs, 7200)
_gvol = [(0, 100000), (5400, 190000), (7200, 200000)]  # 前90m增9万,近30m增1万
_g = L.stall_grade(_gs, _gst, "short", vol_series=_gvol)
check("强做空等级A", _g["grade"] == "A" and _g["score"] >= 3)
check("强做空含结构LH", "结构LH" in _g["reasons"])
check("强做空缩量顺向", "缩量顺向" in _g["reasons"] and _g["vol_ratio"] is not None and _g["vol_ratio"] < 0.7)
# 弱做多：区间窄 + 重心逆向(下移) + 贴极值 => C
_ws = [(0, 10010), (1800, 10005), (3600, 10002), (5400, 10000), (7200, 10003)]
_wst = {"high_price": 10010, "low_price": 10000, "high_pct": 0.07, "low_pct": 0.03}
_w = L.stall_grade(_ws, _wst, "long")
check("弱做多等级C", _w["grade"] == "C" and _w["score"] <= 0)
check("弱做多区间过窄", "区间过窄,噪音" in _w["reasons"])
check("无量能数据不崩", _w["vol_ratio"] is None and "量能无数据" not in _w["reasons"])
check("缺数据项标记", "量能" in _w["missing"] and "关键位" in _w["missing"])
check("数据不全提示", any("数据不全" in r for r in _w["reasons"]))
# 量能占位常量（增量为零）=> 无数据
_pv = L.stall_grade(_gs, _gst, "short", vol_series=[(0, 467827), (5400, 467827), (7200, 467827)])
check("占位量能判无数据", _pv["vol_ratio"] is None and "量能无数据" in _pv["reasons"])
# 持久化带 vol 往返 + 旧 payload 无 vol 可恢复
_vpayload = L.stall_serialize(_ser, {"low"}, 5000.0, "20261220", vol=[(0, 1000), (5000, 9000)])
_vround = L.stall_restore(_vpayload, "20261220")
check("持久化vol往返", _vround is not None and _vround["vol"] == [(0.0, 1000.0), (5000.0, 9000.0)])
_old = L.stall_restore(_payload, "20261220")
check("旧payload无vol恢复", _old is not None and _old["vol"] == [])

# 方向不对称 + 新门槛：做多 A>=4；做空 A>=5 且结构+重心同时配合，B>=3
_asym_st = {"high_price": 10500, "low_price": 10474, "high_pct": 0.57, "low_pct": 0.1}
_asym_short = L.stall_grade(_gs, _asym_st, "short")
check("做空结构重心配合但分不足A", "结构LH" in _asym_short["reasons"]
      and "重心下移" in _asym_short["reasons"] and _asym_short["grade"] == "B")
_ls = [(0, 10000), (600, 10020), (1800, 10040), (3600, 10060), (5400, 10080), (7200, 10060)]
_lst = {"high_price": 10080, "low_price": 10000, "high_pct": 0.2, "low_pct": 0.6}
_asym_long = L.stall_grade(_ls, _lst, "long")
check("做多4分以上到A", _asym_long["score"] >= 4 and _asym_long["grade"] == "A")
check("做空理由含门槛提示", any("做空信号偏弱" in r for r in _asym_short["reasons"]))

# 做空缺结构/重心配合：靠回撤+区间+量能+外盘凑分，达不到 A，只能 B
_bflat = [(0, 10400), (1800, 10440), (3600, 10400), (5400, 10440), (7200, 10400)]
_bflat_st = {"high_price": 10440, "low_price": 10400, "high_pct": 0.57, "low_pct": 0.1}
_bshort = L.stall_grade(_bflat, _bflat_st, "short", vol_series=_gvol, ext_trend=-1)
check("做空缺配合只到B", _bshort["grade"] == "B" and not (_bshort["reasons"] and "结构LH" in _bshort["reasons"]))

# 插针不误判结构：做多后半段一根向下插针，旧单极值 min 会被骗，均值对比仍判 HL
_pinl = [(0, 10000), (1200, 10008), (2400, 10016), (3600, 10012),
         (4800, 10024), (5400, 9900), (6000, 10026), (7200, 10028)]
_pin_st = {"high_price": 10028, "low_price": 9900, "high_pct": 0.2, "low_pct": 0.5}
_pin = L.stall_grade(_pinl, _pin_st, "long")
check("插针不否定做多结构", "结构HL" in _pin["reasons"])

# 结构与重心分离：高点逐级下移(LH)但价位重心持平 -> 只算结构，不重复计重心
_lh = [(0, 10450), (1200, 10500), (2400, 10440), (3600, 10490),
       (4800, 10450), (6000, 10470), (7200, 10440)]
_lh_st = {"high_price": 10500, "low_price": 10440, "high_pct": 0.5, "low_pct": 0.1}
_lhg = L.stall_grade(_lh, _lh_st, "short")
check("LH命中且重心中性", "结构LH" in _lhg["reasons"]
      and "重心下移" not in _lhg["reasons"] and "重心逆向" not in _lhg["reasons"])
# 重心逆向对称扣 2 分：结构未配合 + 重心 -2 + 回撤/区间各 +1 = 0
_grav = [(0, 10360), (1200, 10370), (2400, 10365), (3600, 10380),
         (4800, 10390), (6000, 10400), (7200, 10410)]
_grav_st = {"high_price": 10410, "low_price": 10360, "high_pct": 0.5, "low_pct": 0.1}
_gravg = L.stall_grade(_grav, _grav_st, "short")
check("重心逆向扣2分", "重心逆向" in _gravg["reasons"] and _gravg["score"] == 0)

# ---- 关键位/外盘共振 ----
_kl = L.stall_grade(_ls, _lst, "long", key_levels=[10005])
check("关键位附近加分", "关键位附近" in _kl["reasons"])
_kl2 = L.stall_grade(_ls, _lst, "long", key_levels=[9000])
check("远离关键位不加分", "关键位附近" not in _kl2["reasons"])
_ext1 = L.stall_grade(_ls, _lst, "long", ext_trend=1)
_ext2 = L.stall_grade(_ls, _lst, "long", ext_trend=-1)
check("外盘同向加分", "外盘同向" in _ext1["reasons"] and _ext1["score"] == _asym_long["score"] + 1)
check("外盘逆向扣分", "外盘逆向" in _ext2["reasons"] and _ext2["score"] == _asym_long["score"] - 1)
check("外盘平不加减", L.stall_grade(_ls, _lst, "long", ext_trend=0)["score"] == _asym_long["score"])

# ---- 箱体突破 ----
_box = {"high": 10460, "low": 10380, "trade_key": "20261221"}
check("上破箱体", L.stall_breakout(_box, 10520) == "up")
check("下破箱体", L.stall_breakout(_box, 10320) == "down")
check("箱体内不报", L.stall_breakout(_box, 10400) is None)
check("刚贴上沿缓冲内不报", L.stall_breakout(_box, 10463) is None)
check("坏箱体不报", L.stall_breakout(None, 10520) is None and L.stall_breakout(_box, 0) is None)

# ---- 信号失效：反向突破区间另一边（long 破下沿 / short 破上沿）----
check("做多信号下破下沿失效", L.stall_invalidated("long", _box, 10320) is True)
check("做多信号上破上沿不失效", L.stall_invalidated("long", _box, 10520) is False)
check("做多箱体内不失效", L.stall_invalidated("long", _box, 10400) is False)
check("做空信号上破上沿失效", L.stall_invalidated("short", _box, 10520) is True)
check("做空信号下破下沿不失效", L.stall_invalidated("short", _box, 10320) is False)
check("做空箱体内不失效", L.stall_invalidated("short", _box, 10400) is False)
check("失效坏箱体不报", L.stall_invalidated("long", None, 10320) is False
      and L.stall_invalidated("short", _box, 0) is False)

# ---- 伦敦银背离：外盘同窗口仍顺势走(未停滞) -> 降级 ----
check("做多遇伦敦银创新低背离", L.stall_xag_diverge("long", {"enough": True, "low_stale": False})["diverge"] is True
      and L.stall_xag_diverge("long", {"enough": True, "low_stale": False})["note"] == "伦敦银未停滞")
check("做多遇伦敦银已停滞不背离", L.stall_xag_diverge("long", {"enough": True, "low_stale": True})["diverge"] is False)
check("做空遇伦敦银创新高背离", L.stall_xag_diverge("short", {"enough": True, "high_stale": False})["diverge"] is True)
check("做空遇伦敦银已停滞不背离", L.stall_xag_diverge("short", {"enough": True, "high_stale": True})["diverge"] is False)
check("外盘数据不足不降级", L.stall_xag_diverge("long", {"enough": False})["diverge"] is False)
check("外盘状态损坏不降级", L.stall_xag_diverge("short", None)["diverge"] is False)
check("方向非法不背离", L.stall_xag_diverge("dual", {"enough": True})["diverge"] is False)

# ---- 外盘休市/定格判定：数据陈旧或价格长时间不动 -> 跳过背离 ----
_flat = [(1000.0, 51.46), (1060.0, 51.46), (1120.0, 51.46)]
_move = [(1000.0, 51.40), (1060.0, 51.50), (1120.0, 51.46)]
check("从未拿到价判休市", L.stall_xag_market_closed([], None)["closed"] is True
      and L.stall_xag_market_closed([], None)["reason"] == "外盘无数据")
check("数据超120s未刷新判休市", L.stall_xag_market_closed(_flat, 180.0)["closed"] is True
      and L.stall_xag_market_closed(_flat, 180.0)["reason"] == "外盘数据陈旧")
check("价格长时间不动判定格", L.stall_xag_market_closed(_flat, 10.0)["closed"] is True
      and L.stall_xag_market_closed(_flat, 10.0)["reason"] == "外盘价格定格")
check("价格在动不判休市", L.stall_xag_market_closed(_move, 10.0)["closed"] is False)
check("新鲜但序列为空不判休市", L.stall_xag_market_closed([], 10.0)["closed"] is False)
check("样本不足不按定格判休市", L.stall_xag_market_closed([(1.0, 51.46), (2.0, 51.46)], 10.0)["closed"] is False)
check("年龄损坏判休市", L.stall_xag_market_closed(_flat, "abc")["closed"] is True)
check("陈旧边界120s内不判陈旧", L.stall_xag_market_closed(_move, 120.0)["closed"] is False)

_bpayload = L.stall_serialize(_ser, {"high", "low"}, 7200.0, "20261220", box={"high": 10460, "low": 10380, "trade_key": "20261220"})
_bround = L.stall_restore(_bpayload, "20261220")
check("箱体持久化往返", _bround is not None and _bround["box"]["high"] == 10460)
check("旧payload无箱体恢复", _old is not None and _old["box"] is None)

# ---- 触发记录与收益回填 ----
_recs = L.stall_log_append([{"ts": i} for i in range(6000)], {"ts": 9999})
check("记录截断5000条", len(_recs) == 5000 and _recs[-1]["ts"] == 9999)
check("坏记录从空开始", L.stall_log_append("bad", {"ts": 1}) == [{"ts": 1}])
check("做多收益为正", abs(L.stall_outcome({"direction": "long", "price": 10000}, 10100) - 1.0) < 1e-9)
check("做空跌为正", abs(L.stall_outcome({"direction": "short", "price": 10000}, 9900) - 1.0) < 1e-9)
check("双停滞原始涨跌", abs(L.stall_outcome({"direction": "dual", "price": 10000}, 9900) + 1.0) < 1e-9)
check("收益坏数据None", L.stall_outcome({"direction": "long", "price": 0}, 100) is None)

# ---- 按等级分组复盘汇总 ----
_rev = L.stall_review_summary([
    {"grade": "A", "outcome_1h": 1.0, "outcome_4h": 2.0},
    {"grade": "A", "outcome_1h": -1.0, "outcome_4h": None},
    {"grade": "B", "outcome_1h": 0.5, "outcome_4h": 0.5},
    {"grade": "C", "outcome_1h": None, "outcome_4h": -0.5},
    "bad",
])
check("复盘A组条数", _rev["A"]["n"] == 2 and _rev["A"]["n1"] == 2)
check("复盘A组胜率", _rev["A"]["winrate1"] == 0.5 and _rev["A"]["avg4"] == 2.0)
check("复盘B组全胜", _rev["B"]["n1"] == 1 and _rev["B"]["win1"] == 1)
check("复盘C组4h负", _rev["C"]["n4"] == 1 and _rev["C"]["win4"] == 0 and _rev["C"]["avg4"] == -0.5)
check("复盘总样本", _rev["total"]["n"] == 4 and _rev["total"]["n1"] == 3)
check("复盘总1h均值", abs(_rev["total"]["avg1"] - (1.0 - 1.0 + 0.5) / 3) < 1e-9)
check("空记录汇总", L.stall_review_summary([])["total"]["n"] == 0)

# ---- 复盘到期判定（按交易秒，午休休市不计；跨日/旧记录不回填）----
_due_same = L.stall_review_due({"trade_key": "k1", "acc": 1000}, 4600, "k1")
check("同日满1h交易秒到期", _due_same["state"] == "ok" and _due_same["diff"] == 3600)
_due_wait = L.stall_review_due({"trade_key": "k1", "acc": 1000}, 2000, "k1")
check("同日未满等待", _due_wait["state"] == "ok" and _due_wait["diff"] == 1000)
# 午休/休市期间累计秒不增长：now_acc 与触发时持平，差为 0，午休不计入复盘时长
_due_break = L.stall_review_due({"trade_key": "k1", "acc": 1000}, 1000, "k1")
check("午休不计复盘时长", _due_break["state"] == "ok" and _due_break["diff"] == 0)
_due_cross = L.stall_review_due({"trade_key": "k1", "acc": 1000}, 9000, "k2")
check("跨交易日不回填", _due_cross["state"] == "cross_day" and _due_cross["diff"] is None)
_due_legacy = L.stall_review_due({"trade_key": "k1", "price": 10000}, 9000, "k1")
check("旧记录无acc跳过", _due_legacy["state"] == "legacy" and _due_legacy["diff"] is None)
_due_neg = L.stall_review_due({"trade_key": "k1", "acc": 5000}, 3000, "k1")
check("交易秒差钳制非负", _due_neg["state"] == "ok" and _due_neg["diff"] == 0)

# ---- 占位量通用识别：兜底常量/累计量连续满10分钟交易秒不变即判无数据 ----
check("兜底25000占位", L.stall_vol_placeholder([(0, 25000), (500, 25000), (700, 25000)]))
check("兜底50000占位", L.stall_vol_placeholder([(0, 50000), (600, 50000), (720, 50000)]))
check("有量增量非占位", not L.stall_vol_placeholder([(0, 1000), (600, 5000), (720, 6000)]))
check("不足两点非占位", not L.stall_vol_placeholder([(0, 25000)]))

# ---- 复盘汇总人话文本 ----
_txt = L.stall_review_text(_rev)
check("复盘文本A级条数", "A级 2次" in _txt)
check("复盘文本胜率", "胜率50%" in _txt)
check("复盘文本均值符号", "+2.00%" in _txt)
check("复盘文本空样本", L.stall_review_text({"total": {"n": 0}}) == "暂无复盘样本")
_txt_low = L.stall_review_text({"B": {"n": 1, "n1": 0, "win1": 0, "winrate1": None, "avg1": None,
                                      "n4": 0, "win4": 0, "winrate4": None, "avg4": None},
                                "total": {"n": 1}})
check("复盘样本不足标注", "样本不足" in _txt_low)

# ---- 阈值自适应波动：因子按振幅缩放并钳制上下限 ----
_hi = [(0, 10000), (1800, 10200), (3600, 10000), (5400, 10200), (7200, 10000)]
_lo = [(0, 10000), (1800, 10001), (3600, 10000), (5400, 10001), (7200, 10000)]
check("高波动因子放大", L.stall_adaptive_factor(_hi) > 1)
check("低波动因子触下限", L.stall_adaptive_factor(_lo) == L.STALL_ADAPT_FACTOR_MIN)
check("样本不足因子回退1", L.stall_adaptive_factor([(0, 10000)]) == 1.0)

# ---- 整数关口与最近关键位 ----
check("关口向上取整", L.stall_round_level(10380) == 10400)
check("关口向下取整", L.stall_round_level(10320) == 10300)
check("关口非法返回None", L.stall_round_level(0) is None)
_lv = [(10400, "整数关口10400"), (10300, "整数关口10300")]
check("贴近关口命中标签", L.stall_nearest_level(10405, _lv)["label"] == "整数关口10400")
check("远离关键位返回None", L.stall_nearest_level(10900, _lv) is None)

# ---- 弹窗理由精简：最多4条，结构/重心优先 ----
_rs = ["结构LH", "回撤适中", "区间宽度够", "外盘同向", "重心下移", "关键位附近"]
_rd = L.stall_trim_reasons(_rs)
check("理由最多4条", len(_rd) == 4)
check("结构重心排前", _rd[0] == "结构LH" and _rd[1] == "重心下移")

# ---- 结局打标：兑现/失效/未定，跨日与旧记录不打标 ----
_rec_long = {"trade_key": "k1", "acc": 1000, "direction": "long",
              "price": 10000, "high": 10080, "low": 10000}
check("做多兑现", L.stall_resolve_tag(_rec_long, 10040, 4000, "k1") == "兑现")
check("做多失效", L.stall_resolve_tag(_rec_long, 9980, 4000, "k1") == "失效")
check("做多未定", L.stall_resolve_tag(_rec_long, 10010, 2000, "k1") == "未定")
_rec_short = {"trade_key": "k1", "acc": 1000, "direction": "short",
              "price": 10000, "high": 10020, "low": 9960}
check("做空兑现", L.stall_resolve_tag(_rec_short, 9960, 4000, "k1") == "兑现")
check("做空失效", L.stall_resolve_tag(_rec_short, 10030, 4000, "k1") == "失效")
check("打标跨日None", L.stall_resolve_tag(_rec_long, 10040, 4000, "k2") is None)
check("打标旧记录None", L.stall_resolve_tag({"direction": "long", "price": 10000}, 10040, 4000, "k1") is None)
check("兑现后破极值不翻失效", L.stall_resolve_tag(_rec_long, 9980, 4000, "k1", prev_tag="兑现") == "兑现")
check("失效后顺向不翻兑现", L.stall_resolve_tag(_rec_short, 9960, 4000, "k1", prev_tag="失效") == "失效")

# ---- 复盘兑现率统计与文本 ----
_rev_tag = L.stall_review_summary([
    {"grade": "A", "outcome_tag": "兑现"},
    {"grade": "A", "outcome_tag": "失效"},
    {"grade": "A", "outcome_tag": "未定"},
])
check("兑现率统计", _rev_tag["A"]["tag_win"] == 1 and _rev_tag["A"]["tag_lose"] == 1
      and abs(_rev_tag["A"]["tag_rate"] - 0.5) < 1e-9)
check("文本含兑现率", "兑现率50%" in L.stall_review_text(_rev_tag))

# ---- 量价联动：缩量逆向不加分；放量逆向扣分 ----
_grav_vol = [(0, 100000), (5400, 120000), (7200, 130000)]  # ratio≈1.5 放大
_grav_volg = L.stall_grade(_grav, _grav_st, "short", vol_series=_gvol)
check("缩量逆向不加分", "缩量逆向" in _grav_volg["reasons"] and "缩量顺向" not in _grav_volg["reasons"])
_exp_g = L.stall_grade(_grav, _grav_st, "short", vol_series=_grav_vol)
check("放量逆向扣分", "放量逆向" in _exp_g["reasons"] and _exp_g["score"] < _gravg["score"])

# ---- 宏观事件预警：30分钟内重磅数据命中并打乱理由；无数据注明；降一档 ----
_now = datetime.datetime(2026, 12, 20, 10, 0)
_evs = [
    {"name": "美国CPI数据公布", "short": "美国CPI", "time": datetime.datetime(2026, 12, 20, 10, 20)},
    {"name": "美国非农就业报告 (NFP)", "short": "非农NFP", "time": datetime.datetime(2026, 12, 20, 12, 0)},
    {"name": "欧元区ZEW景气指数", "short": "ZEW", "time": datetime.datetime(2026, 12, 20, 10, 10)},
]
_ma = L.stall_macro_alert(_evs, _now)
check("宏观30分钟内命中", _ma["hit"] and "CPI" in _ma["label"])
check("宏观打乱理由", "信号易被打乱" in _ma["reason"])
check("宏观无数据注明", L.stall_macro_alert([], _now)["reason"] == "宏观日历无数据")
check("宏观窗外不命中", not L.stall_macro_alert(_evs, datetime.datetime(2026, 12, 20, 9, 0))["hit"])
check("PCE在降级关键词内", "PCE" in L.STALL_IMPORTANT_KEYS)
_pce_evs = [{"name": "美国PCE物价指数", "short": "美国PCE", "time": datetime.datetime(2026, 12, 20, 10, 15)}]
_ma_pce = L.stall_macro_alert(_pce_evs, _now)
check("PCE 30分钟内命中", _ma_pce["hit"] and "PCE" in _ma_pce["label"])
check("PCE窗外不命中", not L.stall_macro_alert(_pce_evs, datetime.datetime(2026, 12, 20, 9, 0))["hit"])
check("宏观降档A→B", L.stall_downgrade("A") == "B")
check("宏观降档B→C", L.stall_downgrade("B") == "C")
check("宏观降档C不变", L.stall_downgrade("C") == "C")

# ---- 时段标注：夜盘/上午/下午/其他 ----
check("夜盘晚段", L.stall_session_label(datetime.datetime(2026, 12, 20, 21, 30)) == "夜盘")
check("夜盘凌晨", L.stall_session_label(datetime.datetime(2026, 12, 21, 1, 0)) == "夜盘")
check("上午段", L.stall_session_label(datetime.datetime(2026, 12, 20, 10, 0)) == "上午")
check("下午段", L.stall_session_label(datetime.datetime(2026, 12, 20, 14, 0)) == "下午")
check("休市归其他", L.stall_session_label(datetime.datetime(2026, 12, 20, 12, 0)) == "其他")

# ---- 持仓关联：同向/反向/无持仓/读不到 ----
check("持仓同向多单", L.stall_position_note("long", {"lots": 2, "is_long": True}) == "已持有多单")
check("持仓反向多信号", L.stall_position_note("long", {"lots": 2, "is_long": False}) == "与当前持仓反向")
check("持仓同向空单", L.stall_position_note("short", {"lots": 2, "is_long": False}) == "已持有空单")
check("持仓反向空信号", L.stall_position_note("short", {"lots": 2, "is_long": True}) == "与当前持仓反向")
check("无持仓不标注", L.stall_position_note("long", {"lots": 0, "is_long": True}) is None)
check("持仓读不到不报错", L.stall_position_note("long", None) is None)

# ---- 重复提醒：首次放行；满2h再弹一次；第三次不再；突破重置 ----
_r1 = L.stall_repeat_check({}, "long", 1000)
check("首次放行", _r1["allow"] and not _r1["repeated"])
_r2 = L.stall_repeat_check(_r1["state"], "long", 1000 + 3600)
check("未满时长不重复", not _r2["allow"])
_r3 = L.stall_repeat_check(_r1["state"], "long", 1000 + 7200)
check("满2h再弹", _r3["allow"] and _r3["repeated"])
_r4 = L.stall_repeat_check(_r3["state"], "long", 1000 + 7200 + 3600)
check("第三次不再弹", not _r4["allow"])
_r5 = L.stall_repeat_check(_r4["state"], "long", 0, breakout=True)
check("突破重置", not _r5["allow"])
_r6 = L.stall_repeat_check(_r5["state"], "long", 5000)
check("重置后首次放行", _r6["allow"])

# ---- 数据源标注：东财兜底提示；新浪不标注 ----
check("东财兜底标注", L.stall_source_note("东财") == "行情源为兜底，价格可能延迟")
check("新浪不标注", L.stall_source_note("新浪") is None)

# ---- 复盘按时段/数据源分组 ----
_rev2 = L.stall_review_summary([
    {"grade": "A", "session": "夜盘", "source": "新浪", "outcome_1h": 1.0, "outcome_tag": "兑现"},
    {"grade": "A", "session": "夜盘", "source": "新浪", "outcome_1h": -1.0, "outcome_tag": "失效"},
    {"grade": "B", "session": "上午", "source": "东财", "outcome_4h": 0.5, "outcome_tag": "兑现"},
])
check("时段分组条数", _rev2["by_session"]["夜盘"]["n"] == 2 and _rev2["by_session"]["上午"]["n"] == 1)
check("时段分组兑现率", _rev2["by_session"]["夜盘"]["tag_win"] == 1 and _rev2["by_session"]["夜盘"]["tag_lose"] == 1)
check("数据源分组条数", _rev2["by_source"]["新浪"]["n"] == 2 and _rev2["by_source"]["东财"]["n"] == 1)
_txt2 = L.stall_review_text(_rev2)
check("文本含时段分组", "按时段" in _txt2 and "夜盘" in _txt2)
check("文本含数据源分组", "按数据源" in _txt2 and "东财" in _txt2)

# ---- 顺势/逆势/震荡判定：现价相对昨结，±0.05% 内为震荡 ----
_SETTLE = 10000.0
check("做多+涨势=顺势", L.stall_trend(10100, _SETTLE, "long")["trend"] == "顺势"
      and L.stall_trend(10100, _SETTLE, "long")["reason"] == "顺势信号")
check("做多+跌势=逆势", L.stall_trend(9900, _SETTLE, "long")["trend"] == "逆势"
      and L.stall_trend(9900, _SETTLE, "long")["reason"] == "逆势信号，胜率低")
check("做空+跌势=顺势", L.stall_trend(9900, _SETTLE, "short")["trend"] == "顺势")
check("做空+涨势=逆势", L.stall_trend(10100, _SETTLE, "short")["trend"] == "逆势")
check("±0.05%内=震荡不标注", L.stall_trend(10003, _SETTLE, "long")["trend"] == "震荡"
      and L.stall_trend(10003, _SETTLE, "long")["reason"] is None)
check("昨结无效=震荡无偏向", L.stall_trend(10000, 0, "long")["trend"] == "震荡"
      and L.stall_trend(10000, 0, "long")["bias"] is None)
check("逆势降档A→B", L.stall_trend_adjust("A", "逆势") == "B")
check("逆势降档B→C", L.stall_trend_adjust("B", "逆势") == "C")
check("顺势不升档", L.stall_trend_adjust("B", "顺势") == "B")
check("震荡不改级", L.stall_trend_adjust("B", "震荡") == "B")

# ---- 趋势持续超龄：翻转/跨日重置，超阈值不再弹 ----
_age0 = L.stall_trend_age({}, "up", 0, "k1")
check("趋势起始归零", _age0["hours"] == 0.0 and _age0["stale"] is False and _age0["since"]["acc"] == 0)
_since = {"bias": "up", "acc": 0, "trade_key": "k1"}
check("持续2h未超龄", not L.stall_trend_age(_since, "up", 7200, "k1")["stale"])
check("持续4h整未超龄", not L.stall_trend_age(_since, "up", 14400, "k1")["stale"])
check("持续5h超龄", L.stall_trend_age(_since, "up", 18000, "k1")["stale"])
check("翻转重置计时", L.stall_trend_age(_since, "down", 18000, "k1")["hours"] == 0.0)
check("跨日重置计时", L.stall_trend_age(_since, "up", 18000, "k2")["hours"] == 0.0)
check("自定义阈值覆盖", not L.stall_trend_age(_since, "up", 18000, "k1", max_hours=6.0)["stale"])

# ---- 复盘按顺势/逆势分组 ----
_rev3 = L.stall_review_summary([
    {"grade": "A", "trend": "顺势", "outcome_1h": 1.0, "outcome_tag": "兑现"},
    {"grade": "A", "trend": "顺势", "outcome_1h": 1.0, "outcome_tag": "兑现"},
    {"grade": "B", "trend": "逆势", "outcome_4h": -0.5, "outcome_tag": "失效"},
])
check("趋势分组条数", _rev3["by_trend"]["顺势"]["n"] == 2 and _rev3["by_trend"]["逆势"]["n"] == 1)
check("趋势分组兑现率", _rev3["by_trend"]["顺势"]["tag_win"] == 2
      and _rev3["by_trend"]["逆势"]["tag_lose"] == 1)
_txt3 = L.stall_review_text(_rev3)
check("文本含趋势分组", "按顺势/逆势" in _txt3 and "顺势" in _txt3 and "逆势" in _txt3)

# ---- 复盘按多/空方向分组（弹窗取历史同类胜率）----
_rev4 = L.stall_review_summary([
    {"direction": "short", "outcome_1h": 1.0},
    {"direction": "short", "outcome_1h": -0.5},
    {"direction": "long", "outcome_1h": 1.0},
    {"direction": "dual", "outcome_1h": 1.0},
])
check("方向分组做空条数", _rev4["by_dir"]["short"]["n"] == 2)
check("方向分组做空胜率", _rev4["by_dir"]["short"]["n1"] == 2
      and _rev4["by_dir"]["short"]["win1"] == 1
      and abs(_rev4["by_dir"]["short"]["winrate1"] - 0.5) < 1e-9
      and abs(_rev4["by_dir"]["short"]["avg1"] - 0.25) < 1e-9)
check("方向分组做多条数", _rev4["by_dir"]["long"]["n"] == 1
      and abs(_rev4["by_dir"]["long"]["winrate1"] - 1.0) < 1e-9)
check("双停滞不入方向分组", "dual" not in _rev4["by_dir"])



# ---- 可配置参数：缺失/非法回退默认，合法覆盖 ----
def _ts(y, m, d, hh=12, mm=0):
    return datetime.datetime(y, m, d, hh, mm).timestamp()


cfg0 = L.stall_load_config({})
check("默认配置", cfg0["window_sec"] == 7200 and cfg0["short_a_score"] == 5 and cfg0["macro_window_min"] == 30)
check("趋势时长默认4h", cfg0["trend_max_hours"] == 4.0)
check("强顺势阈值默认0.5", cfg0["min_change_pct"] == 0.5)
cfg1 = L.stall_load_config({"stall": {"window_sec": 5400, "short_a_score": 4, "macro_window_min": 15, "trend_max_hours": 3.5, "min_change_pct": 0.8}})
check("配置合法覆盖", cfg1["window_sec"] == 5400 and cfg1["short_a_score"] == 4 and cfg1["macro_window_min"] == 15 and cfg1["trend_max_hours"] == 3.5 and cfg1["min_change_pct"] == 0.8)
cfg2 = L.stall_load_config({"stall": {"window_sec": "abc", "short_a_score": 99, "macro_window_min": -5, "trend_max_hours": -1, "min_change_pct": -1}})
check("非法值回退钳制", cfg2["window_sec"] == 7200 and cfg2["short_a_score"] == 10 and cfg2["macro_window_min"] == 1 and cfg2["trend_max_hours"] == 0.5 and cfg2["min_change_pct"] == 0.0)
cfg3 = L.stall_load_config({"stall": {"min_change_pct": "abc"}})
check("阈值非法回退默认", cfg3["min_change_pct"] == 0.5)
check("None cfg 回退默认", L.stall_load_config(None)["window_sec"] == 7200)

# ---- 等级校准提示：A≥B≥C 正常，倒挂且样本≥10 才警告 ----
def _b(resolved, rate):
    return {"tag_resolved": resolved, "tag_rate": rate}


ok = L.stall_grade_discrimination({"A": _b(10, 0.7), "B": _b(10, 0.6), "C": _b(10, 0.5)})
check("校准正常不警告", ok["warn"] is False and ok["note"] == "正常")
bad = L.stall_grade_discrimination({"A": _b(10, 0.5), "B": _b(10, 0.6), "C": _b(10, 0.7)})
check("校准倒挂警告", bad["warn"] is True and "区分度异常" in bad["note"])
low = L.stall_grade_discrimination({"A": _b(3, 0.7), "B": _b(10, 0.6), "C": _b(10, 0.5)})
check("校准样本不足不判断", low["warn"] is False and low["note"] == "样本不足")
check("校准非dict", L.stall_grade_discrimination(None)["note"] == "样本不足")

# ---- 弹窗疲劳统计：日计数累加、近7天、超6偏多 ----
t0 = {}
t1 = L.stall_popup_bump(t0, _ts(2026, 12, 18, 10, 0))
check("弹窗计数+1不改入参", t1["2026-12-18"] == 1 and t0 == {})
t2 = L.stall_popup_bump(t1, _ts(2026, 12, 18, 11, 0))
check("同日累加", t2["2026-12-18"] == 2)
recent = L.stall_popup_recent(t2, dt(2026, 12, 18, 12, 0), 7)
check("近7天条数与当日", len(recent) == 7 and recent[-1]["date"] == "2026-12-18" and recent[-1]["n"] == 2)
over = {}
for _ in range(7):
    over = L.stall_popup_bump(over, _ts(2026, 12, 18, 10, 0))
r2 = L.stall_popup_recent(over, dt(2026, 12, 18, 12, 0), 7)
check("超6标记偏多", r2[-1]["over"] is True)
txtp = L.stall_popup_text(over, dt(2026, 12, 18, 12, 0))
check("疲劳文本含偏多且短日期", "弹窗偏多" in txtp and "2026" not in txtp)

# ---- 周度复盘报告：上周分等级/多空/时段，排除本周；空样本不硬算 ----
now = dt(2026, 12, 21, 9, 0)
recs = [
    {"ts": _ts(2026, 12, 15, 21, 30), "grade": "A", "direction": "long", "session": "夜盘", "outcome_tag": "兑现", "outcome_1h": 0.3},
    {"ts": _ts(2026, 12, 15, 22, 0), "grade": "A", "direction": "long", "session": "夜盘", "outcome_tag": "兑现", "outcome_1h": 0.2},
    {"ts": _ts(2026, 12, 16, 10, 0), "grade": "B", "direction": "short", "session": "上午", "outcome_tag": "失效", "outcome_1h": -0.2},
    {"ts": _ts(2026, 12, 16, 10, 30), "grade": "B", "direction": "short", "session": "上午", "outcome_tag": "失效", "outcome_1h": -0.1},
    {"ts": _ts(2026, 12, 21, 9, 0), "grade": "A", "direction": "long", "session": "夜盘", "outcome_tag": "兑现"},
]
rep = L.stall_weekly_report(recs, now)
check("周度排除本周", rep["count"] == 4)
check("周度等级分桶", rep["grades"]["A"]["n"] == 2 and rep["grades"]["B"]["n"] == 2)
check("周度多空分桶", rep["dirs"]["long"]["n"] == 2 and rep["dirs"]["short"]["n"] == 2)
check("周度最佳时段夜盘", rep["best_session"]["label"] == "夜盘" and abs(rep["best_session"]["tag_rate"] - 1.0) < 1e-9)
check("周度最差时段上午", rep["worst_session"]["label"] == "上午" and rep["worst_session"]["tag_rate"] == 0.0)
txtw = L.stall_weekly_text(rep)
check("周度文本含等级", "A级" in txtw and "B级" in txtw)
check("周度文本含多空", "做多" in txtw and "做空" in txtw)
rep0 = L.stall_weekly_report([], now)
check("周度空样本计数", rep0["count"] == 0)
check("周度空文本", "上周无停滞信号样本" in L.stall_weekly_text(rep0))

# ---- 120分钟连跌3根：序列判定 / 状态机触发 / 走高重置 / 不重复 ----
check("序列连续三根走低", L.falling_bars([10005, 9947, 9894])["trigger"] is True
      and L.falling_bars([10005, 9947, 9894])["closes"] == [10005, 9947, 9894])
check("序列走高不触发", L.falling_bars([9894, 9947, 10005])["trigger"] is False)
check("序列走平不算走低", L.falling_bars([100, 100, 99])["trigger"] is False)
check("不足三根不触发", L.falling_bars([100, 99])["trigger"] is False)

_st = L.trend_down_initial_state()
_a = L.trend_down_feed(_st, 10005)
check("首根不触发", _a["fire"] is False and _a["streak"] == 1)
_b = L.trend_down_feed(_a["state"], 9947)
check("第二根 streak=2", _b["fire"] is False and _b["streak"] == 2)
_c = L.trend_down_feed(_b["state"], 9894)
check("第三根走低触发", _c["fire"] is True and _c["locked"] is True
      and _c["streak"] == 3 and _c["closes"] == [10005, 9947, 9894])
_d = L.trend_down_feed(_c["state"], 9850)
_e = L.trend_down_feed(_d["state"], 9800)
check("触发后继续走低不重复弹", _e["fire"] is False and _e["locked"] is True)
_f = L.trend_down_feed(_e["state"], 9900)
check("走高重置解锁", _f["fire"] is False and _f["locked"] is False)
_g = L.trend_down_feed(_f["state"], 9860)
_h = L.trend_down_feed(_g["state"], 9820)
_i = L.trend_down_feed(_h["state"], 9780)
check("重置后新一轮三连跌再触发", _i["fire"] is True and _i["closes"] == [9860, 9820, 9780])
_j = L.trend_down_feed(L.trend_down_initial_state(), 100)
_k = L.trend_down_feed(_j["state"], 100)
check("走平重置计数", _k["streak"] == 0 and _k["locked"] is False)
_l = L.trend_down_feed(_c["state"], 0)
check("无效价不推进", _l["fire"] is False and _l["streak"] == _c["streak"])


# ---- 成交复盘统计 deal_review_stats ----
_rev_empty = L.deal_review_stats([])
check("复盘空样本 n=0", _rev_empty["n"] == 0)
check("复盘空样本比率/极值为 None", _rev_empty["win_rate"] is None and
      _rev_empty["avg_pnl"] is None and _rev_empty["max_win"] is None and
      _rev_empty["max_loss"] is None)

_rev_rows = [
    ("20261223", "日盘", "买", 1, 885.0),
    ("20261223", "日盘", "卖", 1, -390.0),
    ("20261223", "夜盘", "买", 1, 1575.0),
    ("20261223", "夜盘", "卖", 1, -615.0),
    ("20261223", "日盘", "买", 1, 0.0),
]
_rev = L.deal_review_stats(_rev_rows)
check("复盘总笔数=5", _rev["n"] == 5)
check("复盘累计盈亏=1455", abs(_rev["total_pnl"] - 1455.0) < 1e-6)
check("复盘盈利2/亏损2/持平1", _rev["win"] == 2 and _rev["loss"] == 2 and _rev["flat"] == 1)
check("复盘胜率=0.4", abs(_rev["win_rate"] - 0.4) < 1e-6)
check("复盘单笔期望=291", abs(_rev["avg_pnl"] - 291.0) < 1e-6)
check("复盘最大盈=1575 最大亏=-615", _rev["max_win"] == 1575.0 and _rev["max_loss"] == -615.0)
check("复盘买方向 n=3 盈亏=2460", _rev["by_side"]["买"]["n"] == 3 and
      abs(_rev["by_side"]["买"]["pnl"] - 2460.0) < 1e-6)
check("复盘卖方向 n=2 盈亏=-1005", _rev["by_side"]["卖"]["n"] == 2 and
      abs(_rev["by_side"]["卖"]["pnl"] - (-1005.0)) < 1e-6)
check("复盘日盘 n=3 盈亏=495", _rev["by_session"]["日盘"]["n"] == 3 and
      abs(_rev["by_session"]["日盘"]["pnl"] - 495.0) < 1e-6)
check("复盘夜盘 n=2 盈亏=960", _rev["by_session"]["夜盘"]["n"] == 2 and
      abs(_rev["by_session"]["夜盘"]["pnl"] - 960.0) < 1e-6)
check("复盘分档 盈利2/小亏1/大亏1", _rev["buckets"] == {"盈利": 2, "小亏": 1, "大亏": 1})

_rev_bad = L.deal_review_stats([
    ("", "日盘", "买", 1, None),
    ("", "夜盘", "卖", 1, "abc"),
])
check("复盘脏盈亏行被跳过", _rev_bad["n"] == 0)


# ---- 120分钟翻转：连续3根同色后第一根反向才弹，不足3连不弹 ----
_up3 = [(100, 101), (101, 102), (102, 103)]
_dn3 = [(103, 102), (102, 101), (101, 100)]
# 3连阳后第一根阴 → 做空
_r1 = L.reversal_feed(L.reversal_initial_state(), _up3 + [(103, 102)], "t1")
check("3连阳后阴弹做空", _r1["fire"] is True and _r1["direction"] == "short" and _r1["color"] == "down")
# 3连阴后第一根阳 → 做多
_r2 = L.reversal_feed(L.reversal_initial_state(), _dn3 + [(100, 101)], "t1")
check("3连阴后阳弹做多", _r2["fire"] is True and _r2["direction"] == "long" and _r2["color"] == "up")
# 2连阳后阴不弹
_r3 = L.reversal_feed(L.reversal_initial_state(), [(100, 101), (101, 102), (102, 101)], "t2")
check("2连阳后阴不弹", _r3["fire"] is False)
# 2连阴后阳不弹
_r4 = L.reversal_feed(L.reversal_initial_state(), [(103, 102), (102, 101), (101, 102)], "t2")
check("2连阴后阳不弹", _r4["fire"] is False)
# 连续同向不弹
_r5 = L.reversal_feed(L.reversal_initial_state(), _up3 + [(103, 104)], "t3")
check("连续阳不弹", _r5["fire"] is False)
# 同根重复不弹
_r6 = L.reversal_feed(_r1["state"], _up3 + [(103, 102)], "t1")
check("同根重复不弹", _r6["fire"] is False)
# 走平不弹
_r7 = L.reversal_feed(L.reversal_initial_state(), _up3 + [(103, 103)], "t4")
check("走平不弹", _r7["fire"] is False and _r7["color"] == "flat")
# 无效价不弹
_r8 = L.reversal_feed(L.reversal_initial_state(), _up3 + [(0, 0)], "t5")
check("无效价不弹", _r8["fire"] is False)
# 新根推进后再3连阴转阳再弹做多
_r9 = L.reversal_feed(_r1["state"], _dn3 + [(100, 101)], "t6")
check("新根3连阴后阳再弹做多", _r9["fire"] is True and _r9["direction"] == "long")


print()
if FAIL:
    print("FAILED: %d 项 -> %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("OK：纯逻辑断言全部通过，共 %d 项" % PASS)
