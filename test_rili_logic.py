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

print()
if FAIL:
    print("FAILED: %d 项 -> %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("OK：纯逻辑断言全部通过，共 %d 项" % PASS)
