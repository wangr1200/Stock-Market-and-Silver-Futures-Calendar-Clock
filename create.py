# -*- coding: utf-8 -*-
import sys
import os
import time
import datetime
from zoneinfo import ZoneInfo
import requests
import traceback
import json
import re
import winreg
from urllib.parse import quote
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import AuthorizedSession
import subprocess
import threading
import shutil
from concurrent.futures import ThreadPoolExecutor
import calendar
import logging
from logging.handlers import RotatingFileHandler
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, 
                             QHBoxLayout, QGraphicsDropShadowEffect, QPushButton, 
                             QDialog, QCalendarWidget, QSlider, QCheckBox, 
                             QFormLayout, QComboBox, QColorDialog, QSystemTrayIcon, QMenu, QAction,
                             QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox,
                             QSizePolicy, QLineEdit,
                             QGridLayout)
from PyQt5.QtCore import Qt, QTimer, QPoint, QRect, QRectF, pyqtSignal, QThread, QSize, QUrl
from PyQt5.QtGui import QColor, QBrush, QDesktopServices, QPainter, QIcon, QPixmap, QPen, QPolygon, QPainterPath, QLinearGradient, QFont, QTextDocument, QCloseEvent

# 纯逻辑抽到 rili_logic.py（可独立单测）；此处以原名再导出，旧调用点不变。
# PyInstaller onedir 下 rili_logic 与 create.py 同目录，普通 import 即可被收集。
try:
    from rili_logic import (
        DEFAULT_AG_CONTRACT, DEFAULT_AU_CONTRACT, DEFAULT_AG_MULTIPLIER,
        SNAP_SLOTS as _LOGIC_SNAP_SLOTS,
        safe_float, parse_trade_date as _parse_trade_date,
        normalize_ag_contract as _normalize_ag_contract,
        is_us_dst as _is_us_dst, is_eu_dst as _is_eu_dst,
        deal_time_key as _deal_time_key,
        session_pnl_groups as _session_pnl_groups,
        night_session_label as _night_session_label,
        parse_positions as _parse_positions,
        pick_current_lots as _pick_current_lots,
        deal_review_stats as _deal_review_stats,
        commission_per_side as _commission_per_side,
        roundtrip_commission as _roundtrip_commission,
        pct_direction as _pct_direction,
        is_market_holiday as _logic_is_market_holiday,
        next_holiday as _logic_next_holiday,
        holiday_expiry_warning as _holiday_expiry_warning,
        ref_slot_now as _logic_ref_slot_now,
        snap_cell_value as _logic_snap_cell_value,
        pick_slot_close as _logic_pick_slot_close,
        closed_ref_needed as _logic_closed_ref_needed,
        closed_ref_line as _logic_closed_ref_line,
        closed_ref_sub_line as _logic_closed_ref_sub_line,
        closed_ref_gram_line as _logic_closed_ref_gram_line,
        prev_trading_day as _logic_prev_trading_day,
        night_rollover_valid as _logic_night_rollover_valid,
        prev_slot_values as _logic_prev_slot_values,
        cny_per_gram_from_usd_oz as _logic_cny_per_gram,
        gold_silver_ratio as _logic_gold_silver_ratio,
        ratio_implied_cny_per_gram as _logic_ratio_implied_cny_per_gram,
        ratio_with_asof as _logic_ratio_with_asof,
        candle_open_at as _logic_candle_open_at,
        slot_passed as _logic_slot_passed,
        slot_minutes_elapsed as _logic_slot_minutes_elapsed,
        slot_price_needs_review as _logic_slot_price_needs_review,
        freshness_status as _freshness_status,
        FRESHNESS_DOT as _FRESHNESS_DOT, FRESHNESS_LABEL as _FRESHNESS_LABEL,
        stall_status as _stall_status, STALL_WINDOW_SEC as _STALL_WINDOW_SEC,
        STALL_KEEP_MARGIN_SEC as _STALL_KEEP_MARGIN_SEC,
        ag_trade_key as _ag_trade_key,
        stall_serialize as _stall_serialize, stall_restore as _stall_restore,
        stall_grade as _stall_grade, stall_breakout as _stall_breakout,
        stall_invalidated as _stall_invalidated, stall_xag_diverge as _stall_xag_diverge,
        stall_xag_market_closed as _stall_xag_market_closed,
        stall_log_append as _stall_log_append, stall_outcome as _stall_outcome,
        stall_review_summary as _stall_review_summary,
        stall_review_due as _stall_review_due, stall_review_text as _stall_review_text,
        stall_vol_placeholder as _stall_vol_placeholder,
        stall_round_level as _stall_round_level, stall_resolve_tag as _stall_resolve_tag,
        stall_session_label as _stall_session_label, stall_macro_alert as _stall_macro_alert,
        stall_downgrade as _stall_downgrade, stall_position_note as _stall_position_note,
        stall_repeat_check as _stall_repeat_check, stall_source_note as _stall_source_note,
        stall_trim_reasons as _stall_trim_reasons,
        stall_load_config as _stall_load_config,
        stall_grade_discrimination as _stall_grade_discrimination,
        stall_popup_bump as _stall_popup_bump, stall_popup_text as _stall_popup_text,
        stall_weekly_report as _stall_weekly_report, stall_weekly_text as _stall_weekly_text,
        stall_trend as _stall_trend, stall_trend_adjust as _stall_trend_adjust,
        stall_trend_age as _stall_trend_age,
        STALL_DIR_MIN_SAMPLE as _STALL_DIR_MIN_SAMPLE,
        reversal_initial_state as _reversal_initial_state,
        reversal_feed as _reversal_feed,
    )
except Exception:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from rili_logic import (  # noqa: F811
        DEFAULT_AG_CONTRACT, DEFAULT_AU_CONTRACT, DEFAULT_AG_MULTIPLIER,
        SNAP_SLOTS as _LOGIC_SNAP_SLOTS,
        safe_float, parse_trade_date as _parse_trade_date,
        normalize_ag_contract as _normalize_ag_contract,
        is_us_dst as _is_us_dst, is_eu_dst as _is_eu_dst,
        deal_time_key as _deal_time_key,
        session_pnl_groups as _session_pnl_groups,
        night_session_label as _night_session_label,
        parse_positions as _parse_positions,
        pick_current_lots as _pick_current_lots,
        deal_review_stats as _deal_review_stats,
        commission_per_side as _commission_per_side,
        roundtrip_commission as _roundtrip_commission,
        pct_direction as _pct_direction,
        is_market_holiday as _logic_is_market_holiday,
        next_holiday as _logic_next_holiday,
        holiday_expiry_warning as _holiday_expiry_warning,
        ref_slot_now as _logic_ref_slot_now,
        snap_cell_value as _logic_snap_cell_value,
        pick_slot_close as _logic_pick_slot_close,
        closed_ref_needed as _logic_closed_ref_needed,
        closed_ref_line as _logic_closed_ref_line,
        closed_ref_sub_line as _logic_closed_ref_sub_line,
        closed_ref_gram_line as _logic_closed_ref_gram_line,
        prev_trading_day as _logic_prev_trading_day,
        night_rollover_valid as _logic_night_rollover_valid,
        prev_slot_values as _logic_prev_slot_values,
        cny_per_gram_from_usd_oz as _logic_cny_per_gram,
        gold_silver_ratio as _logic_gold_silver_ratio,
        ratio_implied_cny_per_gram as _logic_ratio_implied_cny_per_gram,
        ratio_with_asof as _logic_ratio_with_asof,
        candle_open_at as _logic_candle_open_at,
        slot_passed as _logic_slot_passed,
        slot_minutes_elapsed as _logic_slot_minutes_elapsed,
        slot_price_needs_review as _logic_slot_price_needs_review,
        freshness_status as _freshness_status,
        FRESHNESS_DOT as _FRESHNESS_DOT, FRESHNESS_LABEL as _FRESHNESS_LABEL,
        stall_status as _stall_status, STALL_WINDOW_SEC as _STALL_WINDOW_SEC,
        STALL_KEEP_MARGIN_SEC as _STALL_KEEP_MARGIN_SEC,
        ag_trade_key as _ag_trade_key,
        stall_serialize as _stall_serialize, stall_restore as _stall_restore,
        stall_grade as _stall_grade, stall_breakout as _stall_breakout,
        stall_invalidated as _stall_invalidated, stall_xag_diverge as _stall_xag_diverge,
        stall_xag_market_closed as _stall_xag_market_closed,
        stall_log_append as _stall_log_append, stall_outcome as _stall_outcome,
        stall_review_summary as _stall_review_summary,
        stall_review_due as _stall_review_due, stall_review_text as _stall_review_text,
        stall_vol_placeholder as _stall_vol_placeholder,
        stall_round_level as _stall_round_level, stall_resolve_tag as _stall_resolve_tag,
        stall_session_label as _stall_session_label, stall_macro_alert as _stall_macro_alert,
        stall_downgrade as _stall_downgrade, stall_position_note as _stall_position_note,
        stall_repeat_check as _stall_repeat_check, stall_source_note as _stall_source_note,
        stall_trim_reasons as _stall_trim_reasons,
        stall_load_config as _stall_load_config,
        stall_grade_discrimination as _stall_grade_discrimination,
        stall_popup_bump as _stall_popup_bump, stall_popup_text as _stall_popup_text,
        stall_weekly_report as _stall_weekly_report, stall_weekly_text as _stall_weekly_text,
        stall_trend as _stall_trend, stall_trend_adjust as _stall_trend_adjust,
        stall_trend_age as _stall_trend_age,
        STALL_DIR_MIN_SAMPLE as _STALL_DIR_MIN_SAMPLE,
        reversal_initial_state as _reversal_initial_state,
        reversal_feed as _reversal_feed,
    )

def play_remind_sound():
    """归档到点提示音：先播自定义语音 wav，失败则系统提示音，再不行蜂鸣；全程异步、不弹窗、不抛异常。"""
    try:
        import winsound
        custom = _resource_path("remind.wav")
        if os.path.exists(custom):
            winsound.PlaySound(custom, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return
        wav = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Media", "notify.wav")
        if os.path.exists(wav):
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            winsound.Beep(1200, 300)
    except Exception:
        try:
            winsound.Beep(1200, 300)
        except Exception:
            pass

def _base_dir():
    """程序目录：打包后为 exe 同级目录，源码运行时为脚本目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

def _data_dir():
    """运行时可写数据固定外置目录（打包重建 dist 不丢历史缓存）；源码/打包一致。"""
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(root, "rili")
    os.makedirs(d, exist_ok=True)
    return d

CONFIG_DIR = _data_dir()

def _migrate_legacy_data():
    """首次外置：把旧程序目录下的可写数据/凭证迁到外置目录，避免历史缓存丢失。"""
    legacy = _base_dir()
    if os.path.abspath(legacy) == os.path.abspath(CONFIG_DIR):
        return
    for name in ("config.json", "macro_cache.json", "macro_cal.json", "gcp-key.json"):
        src = os.path.join(legacy, name)
        dst = os.path.join(CONFIG_DIR, name)
        try:
            if os.path.exists(src) and not os.path.exists(dst):
                shutil.copy2(src, dst)
        except Exception:
            pass

_migrate_legacy_data()

def _internal_dir():
    """打包后只读资源目录（PyInstaller 6 onedir 数据落在 _internal）；源码运行返回脚本目录。"""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(os.path.abspath(sys.executable))
        cand = os.path.join(base, "_internal")
        if os.path.isdir(cand):
            return cand
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return meipass
    return os.path.dirname(os.path.abspath(__file__))

def _resource_path(name):
    """可写目录优先，缺省时回退打包只读资源目录。"""
    p = os.path.join(CONFIG_DIR, name)
    if os.path.exists(p):
        return p
    alt = os.path.join(_internal_dir(), name)
    if os.path.exists(alt):
        return alt
    return p

LOG_FILE = os.path.join(CONFIG_DIR, "error.log")

# 日志：RotatingFileHandler 自动按大小轮转、保留 2 份历史，线程安全
os.makedirs(CONFIG_DIR, exist_ok=True)
_rili_logger = logging.getLogger("rili")
_rili_logger.setLevel(logging.ERROR)
_rili_logger.propagate = False
if not _rili_logger.handlers:
    _log_fh = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=2, encoding="utf-8")
    _log_fh.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    _rili_logger.addHandler(_log_fh)

# 网络超时统一配置（秒）：调优只改这里
T_GCP = 10        # Google Sheets API
T_SINA = 2.5      # 新浪行情
T_EM = 3.0        # 东财快讯 / 外盘行情
T_EM_FALLBACK = 1.8  # 内盘东财多 secid 兜底逐个尝试，单站超时收窄，避免 4 次叠加拖长一轮
T_CRYPTO = 3.5    # Coinbase / Kraken 加密行情
T_CAL = 8.0       # 宏观日历（Narwhal REST 主源 / GoBull .ics 兜底，境外站冷启动建连偏慢）
NARWHAL_API_URL = "https://api.narwhalapi.com/v1/economics/calendar"

# ---- config.json 统一读写：RLock 串行化，临时文件 + os.replace 原子替换 ----
_cfg_lock = threading.RLock()

def _load_cfg():
    """读取 config.json 返回 dict；主文件损坏则回退 config.json.bak；都不可用返回空 dict（需在 _cfg_lock 内调用）。"""
    cfg_path = os.path.join(CONFIG_DIR, "config.json")
    bak_path = cfg_path + ".bak"
    tpl_path = os.path.join(_internal_dir(), "config.json")
    for path in (cfg_path, bak_path, tpl_path):
        try:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception as e:
            log_error(e, "_load_cfg " + os.path.basename(path))
    return {}

def _save_cfg(data):
    """原子写 config.json：先把当前完好旧版备份为 .bak，再落临时文件 os.replace（需在 _cfg_lock 内调用）。"""
    cfg_path = os.path.join(CONFIG_DIR, "config.json")
    bak_path = cfg_path + ".bak"
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        if os.path.exists(cfg_path):
            with open(cfg_path, "rb") as f_old:
                old_bytes = f_old.read()
            with open(bak_path, "wb") as f_bak:
                f_bak.write(old_bytes)
    except Exception as e:
        log_error(e, "_save_cfg backup")
    tmp_path = cfg_path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, cfg_path)
    except Exception:
        # 写半截失败时清理残留临时文件，避免下次写入前留下损坏 .tmp
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        raise

def log_error(err, context_msg=""):
    try:
        _rili_logger.error(
            "ERROR in %s:\nType: %s | Message: %s\nTraceback:\n%s",
            context_msg, type(err).__name__, str(err), traceback.format_exc())
    except Exception:
        pass

try:
    LOCAL_TZ = ZoneInfo("Asia/Shanghai")
except Exception:
    # 精简环境缺时区库时回退固定 UTC+8，避免模块导入即崩
    LOCAL_TZ = datetime.timezone(datetime.timedelta(hours=8))

def now_cn():
    """当前上海时区 aware 时间；统一入口，避免裸 datetime.now() 在跨时区环境下偏差。"""
    return datetime.datetime.now(LOCAL_TZ)

# ================= HTTP 连接复用 =================
# 行情后台是 7 个线程轮询，原先每次请求都新建 TCP/TLS 连接（握手 100~300ms），
# 开盘高峰期等于白耗时间。这里给每个线程一个带连接池的 Session，长连接复用。
_http_local = threading.local()

def http():
    """返回当前线程专属的 requests.Session（连接池复用，不跨线程共享）。"""
    sess = getattr(_http_local, "session", None)
    if sess is None:
        sess = requests.Session()
        adapter = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=8, pool_block=False)
        sess.mount("http://", adapter)
        sess.mount("https://", adapter)
        _http_local.session = sess
    return sess

# ================= Google Sheets 台账读取 =================
_GCP_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
_gcp_local = threading.local()


MACRO_CACHE_FILE = os.path.join(CONFIG_DIR, "macro_cache.json")

def _load_macro_cache():
    """宏观公布值本地缓存：重启后回填，避免历史事件快讯滑出后一直显示同步中。"""
    try:
        if os.path.exists(MACRO_CACHE_FILE):
            with open(MACRO_CACHE_FILE, encoding="utf-8") as f:
                d = json.load(f)
            return d.get("results", {}) or {}, d.get("judgments", {}) or {}
    except Exception as e:
        log_error(e, "_load_macro_cache")
    return {}, {}

def _save_macro_cache(results, judgments):
    try:
        clean_res = {k: v for k, v in results.items() if v and v != "数据同步中"}
        clean_jud = {k: v for k, v in judgments.items() if v}
        with open(MACRO_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"results": clean_res, "judgments": clean_jud,
                       "saved_at": now_cn().strftime("%Y-%m-%d %H:%M:%S")},
                      f, ensure_ascii=False, indent=1)
    except Exception as e:
        log_error(e, "_save_macro_cache")

# ================= 宏观日历（Narwhal REST 主源 / GoBull .ics 兜底） =================
MACRO_CAL_FILE = os.path.join(CONFIG_DIR, "macro_cal.json")
MACRO_ICS_URL = "https://gobull.ai/asset/api/macro.ics?lang=zh"
# ics UID 前缀 → 工具内事件名（GoBull 兜底仅覆盖这 4 个；ADP/ECB 由 Narwhal 提供，缺源再回退本地推算）
_CAL_KEY_MAP = {
    "nfp": "美国非农就业报告 (NFP)",
    "cpi": "美国CPI数据公布",
    "ppi": "美国PPI数据公布",
    "fomc": "美联储利率决议 (FOMC)",
}
_CAL_ISO = "%Y-%m-%d %H:%M:%S"
_macro_cal = None  # {事件名: {"time": naive北京dt, "next_time": naive北京dt|None}}
_macro_cal_lock = threading.Lock()  # 后台刷新线程与主线程读日历字典串行化
_macro_events_cache = {"ts": 0.0, "events": None}  # ts 用 monotonic 秒戳，本地推算事件列表短缓存，秒级倒计时只重算差值
_MACRO_EVENTS_TTL = 60.0


def _parse_cal_iso(s):
    if not s:
        return None
    try:
        return datetime.datetime.strptime(s, _CAL_ISO)
    except ValueError:
        return None


def _load_macro_cal():
    global _macro_cal
    with _macro_cal_lock:
        if _macro_cal is not None:
            return _macro_cal
        _macro_cal = {}
        try:
            if os.path.exists(MACRO_CAL_FILE):
                with open(MACRO_CAL_FILE, encoding="utf-8") as f:
                    d = json.load(f)
                for name, ce in (d.get("events") or {}).items():
                    t = _parse_cal_iso(ce.get("time"))
                    if t:
                        entry = {"time": t, "next_time": _parse_cal_iso(ce.get("next_time"))}
                        if ce.get("pub"):
                            entry["pub"] = ce["pub"]
                        _macro_cal[name] = entry
        except Exception as e:
            log_error(e, "_load_macro_cal")
        return _macro_cal


def _save_macro_cal(cal):
    try:
        out = {}
        for name, ce in cal.items():
            row = {
                "time": ce["time"].strftime(_CAL_ISO),
                "next_time": ce["next_time"].strftime(_CAL_ISO) if ce.get("next_time") else None,
            }
            if ce.get("pub"):
                row["pub"] = ce["pub"]
            out[name] = row
        with open(MACRO_CAL_FILE, "w", encoding="utf-8") as f:
            json.dump({"events": out, "saved_at": now_cn().strftime(_CAL_ISO)},
                      f, ensure_ascii=False, indent=1)
    except Exception as e:
        log_error(e, "_save_macro_cal")


def _parse_macro_ics(text):
    """解析 GoBull .ics，返回 {事件名: {"time": dt, "next_time": dt|None}}；时间为 naive 北京时间。"""
    now = now_cn().replace(tzinfo=None)
    buckets = {k: [] for k in _CAL_KEY_MAP}
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        mu = re.search(r"UID:([a-z0-9]+)-", block)
        if not mu:
            continue
        prefix = mu.group(1)
        if prefix not in buckets:
            continue
        if prefix == "fomc" and "minutes" in block:  # 纪要不进面板
            continue
        md = re.search(r"DTSTART:(\d{8})T(\d{6})Z", block)
        if not md:
            continue
        try:
            dt = datetime.datetime.strptime(md.group(1) + md.group(2), "%Y%m%d%H%M%S")
        except ValueError:
            continue
        buckets[prefix].append(dt + datetime.timedelta(hours=8))  # UTC → 北京
    cal = {}
    for prefix, lst in buckets.items():
        lst.sort()
        future = [d for d in lst if d > now]
        if not future:
            continue
        cal[_CAL_KEY_MAP[prefix]] = {
            "time": future[0],
            "next_time": future[1] if len(future) > 1 else None,
        }
    return cal


# ---- Narwhal 经济日历（主源，结构化 JSON；key 不写死源码）----
# 工具内事件名 → 匹配器（series_id；ADP 需在 values.measure 里认 adp）
_NARWHAL_MATCHERS = [
    ("美国非农就业报告 (NFP)", lambda x: x.get("series_id") == "usa-payroll-employment"),
    ("美国ADP就业人数 (小非农)", lambda x: x.get("series_id") == "usa-employment-statistics"
     and any("adp" in (v.get("measure") or "") for v in (x.get("values") or []))),
    ("美联储利率决议 (FOMC)", lambda x: x.get("series_id") == "usa-policy-rate-decision"),
    ("美国CPI数据公布", lambda x: x.get("series_id") == "usa-consumer-prices"),
    ("美国PPI数据公布", lambda x: x.get("series_id") == "usa-producer-prices"),
    ("美国PCE物价指数", lambda x: x.get("series_id") == "usa-income-and-spending"),
    ("欧洲央行利率决议", lambda x: x.get("series_id") == "emu-policy-rate-decision"),
]

# 各事件优先取的公布值 measure（年率为主）；未列出的由兜底规则取首个有 actual 的年率项
_PUB_MEASURE = {
    "美国PPI数据公布": ["producer_price_change_yoy"],
    "美国CPI数据公布": ["cpi_yoy"],
    "美国PCE物价指数": ["pce_price_index_yoy"],
    "欧洲央行利率决议": ["deposit_facility_rate"],
}

def _narwhal_pub(release, preferred):
    """从 release.values 提取公布值：优先指定 measure，否则取首个有 actual 的年率项。
    actual 缺失但有 consensus 时仍保留预期（供快讯侧补预期算研判）；两者都无返回 None。
    consensus 若首选 measure 缺省，回退到同事件第一条有预期的年率项；percent 归一为 %。"""
    vals = release.get("values") or []

    def _norm_unit(u):
        u = str(u or "").lower()
        return "%" if u in ("percent", "pct", "rate", "%") else (u or "%")

    def _has(v):
        return v.get("actual") is not None or v.get("consensus") is not None

    hit = None
    for m in preferred:
        for v in vals:
            if v.get("measure") == m and _has(v):
                hit = v
                break
        if hit:
            break
    if not hit:
        for v in vals:
            if v.get("actual") is not None and v.get("transformation") == "year_over_year":
                hit = v
                break
    actual = hit.get("actual") if hit else None
    consensus = hit.get("consensus") if hit else None
    if consensus is None:
        for v in vals:
            m = str(v.get("measure") or "")
            if ("core" in m or "ex_food" in m or "ex_food_energy" in m):
                continue
            if v.get("transformation") == "year_over_year" and v.get("consensus") is not None:
                consensus = v.get("consensus")
                break
    if actual is None and consensus is None:
        return None
    return {"actual": actual, "consensus": consensus, "unit": _norm_unit(hit.get("unit") if hit else None)}


def _narwhal_key():
    """Narwhal Bearer key：环境变量优先，其次 config.json；读不到返回空串。"""
    key = os.environ.get("NARWHAL_API_KEY", "").strip()
    if not key:
        try:
            key = str(_load_cfg().get("narwhal_key") or "").strip()
        except Exception:
            key = ""
    return key


def _utc_z_to_cn(s):
    """UTC ISO(带 Z) → naive 北京时间；解析失败返回 None。"""
    if not s:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return dt.astimezone(LOCAL_TZ).replace(tzinfo=None)
    except Exception:
        return None


def _fetch_narwhal_cal():
    """拉 USA/EMU 窗口经济日历，返回 {事件名: {"time": dt, "next_time": dt|None}}；失败返回 None。

    境外站本机直连偶发握手超时，按 (直连, 系统代理) 顺序兜底；翻页复用首个成功的通道。
    """
    key = _narwhal_key()
    if not key:
        return None
    now = now_cn().replace(tzinfo=None)
    grace = datetime.timedelta(hours=24)
    start = (now_cn() - datetime.timedelta(days=7)).date().isoformat()
    end = (now_cn() + datetime.timedelta(days=180)).date().isoformat()
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json",
               "User-Agent": "Mozilla/5.0"}
    proxy = _system_proxy()
    proxies_list = (None, {"http": proxy, "https": proxy}) if proxy else (None,)
    releases, cursor = [], None
    for _ in range(6):  # 翻页上限，防异常死循环
        params = {"countries": "USA,EMU", "start_date": start, "end_date": end, "limit": 100}
        if cursor:
            params["cursor"] = cursor
        data, ok = None, False
        for px in proxies_list:  # 每页都直连+代理双试，不锁定单通道
            try:
                resp = http().get(NARWHAL_API_URL, headers=headers, params=params,
                                  proxies=px, timeout=T_CAL)
                if resp.status_code == 200:
                    data = resp.json()
                    ok = True
                    break
            except Exception:
                continue
        if not ok:
            if releases:
                break  # 后续页失败：保留已取到的前几页，不整体判失败
            return None
        releases.extend(data.get("releases") or [])
        cursor = data.get("next_cursor")
        if not cursor:
            break
    cal = {}
    for name, matcher in _NARWHAL_MATCHERS:
        rels = []
        for x in releases:
            try:
                if matcher(x):
                    t = _utc_z_to_cn(x.get("at"))
                    if t:
                        rels.append((t, x))
            except Exception:
                continue
        rels.sort(key=lambda kv: kv[0])
        times = [t for t, _ in rels]
        future = [t for t in times if t > now - grace]
        if not future:
            continue
        entry = {"time": future[0], "next_time": future[1] if len(future) > 1 else None}
        # 取最近一期 release，已公布则结构化回填 actual/预期（不依赖滚动快讯）
        latest_rel = next((x for t, x in rels if t == future[0]), None)
        if latest_rel and str(latest_rel.get("status")) == "published":
            pub = _narwhal_pub(latest_rel, _PUB_MEASURE.get(name, []))
            if pub and (pub.get("actual") is not None or pub.get("consensus") is not None):
                entry["pub"] = {
                    "actual": str(pub["actual"]) if pub.get("actual") is not None else "",
                    "consensus": str(pub.get("consensus") or ""),
                    "unit": pub.get("unit") or "%",
                }
        cal[name] = entry
    return cal or None


def refresh_macro_calendar():
    """刷新宏观日历：Narwhal 主源，失败回退 GoBull .ics；都失败保留旧缓存。
    返回 (是否成功, 是否主源 Narwhal 命中)。仅兜底成功时主源稍后重试。"""
    global _macro_cal, _macro_events_cache
    cal, narwhal_ok = None, False
    try:
        cal = _fetch_narwhal_cal()
    except Exception as e:
        log_error(e, "refresh_macro_calendar narwhal")
        cal = None
    if cal:
        narwhal_ok = True
    else:
        try:
            resp = http().get(MACRO_ICS_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=T_CAL)
            if resp.status_code == 200:
                cal = _parse_macro_ics(resp.text)
        except Exception as e:
            log_error(e, "refresh_macro_calendar ics")
            cal = None
    if not cal:
        return False, False
    # 合并覆盖：兜底（ics 仅 4 个美国事件）缺失的事件保留主源已有条目，
    # 避免整体清空后 ADP/ECB 回退本地错误推算；兜底条目不抹主源已回填的 pub。
    with _macro_cal_lock:
        merged = dict(_macro_cal or {})
        for name, entry in cal.items():
            if name in merged and entry.get("pub") is None and merged[name].get("pub"):
                entry = dict(entry)
                entry["pub"] = merged[name]["pub"]
            merged[name] = entry
        _macro_cal = merged
    _macro_events_cache = {"ts": 0.0, "events": None}
    _save_macro_cal(merged)
    return True, narwhal_ok

def _system_proxy():
    """读取 Windows 系统代理；读不到兜底 7897。"""
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enable, _ = winreg.QueryValueEx(k, "ProxyEnable")
        server, _ = winreg.QueryValueEx(k, "ProxyServer")
        winreg.CloseKey(k)
        if enable and server:
            if "=" in server:
                for part in server.split(";"):
                    if "=" in part:
                        scheme, addr = part.split("=", 1)
                        if scheme.strip().lower() in ("http", "https"):
                            return "http://" + addr.strip()
                return None
            return "http://" + server.strip()
    except Exception as e:
        log_error(e, "_system_proxy")
    return "http://127.0.0.1:7897"

def _gcp_settings():
    cfg = _load_cfg()
    key_rel = cfg.get("google_key_file", "gcp-key.json")
    key_path = key_rel if os.path.isabs(key_rel) else _resource_path(key_rel)
    sid = cfg.get("google_spreadsheet_id", "")
    proxy = cfg.get("google_proxy", None)
    if proxy is None:
        proxy = _system_proxy()
    return cfg, key_path, proxy, sid

def _gcp_session():
    """当前线程专属的已鉴权 Session；凭据过期由 AuthorizedSession 自动刷新。
    绑定 (key_path, proxy) 签名：配置在运行期变更后，不一致即重建会话，避免沿用旧凭据/代理。"""
    _, key_path, proxy, _ = _gcp_settings()
    sig = (key_path, proxy)
    sess = getattr(_gcp_local, "session", None)
    if sess is not None and getattr(_gcp_local, "sig", None) == sig:
        return sess
    if not os.path.exists(key_path):
        raise RuntimeError("google key 文件缺失: " + key_path)
    creds = Credentials.from_service_account_file(key_path, scopes=_GCP_SCOPES)
    sess = AuthorizedSession(creds)
    if proxy:
        sess.proxies = {"http": proxy, "https": proxy}
    _gcp_local.session = sess
    _gcp_local.sig = sig
    return sess

def _gcp_read(sheet_name, a1_range):
    """读取 Google 台账指定子表区域，返回二维数组（无表头裁剪）；失败抛异常。
    偶发超时/网络抖动时短间隔重试 1 次。"""
    _, _, _, sid = _gcp_settings()
    if not sid:
        raise RuntimeError("google spreadsheet id 未配置")
    rng = "'%s'!%s" % (sheet_name, a1_range)
    url = "https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s" % (sid, quote(rng, safe="!':"))
    last_err = None
    for attempt in range(2):
        try:
            sess = _gcp_session()
            g = sess.get(url, timeout=T_GCP)
            if g.status_code != 200:
                raise RuntimeError("google read %s: HTTP %s %s" % (sheet_name, g.status_code, g.text[:200]))
            return g.json().get("values") or []
        except Exception as e:
            last_err = e
            if attempt == 0:
                # 连接/鉴权类抖动后丢弃线程内旧会话，下次重建新 session，避免沿用旧连接池/代理状态
                try:
                    _gcp_local.session = None
                except Exception:
                    pass
                time.sleep(2.5)
            else:
                raise
    raise last_err

# ---- GCP 读缓存：短 TTL 内复用 HTTP；本地写台账后主动失效 ----
_gcp_cache = {}
_gcp_cache_lock = threading.Lock()
GCP_READ_TTL = 10          # 原始读缓存有效期（秒）
GCP_COMMISSION_TTL = 60    # 佣金解析结果缓存（秒）
GCP_CACHE_MAX = 128        # 缓存条目硬上限：超出先清过期项，再丢最旧，防无限增长
_commission_cache = {"ts": 0.0, "data": None}


def _gcp_read_cached(sheet_name, a1_range, ttl=GCP_READ_TTL):
    """带 TTL 缓存的台账读取：ttl 秒内复用上次 HTTP 结果，减少 API 请求。"""
    key = (sheet_name, a1_range)
    now = time.time()
    with _gcp_cache_lock:
        hit = _gcp_cache.get(key)
        if hit and now - hit[0] <= ttl:
            return hit[1]
    data = _gcp_read(sheet_name, a1_range)
    with _gcp_cache_lock:
        if len(_gcp_cache) >= GCP_CACHE_MAX:
            expired = [k for k, (ts, _) in _gcp_cache.items() if time.time() - ts > ttl]
            for k in expired:
                _gcp_cache.pop(k, None)
            while len(_gcp_cache) >= GCP_CACHE_MAX:
                oldest = min(_gcp_cache, key=lambda k: _gcp_cache[k][0])
                _gcp_cache.pop(oldest, None)
        _gcp_cache[key] = (time.time(), data)
    return data


def _gcp_cache_invalidate(sheet_name=None):
    """本地写入台账后清缓存；不传表名则全清。佣金缓存一并失效。"""
    with _gcp_cache_lock:
        if sheet_name is None:
            _gcp_cache.clear()
        else:
            for k in list(_gcp_cache):
                if k[0] == sheet_name:
                    _gcp_cache.pop(k, None)
        _commission_cache["ts"] = 0.0
        _commission_cache["data"] = None

CLOSE_SHEET = "收盘基准"
CLOSE_SHEET_HEADER = ["日期", "时点", "品种", "收盘价"]

# 时钟大卡固定骨架（每秒仅填充 %s 变量，避免重复拼接整段 HTML）
_CLOCK_HTML_TPL = (
    '<table width="100%%" cellspacing="0" cellpadding="0" style="margin: 0px; padding: 0px; border-collapse: collapse; line-height: 1.2;">'
    '<tr><td align="center" style="font-size: 14px; font-weight: bold; font-family: Consolas, monospace; color: %s; letter-spacing: 2px; padding: 0px; border: none;">%s VISOR HUD // CHRONO-SYNC %s</td></tr>'
    '<tr><td align="center" style="font-size: 60px; font-weight: 600; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; letter-spacing: 2px; padding: 0px 0px 2px 0px; margin: 0px; border: none; color: %s;">%s</td></tr>'
    '<tr><td align="center" style="font-size: 20px; font-weight: bold; font-family: Consolas, \'Microsoft YaHei\', sans-serif; color: %s; padding: 1px 0px 2px 0px; margin: 0px; border: none;">%s</td></tr>'
    '<tr><td align="center" style="font-size: 18px; font-weight: bold; font-family: \'Microsoft YaHei\', sans-serif; color: %s; padding: 2px 0px 1px 0px; margin: 0px; border-top: 1px dashed rgba(148, 163, 184, 0.18);">%s</td></tr>'
    '</table>'
)

def _gcp_list_sheets():
    """返回台账全部子表名；失败抛异常。"""
    _, _, _, sid = _gcp_settings()
    sess = _gcp_session()
    r = sess.get("https://sheets.googleapis.com/v4/spreadsheets/%s?fields=sheets.properties.title" % sid, timeout=T_GCP)
    if r.status_code != 200:
        raise RuntimeError("google list sheets: HTTP %s" % r.status_code)
    return [s["properties"]["title"] for s in r.json().get("sheets", [])]

def _gcp_add_sheet(title):
    """新建子表；已存在则忽略。"""
    _, _, _, sid = _gcp_settings()
    sess = _gcp_session()
    body = {"requests": [{"addSheet": {"properties": {"title": title}}}]}
    sess.post("https://sheets.googleapis.com/v4/spreadsheets/%s:batchUpdate" % sid, json=body, timeout=T_GCP)

def _gcp_append_rows(sheet_name, rows):
    """向子表末尾追加多行；rows 为二维数组。失败抛异常。"""
    _, _, _, sid = _gcp_settings()
    sess = _gcp_session()
    rng = "'%s'!A1" % sheet_name
    url = ("https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s:append"
           "?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS" % (sid, quote(rng, safe="!':")))
    r = sess.post(url, json={"values": rows}, timeout=T_GCP)
    if r.status_code not in (200, 201):
        raise RuntimeError("google append %s: HTTP %s %s" % (sheet_name, r.status_code, r.text[:200]))
    _gcp_cache_invalidate(sheet_name)

MEMO_SHEET = "备忘"
_memo_sheet_ready = False  # 进程内标记：备忘子表+表头已确保过，读路径跳过重复 PUT
# 新建备忘的预填模板：只需填价格数字，前后文字都已写好
MEMO_TEMPLATE = "卖开未平  1手"
MEMO_TEMPLATE_CURSOR = len("卖开未平 ")
# 「＋ 添加备忘」按钮样式：Argus 扁平浅底 + 细边
MEMO_ADD_QSS = (
    "QPushButton {"
    " background: rgba(56,189,248,0.12);"
    " border: 1px solid rgba(56,189,248,0.35); border-radius: 7px;"
    " color: #e2e8f0; font-size: 12px; font-weight: bold; padding: 0px 6px; }"
    "QPushButton:hover {"
    " background: rgba(56,189,248,0.12);"
    " border: 1px solid rgba(56,189,248,0.45); color: #e2e8f0; }"
    "QPushButton:pressed {"
    " background: rgba(56,189,248,0.35); color: #e2e8f0; }"
)

# ================= Argus 扁平深色设计令牌 =================
# 统一配色基准：近黑底分层、卡片深半档、细灰边、单一青蓝强调色、克制涨跌红绿；
# 去掉渐变、彩色侧边条与发光，按钮扁平浅底。
AR_BG     = "#111927"   # 窗口底（旧霓虹）
AR_CARD   = "#161b22"   # 卡片底（旧霓虹）
AR_BORDER = "rgba(56,189,248,0.35)"
AR_TEXT   = "#e2e8f0"
AR_MUTED  = "#94a3b8"
AR_ACCENT = "#38bdf8"
AR_UP     = "#ef4444"   # 涨（红）
AR_DOWN   = "#22c55e"   # 跌（绿）
AR_RADIUS = 8


def _gcp_ensure_memo_sheet(force=False):
    """确保「备忘」子表存在，并校正两列表头（内容 / 录入时间）；进程内标记命中后读路径跳过重复 PUT。"""
    global _memo_sheet_ready
    if _memo_sheet_ready and not force:
        return True
    sheets = _gcp_list_sheets()
    if MEMO_SHEET not in sheets:
        _gcp_add_sheet(MEMO_SHEET)
    _, _, _, sid = _gcp_settings()
    sess = _gcp_session()
    rng = "'%s'!A1:B1" % MEMO_SHEET
    url = "https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s?valueInputOption=USER_ENTERED" % (sid, quote(rng, safe="!':"))
    sess.put(url, json={"values": [["内容", "录入时间"]]}, timeout=T_GCP)
    _memo_sheet_ready = True
    return True

def fetch_memos():
    """从 Google 读取备忘列表（不设上限），返回 [{"t": 内容, "ts": 录入时间}]；失败抛异常。"""
    _gcp_ensure_memo_sheet()
    values = _gcp_read_cached(MEMO_SHEET, "A2:B")
    notes = []
    for row in values:
        if not row:
            continue
        txt = str(row[0]).strip() if row[0] is not None else ""
        ts = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        if txt:
            notes.append({"t": txt, "ts": ts})
    return notes

def save_memos_cloud(notes):
    """全量覆盖写 Google 备忘 A2:B（不设上限），尾部清空；失败抛异常。"""
    _gcp_ensure_memo_sheet(force=True)
    _, _, _, sid = _gcp_settings()
    sess = _gcp_session()
    rows = [[str(it.get("t", "")), str(it.get("ts", ""))] for it in notes]
    if not rows:
        rows = [["", ""]]
    n = len(rows)
    # 记录历史有值行数，便于写完后清空 n 行之后残留的旧备忘数据
    try:
        old_n = len(_gcp_read(MEMO_SHEET, "A2:B"))
    except Exception:
        old_n = n
    rng = "'%s'!A2:B%d" % (MEMO_SHEET, n + 1)
    url = "https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s?valueInputOption=USER_ENTERED" % (sid, quote(rng, safe="!':"))
    r = sess.put(url, json={"values": rows}, timeout=T_GCP)
    if r.status_code not in (200, 201):
        raise RuntimeError("google save memos: HTTP %s %s" % (r.status_code, r.text[:200]))
    if old_n > n:
        tail_from = n + 2
        rng2 = "'%s'!A%d:B%d" % (MEMO_SHEET, tail_from, old_n + 1)
        url2 = "https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s?valueInputOption=USER_ENTERED" % (sid, quote(rng2, safe="!':"))
        sess.put(url2, json={"values": [["", ""] for _ in range(old_n - n)]}, timeout=T_GCP)
    _gcp_cache_invalidate(MEMO_SHEET)

POS_SHEET = "最近10日持仓"


def fetch_positions():
    """读取 Google「最近10日持仓」子表，返回当前持仓汇总 dict；失败抛异常。
    该表为纵向逐日表（日期｜买卖｜夜盘持仓｜日盘持仓），保留最近10个交易日；
    夜盘持仓=02:30 收盘后，日盘持仓=15:00 收盘后；界面只展示最新一行的持仓，
    不累加历史各行。持仓手数/方向以台账录入（截图）为准，不按现价重算。
    history 每项: (date, direction, night_lots, day_lots)。
    """
    values = _gcp_read_cached(POS_SHEET, "A1:D100")
    history, latest = _parse_positions(values)
    if latest is None:
        return {"rows": [], "lots": 0, "sell": 0, "buy": 0,
                "side": "卖", "is_long": False, "avg_price": 0.0,
                "pnl": None, "margin": None, "history": []}
    date, direction, night, day, night_has, day_has = latest
    # 当前持仓取最新快照：日盘列（15:00）晚于夜盘列（02:30），日盘有记录优先日盘，否则回退夜盘
    lots = _pick_current_lots(latest)
    rows = [(date, direction, lots, 0.0, "")]
    sell = lots if direction == "卖" else 0
    buy = lots if direction == "买" else 0
    side = "卖" if sell >= buy else "买"
    return {"rows": rows, "lots": lots, "sell": sell, "buy": buy,
            "side": side, "is_long": side == "买", "avg_price": 0.0,
            "pnl": None, "margin": None, "history": history}

def fetch_fund():
    """读取 Google「资金汇总」子表，返回权益/可用/风险度；失败抛异常。"""
    values = _gcp_read_cached("资金汇总", "A1:B30")
    fund = {}
    for row in values[1:]:
        if not row or len(row) < 2 or row[0] in (None, ""):
            continue
        fund[str(row[0]).strip()] = row[1]
    def _num(key):
        v = fund.get(key, "")
        try:
            return float(str(v).replace(",", "").replace("%", ""))
        except Exception:
            return None
    return {
        "equity": _num("客户权益"),
        "available": _num("可用资金"),
        "margin": _num("保证金占用"),
        "risk": str(fund.get("风险度", "")) if fund.get("风险度") not in (None, "") else "",
        "raw": fund,
    }

def fetch_commission_per_side():
    """读取成交记录表，取买卖各自最新成交时刻那笔手续费；失败抛异常。
    解析结果缓存 GCP_COMMISSION_TTL 秒，避免每次刷新全表扫描。"""
    now = time.time()
    with _gcp_cache_lock:
        if (_commission_cache["data"] is not None
                and now - _commission_cache["ts"] <= GCP_COMMISSION_TTL):
            return _commission_cache["data"]
    values = _gcp_read_cached("成交记录", "A1:L100")
    rows = []
    for row in values[1:]:
        if not row or len(row) < 11:
            continue
        try:
            date = str(row[1]).strip()
            t = str(row[3]).strip() if len(row) > 3 and row[3] is not None else ""
            direction = str(row[6]).strip()
            fee = float(str(row[10]).replace(",", "").replace("%", ""))
        except Exception:
            continue
        if direction not in ("买", "卖"):
            continue
        rows.append((date, t, direction, fee))

    result = _commission_per_side(rows)
    with _gcp_cache_lock:
        _commission_cache["ts"] = time.time()
        _commission_cache["data"] = result
    return result

def fetch_deal_records():
    """读取成交记录表，返回与表头对齐的行列表：
    (合约, 成交日期, 时段, 时刻, 买卖, 开平, 成交价, 手数, 手续费, 平仓盈亏)；失败抛异常。"""
    values = _gcp_read_cached("成交记录", "A1:L500")
    records = []
    for row in values[1:]:
        if not row or len(row) < 11:
            continue
        try:
            contract = str(row[0]).strip()
            date = str(row[1]).strip()
            session = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
            moment = str(row[3]).strip() if len(row) > 3 and row[3] is not None else ""
            direction = str(row[6]).strip()
            open_close = str(row[7]).strip() if len(row) > 7 and row[7] is not None else ""
            price = str(row[8]).strip() if len(row) > 8 and row[8] is not None else ""
            lots = str(row[9]).strip() if len(row) > 9 and row[9] is not None else ""
            fee = str(row[10]).strip() if len(row) > 10 and row[10] is not None else ""
            pnl = str(row[11]).strip() if len(row) > 11 and row[11] is not None else ""
        except Exception:
            continue
        if not contract or direction not in ("买", "卖"):
            continue
        records.append((contract, date, session, moment, direction, open_close,
                        price, lots, fee, pnl))
    return records


DAILY_PNL_SHEET = "每日盈亏"

def fetch_daily_pnl():
    """读取「每日盈亏」表（APP 结算口径，手工补录），返回 {yyyy-MM-dd: 当日盈亏}；表缺失/失败返回空 dict。"""
    m = {}
    try:
        values = _gcp_read_cached(DAILY_PNL_SHEET, "A1:Z100")
    except Exception:
        return m
    for row in values[1:]:
        if not row or len(row) < 2:
            continue
        try:
            date = str(row[0]).strip()
            pnl = float(str(row[1]).replace(",", "").strip())
        except Exception:
            continue
        if len(date) == 8 and date.isdigit():
            m["%s-%s-%s" % (date[:4], date[4:6], date[6:8])] = pnl
    return m




# ================= 新浪行情合并请求 =================
# 7 个行情线程每 3 秒各自请求一次 hq.sinajs.cn，其实标的可以一次 list= 批量取回。
# 这里做请求合并：同一轮里各线程登记自己需要的标的，由第一个线程统一发一次请求，
# 再把各自那段结果回填。任何环节失败，各线程照旧走自己的备用源，行为不变。
_sina_lock = threading.Lock()
_sina_cond = threading.Condition(_sina_lock)
_sina_pending = {}
_sina_draining = [False]
_SINA_GATHER_IDLE = 0.10   # 连续多久无新登记就发车（秒）
_SINA_GATHER_DEADLINE = 0.5  # 本轮登记最长等待（秒）
_SINA_URL = "https://hq.sinajs.cn/list="
_SINA_HEADERS = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
# 与程序里美国/加密行情原本的做法一致：直连，不走系统代理
_SINA_PROXIES = {"http": None, "https": None}


def _sina_flush(entries):
    """一次 HTTP 取回 entries 里全部标的，逐个回填原始 CSV 字符串。"""
    timeout = T_SINA
    for item in entries.values():
        timeout = max(timeout, item.get("timeout") or 0)
    try:
        resp = http().get(_SINA_URL + ",".join(entries.keys()),
                          headers=_SINA_HEADERS, proxies=_SINA_PROXIES, timeout=timeout)
        text = ""
        if getattr(resp, "status_code", 0) == 200:
            resp.encoding = "gbk"
            text = resp.text or ""
        for chunk in text.split(";"):
            if "var hq_str_" not in chunk:
                continue
            try:
                sym = chunk.split("var hq_str_", 1)[1].split("=", 1)[0].strip()
                val = chunk.split('="', 1)[1].rstrip('"\r\n ')
            except Exception:
                continue
            item = entries.get(sym)
            if item:
                item["val"] = val
    except Exception as e:
        log_error(e, "_sina_flush")
    finally:
        for item in entries.values():
            if item["val"] is None:
                item["val"] = ""
            item["ev"].set()


def sina_raw(symbols, timeout=T_SINA):
    """登记标的并返回 {symbol: 原始 CSV 字符串}；同一轮内所有线程只发一次 HTTP。"""
    syms = [s for s in symbols if s]
    if not syms:
        return {}
    items = []
    leader = False
    with _sina_lock:
        for sym in syms:
            item = _sina_pending.get(sym)
            if item is None:
                item = {"ev": threading.Event(), "val": None, "timeout": timeout}
                _sina_pending[sym] = item
                _sina_cond.notify()
            item["timeout"] = max(item.get("timeout") or 0, timeout)
            items.append((sym, item))
        if not _sina_draining[0]:
            _sina_draining[0] = True
            leader = True
    if leader:
        try:
            # 等同一轮的线程把各自标的一起登记上来：有新登记就继续等，
            # 连续 0.1 秒没有新标的或总等待到 0.5 秒就发车
            deadline = time.time() + _SINA_GATHER_DEADLINE
            last_n = len(_sina_pending)
            idle_since = None
            while True:
                with _sina_lock:
                    n = len(_sina_pending)
                    if n != last_n:
                        last_n = n
                        idle_since = time.time()
                    elif idle_since is not None and (time.time() - idle_since) >= _SINA_GATHER_IDLE:
                        break
                    if time.time() >= deadline:
                        break
                    _sina_cond.wait(timeout=_SINA_GATHER_IDLE)
            while True:
                with _sina_lock:
                    if not _sina_pending:
                        _sina_draining[0] = False
                        break
                    entries = dict(_sina_pending)
                    _sina_pending.clear()
                _sina_flush(entries)
        except Exception:
            with _sina_lock:
                _sina_draining[0] = False
    for sym, item in items:
        item["ev"].wait(timeout + 1.5)
    return {sym: (item["val"] or "") for sym, item in items}


def sina_text(symbols, timeout=T_SINA):
    """返回形如 var hq_str_xxx="..."; 的多行文本，供原有解析逻辑直接使用。"""
    raw = sina_raw(symbols, timeout)
    lines = []
    for sym in symbols:
        val = raw.get(sym)
        if val:
            lines.append('var hq_str_%s="%s";' % (sym, val))
    return "\n".join(lines)


def cleanup_cache():
    try:
        # 改为只清理专用缓存目录中的明确缓存文件，绝不能删除源码、配置或其他用户文件
        cache_dir = os.path.expanduser("~/.market_clock_cache")
        if not os.path.exists(cache_dir):
            return
            
        now_ts = now_cn().timestamp()
        expire_seconds = 30 * 24 * 3600
        
        # 定义允许清理的明确缓存文件扩展名或前缀
        allowed_extensions = (".tmp", ".cache", ".bak")
        
        for filename in os.listdir(cache_dir):
            filepath = os.path.join(cache_dir, filename)
            if os.path.isfile(filepath):
                # 仅清理明确符合缓存特征的文件（例如以 .tmp / .cache 结尾，或临时生成的非核心配置数据）
                # 严格排除 config.json 等核心配置数据
                if filename.lower().endswith(allowed_extensions) and filename.lower() != "config.json":
                    file_mtime = os.path.getmtime(filepath)
                    if now_ts - file_mtime > expire_seconds:
                        try:
                            os.remove(filepath)
                        except Exception:
                            pass
    except Exception as e:
        log_error(e, "CleanupCache")

HOLIDAY_SCHEDULE = {
    "2026-01-01": {"types": ["A", "HK", "AG"], "reason": "元旦休市"},
    "2026-01-02": {"types": ["A", "HK", "AG"], "reason": "元旦假期休市"},
    "2026-02-16": {"types": ["A", "HK", "AG"], "reason": "春节假期休市"},
    "2026-02-17": {"types": ["A", "HK", "AG"], "reason": "春节假期休市"},
    "2026-02-18": {"types": ["A", "HK", "AG"], "reason": "春节假期休市"},
    "2026-02-19": {"types": ["A", "HK", "AG"], "reason": "春节假期休市"},
    "2026-02-20": {"types": ["A", "AG"], "reason": "春节假期休市"},
    "2026-02-23": {"types": ["A", "AG"], "reason": "春节假期休市"},
    "2026-04-06": {"types": ["A", "HK", "AG"], "reason": "清明节休市"},
    "2026-05-01": {"types": ["A", "HK", "AG"], "reason": "劳动节休市"},
    "2026-05-04": {"types": ["A", "AG"], "reason": "劳动节假期休市"},
    "2026-05-05": {"types": ["A", "AG"], "reason": "劳动节假期休市"},
    "2026-05-25": {"types": ["HK"], "reason": "佛诞日休市（港股）"},
    "2026-06-19": {"types": ["A", "HK", "AG"], "reason": "端午节休市"},
    "2026-07-01": {"types": ["HK"], "reason": "香港特别行政区成立纪念日休市（港股）"},
    "2026-09-25": {"types": ["A", "AG"], "reason": "中秋节休市"},
    "2026-09-28": {"types": ["HK"], "reason": "中秋节翌日休市（港股）"},
    "2026-10-01": {"types": ["A", "HK", "AG"], "reason": "国庆节休市"},
    "2026-10-02": {"types": ["A", "HK", "AG"], "reason": "国庆节假期休市"},
    "2026-10-05": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2026-10-06": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2026-10-07": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2026-10-19": {"types": ["HK"], "reason": "重阳节休市（港股）"},
    "2026-12-25": {"types": ["HK"], "reason": "圣诞节休市（港股）"},

    "2027-01-01": {"types": ["A", "HK", "AG"], "reason": "元旦休市"},
    "2027-02-05": {
        "types": ["A", "HK", "AG"], 
        "reason": "A股/白银休市；港股农历新年前夕半日市（12:00收市）",
        "market_hours": {
            "HK": [{"open": "09:30", "close": "12:00"}]
        }
    },
    "2027-02-08": {"types": ["A", "HK", "AG"], "reason": "春节假期休市（农历年初三）"},
    "2027-02-09": {"types": ["A", "HK", "AG"], "reason": "春节假期休市（农历年初四）"},
    "2027-02-10": {"types": ["A", "AG"], "reason": "春节假期休市"},
    "2027-02-11": {"types": ["A", "AG"], "reason": "春节假期休市"},
    "2027-02-12": {"types": ["A", "AG"], "reason": "春节假期休市"},
    "2027-03-26": {"types": ["HK"], "reason": "耶稣受难节休市（港股）"},
    "2027-03-29": {"types": ["HK"], "reason": "复活节周一休市（港股）"},
    "2027-04-05": {"types": ["A", "HK", "AG"], "reason": "清明节休市"},
    "2027-05-03": {"types": ["A", "AG"], "reason": "劳动节假期休市"},
    "2027-05-04": {"types": ["A", "AG"], "reason": "劳动节假期休市"},
    "2027-05-05": {"types": ["A", "AG"], "reason": "劳动节假期休市"},
    "2027-05-13": {"types": ["HK"], "reason": "佛诞休市（港股）"},
    "2027-06-09": {"types": ["A", "HK", "AG"], "reason": "端午节休市"},
    "2027-07-01": {"types": ["HK"], "reason": "香港特别行政区成立纪念日休市（港股）"},
    "2027-09-15": {"types": ["A", "AG"], "reason": "中秋节休市（A股/白银）"},
    "2027-09-16": {"types": ["HK"], "reason": "中秋节翌日休市（港股）"},
    "2027-10-01": {"types": ["A", "HK", "AG"], "reason": "国庆日休市"},
    "2027-10-04": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2027-10-05": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2027-10-06": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2027-10-07": {"types": ["A", "AG"], "reason": "国庆节假期休市"},
    "2027-10-08": {"types": ["HK"], "reason": "重阳节休市（港股）"},
    "2027-12-24": {
        "types": ["HK"], 
        "reason": "圣诞前夕半日市（12:00收市，港股）",
        "market_hours": {
            "HK": [{"open": "09:30", "close": "12:00"}]
        }
    },
    "2027-12-27": {"types": ["HK"], "reason": "圣诞后首个工作日休市（港股）"},
    "2027-12-31": {
        "types": ["HK"], 
        "reason": "新年前夕半日市（12:00收市，港股）",
        "market_hours": {
            "HK": [{"open": "09:30", "close": "12:00"}]
        }
    }
}

def get_dynamic_macro_events():
    global _macro_events_cache
    now = now_cn().replace(tzinfo=None)  # 事件时间按本地墙上时间构造为 naive，比较保持同型
    if _macro_events_cache["events"] is not None and \
            time.monotonic() - _macro_events_cache["ts"] < _MACRO_EVENTS_TTL:
        return _macro_events_cache["events"]
    y, m = now.year, now.month
    grace = datetime.timedelta(hours=24)

    def _safe_dt(yy, mo, dd, hh, mm):
        # 跨月构造前先校验天数：非法日（如 2 月 30 号）clamp 到当月最后一天，避免 ValueError
        last = calendar.monthrange(yy, mo)[1]
        dd = min(dd, last)
        return datetime.datetime(yy, mo, dd, hh, mm)

    def _next_or_recent_us(day, dst_hour, dst_minute):
        cand = _safe_dt(y, m, day, dst_hour, dst_minute)
        if not _is_us_dst(cand):
            cand += datetime.timedelta(hours=1)
        ny = y + (1 if m == 12 else 0)
        nm = (m % 12) + 1
        cand_next = _safe_dt(ny, nm, day, dst_hour, dst_minute)
        if not _is_us_dst(cand_next):
            cand_next += datetime.timedelta(hours=1)
        if cand + grace > now:
            return cand, cand_next
        nny = ny + (1 if nm == 12 else 0)
        nnm = (nm % 12) + 1
        cand_after_next = _safe_dt(nny, nnm, day, dst_hour, dst_minute)
        if not _is_us_dst(cand_after_next):
            cand_after_next += datetime.timedelta(hours=1)
        return cand_next, cand_after_next

    def _next_or_recent_eu(day, dst_hour, dst_minute):
        cand = _safe_dt(y, m, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand):
            cand += datetime.timedelta(hours=1)
        ny = y + (1 if m == 12 else 0)
        nm = (m % 12) + 1
        cand_next = _safe_dt(ny, nm, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand_next):
            cand_next += datetime.timedelta(hours=1)
        if cand + grace > now:
            return cand, cand_next
        nny = ny + (1 if nm == 12 else 0)
        nnm = (nm % 12) + 1
        cand_after_next = _safe_dt(nny, nnm, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand_after_next):
            cand_after_next += datetime.timedelta(hours=1)
        return cand_next, cand_after_next

    def _next_or_recent_us_wd(wd, dst_hour, dst_minute):
        # wd: 周一=0 ... 周日=6；取当月第一个该周几（ADP=周三2，NFP=周五4）
        def _cand(yy, mo):
            day = 1 + (wd - datetime.datetime(yy, mo, 1).weekday()) % 7
            c = _safe_dt(yy, mo, day, dst_hour, dst_minute)
            if not _is_us_dst(c):
                c += datetime.timedelta(hours=1)
            return c
        ny = y + (1 if m == 12 else 0)
        nm = (m % 12) + 1
        cand = _cand(y, m)
        cand_next = _cand(ny, nm)
        if cand + grace > now:
            return cand, cand_next
        nny = ny + (1 if nm == 12 else 0)
        nnm = (nm % 12) + 1
        return cand_next, _cand(nny, nnm)

    nfp_t, nfp_next = _next_or_recent_us_wd(4, 20, 30)
    adp_t, adp_next = _next_or_recent_us_wd(2, 20, 15)
    fomc_t, fomc_next = _next_or_recent_us(19, 2, 0)
    cpi_t, cpi_next = _next_or_recent_us(12, 20, 30)
    ppi_t, ppi_next = _next_or_recent_us(13, 20, 30)
    pce_t, pce_next = _next_or_recent_us(23, 20, 30)
    ecb_t, ecb_next = _next_or_recent_eu(15, 20, 15)

    # 日历命中（Narwhal 主源，GoBull 兜底）用真实排期；未命中回退本地推算
    cal = _load_macro_cal()
    def _cal_or_local(name, local_t, local_next):
        ce = cal.get(name)
        if ce and ce.get("time"):
            return ce["time"], ce.get("next_time") or local_next
        return local_t, local_next

    nfp_t, nfp_next = _cal_or_local("美国非农就业报告 (NFP)", nfp_t, nfp_next)
    adp_t, adp_next = _cal_or_local("美国ADP就业人数 (小非农)", adp_t, adp_next)
    fomc_t, fomc_next = _cal_or_local("美联储利率决议 (FOMC)", fomc_t, fomc_next)
    cpi_t, cpi_next = _cal_or_local("美国CPI数据公布", cpi_t, cpi_next)
    ppi_t, ppi_next = _cal_or_local("美国PPI数据公布", ppi_t, ppi_next)
    pce_t, pce_next = _cal_or_local("美国PCE物价指数", pce_t, pce_next)
    ecb_t, ecb_next = _cal_or_local("欧洲央行利率决议", ecb_t, ecb_next)

    events = [
        {"name": "美国非农就业报告 (NFP)", "time": nfp_t, "next_time": nfp_next},
        {"name": "美国ADP就业人数 (小非农)", "time": adp_t, "next_time": adp_next},
        {"name": "美联储利率决议 (FOMC)", "time": fomc_t, "next_time": fomc_next},
        {"name": "美国CPI数据公布", "time": cpi_t, "next_time": cpi_next},
        {"name": "美国PPI数据公布", "time": ppi_t, "next_time": ppi_next},
        {"name": "美国PCE物价指数", "time": pce_t, "next_time": pce_next},
        {"name": "欧洲央行利率决议", "time": ecb_t, "next_time": ecb_next}
    ]
    _macro_events_cache = {"ts": time.monotonic(), "events": events}
    return events

_MACRO_SHORT = {
    "美国ADP就业人数 (小非农)": "ADP小非农",
    "美国非农就业报告 (NFP)": "非农NFP",
    "美国CPI数据公布": "美国CPI",
    "美国PPI数据公布": "美国PPI",
    "美国PCE物价指数": "美国PCE",
    "美联储利率决议 (FOMC)": "美联储FOMC",
    "欧洲央行利率决议": "欧央行利率",
}

COLOR_THEMES = {
    "流光霓虹 (Neon Aurora Flow)": {
        "bg_color": "#0d1117",
        "time_color": "#38bdf8",
        "card_bg": "#161b22",
        "accent": "#f43f5e"
    },
    "琥珀机甲 HUD (Tactical Amber Mecha)": {
        "bg_color": "#090d16",
        "time_color": "#fbbf24",
        "card_bg": "#111927",
        "accent": "#ef4444"
    },
    "赛博极夜 (Cyber Midnight)": {
        "bg_color": "#0f172a",
        "time_color": "#38bdf8",
        "card_bg": "#141820",
        "accent": "#34d399"
    },
    "极光暗夜 (Aurora Terminal)": {
        "bg_color": "#0f172a",
        "time_color": "#34d399",
        "card_bg": "#141820",
        "accent": "#facc15"
    },
    "电音暗影 (Electro Pulse)": {
        "bg_color": "#141820",
        "time_color": "#facc15",
        "card_bg": "#0f172a",
        "accent": "#38bdf8"
    },
    "极简黑卡 (Tactical Black)": {
        "bg_color": "#0b0b0d",
        "time_color": "#f2f2f3",
        "card_bg": "#161618",
        "accent": "#e5484d"
    },
    "同花顺浅色 (Light)": {
        "bg_color": "#f3f5f8",
        "time_color": "#1f2937",
        "card_bg": "#ffffff",
        "accent": "#1e4fa3"
    },
    "同花顺深色 (Dark)": {
        "bg_color": "#16181c",
        "time_color": "#e5e7eb",
        "card_bg": "#23262b",
        "accent": "#38bdf8"
    }
}

def _autostart_target():
    if getattr(sys, "frozen", False):
        return os.path.abspath(sys.executable)
    if sys.argv and sys.argv[0] and not sys.argv[0].startswith("-"):
        return os.path.abspath(sys.argv[0])
    return os.path.abspath(__file__)

def check_autostart():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(key, "MarketDesktopClock")
        winreg.CloseKey(key)
        return bool(value) and os.path.exists(_autostart_target())
    except Exception:
        return False

def set_autostart(enable):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        if enable:
            target = _autostart_target()
            if target.endswith(".py"):
                cmd = f'"{sys.executable}" "{target}"'
            else:
                cmd = f'"{target}"'
            winreg.SetValueEx(key, "MarketDesktopClock", 0, winreg.REG_SZ, cmd)
            check_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
            saved, _ = winreg.QueryValueEx(check_key, "MarketDesktopClock")
            winreg.CloseKey(check_key)
            winreg.CloseKey(key)
            return saved == cmd
        try:
            winreg.DeleteValue(key, "MarketDesktopClock")
        except Exception as e:
            log_error(e, "set_autostart")
        winreg.CloseKey(key)
        return True
    except Exception:
        return False

class SilentTipDialog(QDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(320, 160)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.init_ui(title, message)

    def init_ui(self, title_text, msg_text):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        container = QWidget(self)
        container.setStyleSheet(
            "QWidget {"
            "    background-color: %s;"
            "    border-radius: 12px;"
            "    border: 1px solid %s;"
            "}" % (AR_BG, AR_BORDER)
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 4)
        container.setGraphicsEffect(shadow)
        main_layout.addWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title_lbl = QLabel("[提示] " + title_text)
        title_lbl.setStyleSheet("color: #e2e8f0; font-size: 15px; font-weight: bold; border: none; background: transparent;")
        layout.addWidget(title_lbl)

        msg_lbl = QLabel(msg_text)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet("color: #e2e8f0; font-size: 13px; border: none; background: transparent; line-height: 1.4;")
        layout.addWidget(msg_lbl)

        ok_btn = QPushButton("确定")
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: rgba(56,189,248,0.16);"
            "    color: #38bdf8;"
            "    border: 1px solid rgba(56,189,248,0.35);"
            "    border-radius: 6px;"
            "    padding: 6px 16px;"
            "    font-weight: bold;"
            "    font-size: 13px;"
            "}"
            "QPushButton:hover {"
            "    background-color: rgba(56,189,248,0.28);"
            "}"
        )
        ok_btn.clicked.connect(self.accept)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)


class ReversalDialog(QDialog):
    """120分钟阴阳翻转极简弹窗：只显示方向，做多红 / 做空绿。"""

    def __init__(self, direction, parent=None):
        super().__init__(parent)
        self.direction = direction
        self.setWindowTitle("方向")
        self.resize(260, 180)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.init_ui()

    def init_ui(self):
        is_long = self.direction == "long"
        bg = "#c62828" if is_long else "#2e7d32"
        text = "做多" if is_long else "做空"
        main = QVBoxLayout(self)
        main.setContentsMargins(12, 12, 12, 12)
        container = QWidget(self)
        container.setStyleSheet("QWidget{background-color:%s;border-radius:14px;}" % bg)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 4)
        container.setGraphicsEffect(shadow)
        main.addWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("color:#fff;font-size:30px;font-weight:bold;border:none;background:transparent;")
        layout.addWidget(lbl)
        btn = QPushButton("确定")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(
            "QPushButton{background-color:rgba(255,255,255,0.18);color:#fff;"
            "border:1px solid rgba(255,255,255,0.35);border-radius:8px;"
            "padding:7px 18px;font-weight:bold;font-size:13px;}"
            "QPushButton:hover{background-color:rgba(255,255,255,0.28);}")
        btn.clicked.connect(self.accept)
        bl = QHBoxLayout()
        bl.addStretch()
        bl.addWidget(btn)
        bl.addStretch()
        layout.addLayout(bl)


class MacroDetailDialog(QDialog):
    def __init__(self, event_name, event_info, parent=None):
        super().__init__(parent)
        self.event_name = event_name
        self.event_info = event_info
        self.drag_pos = QPoint()
        
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(420, 320)
        self.init_ui()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        box = QWidget(self)
        box.setStyleSheet(
            "QWidget {"
            "    background-color: %s;"
            "    border-radius: 10px;"
            "    border: 1px solid %s;"
            "}" % (AR_BG, AR_BORDER)
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(0, 0, 0, 190))
        shadow.setOffset(0, 4)
        box.setGraphicsEffect(shadow)
        outer.addWidget(box)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title_lbl = QLabel("📊 宏观事件深度解析 — " + self.event_name)
        title_lbl.setStyleSheet("color: #e2e8f0; font-size: 14px; font-weight: bold; border: none; background: transparent;")
        
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; border: none; color: #94a3b8; font-size: 14px; font-weight: bold; } QPushButton:hover { color: #e2e8f0; background-color: rgba(56,189,248,0.12); border-radius: 4px; }")
        close_btn.clicked.connect(self.close)

        header.addWidget(title_lbl)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        content_card = QWidget()
        content_card.setStyleSheet("background-color: %s; border-radius: 8px; border: 1px solid %s;" % (AR_CARD, AR_BORDER))
        c_layout = QVBoxLayout(content_card)
        c_layout.setContentsMargins(12, 10, 12, 10)
        c_layout.setSpacing(6)

        status_txt = self.event_info if self.event_info else "已公布: 数据正在同步中"
        self.status_lbl = QLabel(status_txt)
        self.status_lbl.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: bold; border: none;")
        c_layout.addWidget(self.status_lbl)

        analysis_text = self.get_analysis_content()
        self.detail_lbl = QLabel(analysis_text)
        self.detail_lbl.setWordWrap(True)
        self.detail_lbl.setStyleSheet("color: #e2e8f0; font-size: 12px; border: none; line-height: 1.4;")
        c_layout.addWidget(self.detail_lbl)

        layout.addWidget(content_card)

        footer_lbl = QLabel("提示：点击窗口任意空白处可拖拽浮窗位置")
        footer_lbl.setStyleSheet("color: #94a3b8; font-size: 10px; border: none; background: transparent;")
        footer_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer_lbl)

    def get_analysis_content(self):
        name = self.event_name
        if "PCE" in name:
            return (
                "<b>【个人消费支出物价指数 (PCE) 解读】</b><br>"
                "• <b>市场影响</b>：PCE 是美联储最看重的通胀指标，连同个人收入与支出一并发布，直接影响降息路径预期。<br>"
                "• <b>贵金属联动</b>：核心 PCE 高于预期往往推升美债收益率与美元，短线压制黄金白银；通胀降温则强化宽松预期，利好贵金属走强。<br>"
                "• <b>交易策略</b>：重点关注核心 PCE 环比与同比，结合前一日 CPI 交叉验证通胀粘性。"
            )
        if "PPI" in name:
            return (
                "<b>【生产者物价指数 (PPI) 解读】</b><br>"
                "• <b>市场影响</b>：美国生产者物价指数（PPI）衡量企业端出厂价格变化，是消费者通胀（CPI）的前瞻性指标。<br>"
                "• <b>贵金属联动</b>：若PPI超预期走高，反映上游通胀压力向终端传导，往往推升美债收益率与美元，短线利空黄金/白银；若PPI回落，则强化降息预期，利好贵金属走强。<br>"
                "• <b>交易策略</b>：重点关注核心PPI环比与同比增速，结合前一日CPI数据综合判断通胀粘性。"
            )
        elif "CPI" in name:
            return (
                "<b>【核心数据解读】</b><br>"
                "• <b>市场影响</b>：美国消费者物价指数（CPI）是评估通胀压力与美联储货币政策走向的关键风向标。<br>"
                "• <b>贵金属联动</b>：若实际通胀高于预期，通常强化加息预期或推迟降息，利空黄金/白银；反之若通胀降温，贵金属与工业银将迎来爆发性买盘。<br>"
                "• <b>资产配置建议</b>：密切关注核心CPI的分项粘性，高通胀环境下实体矿产（如锑、银、金）具备天然抗通胀避险溢价."
            )
        elif "ADP" in name:
            return (
                "<b>【ADP就业人数 (小非农) 解读】</b><br>"
                "• <b>市场影响</b>：ADP 统计美国私企新增就业人数，是周五非农的前哨参考，常用来预判劳动力市场松紧。<br>"
                "• <b>贵金属联动</b>：数据超预期强劲常带动美元与美债收益率反弹，短线压制金银；若走弱则升温降息预期，利好贵金属。<br>"
                "• <b>交易策略</b>：作为非农前瞻参考，波动通常小于非农，宜结合周五非农综合判断。"
            )
        elif "非农" in name:
            return (
                "<b>【非农就业报告 (NFP) 解读】</b><br>"
                "• <b>市场影响</b>：非农就业人数及失业率直接反映美国劳动力市场景气度。<br>"
                "• <b>贵金属联动</b>：就业数据超预期强劲常带动美元指数反弹，压制以美元计价的贵金属短期价格；若就业恶化，降息预期升温将引发贵金属和矿业股走强。<br>"
                "• <b>交易策略</b>：数据公布前后1小时市场波动剧烈，建议结合仓位与技术支撑位做好风险防控."
            )
        elif "美联储" in name or "FOMC" in name:
            return (
                "<b>【美联储利率决议 (FOMC) 解读】</b><br>"
                "• <b>市场影响</b>：决议声明及鲍威尔新闻发布会定调全球流动性周期。<br>"
                "• <b>贵金属联动</b>：鸽派转向或降息落地通常是贵金属牛市的核心催化剂；长线来看，法定货币信誉稀释下，工业银与战略稀缺矿产表现弹性巨大。<br>"
                "• <b>资产配置建议</b>：重点关注点阵图及终端利率预期变化."
            )
        else:
            return (
                "<b>【宏观事件专业解读】</b><br>"
                "• 该事件对全球大宗商品、外汇及权益市场具有重要指导意义。<br>"
                "• 建议投资者结合实时汇率、行业库存及地缘政治变动综合评估仓位."
            )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_pos)
            event.accept()


class TradeLedgerDialog(QDialog):
    """期货成交台账面板：概览 / 持仓 / 归档提醒 / 台账入口。"""
    LEDGER_URL = "https://docs.google.com/spreadsheets/d/1D33n_2wi2JWY6RmDC116FcI0d5P9DNYfnalWkQnK788/edit"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("期货交易台账")
        self.resize(760, 760)
        self.setMinimumSize(520, 480)
        self.init_ui()

    def _fill_table(self, table, headers, rows, col_colors=None):
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().setDefaultSectionSize(22)
        table.setStyleSheet("QTableWidget { background:#ffffff;color:#1f2937;border:none;font-size:12px;gridline-color:#e5e7eb;selection-background-color:#dbe7f5;} QTableWidget::item { background:#ffffff;color:#1f2937;} QTableWidget::item:selected { background:#dbe7f5;color:#1e4fa3;} QHeaderView::section { background:#f3f5f8;color:#6b7280;border:none;padding:4px; }")
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                item.setBackground(QBrush(QColor("#ffffff")))
                if col_colors and j in col_colors:
                    item.setForeground(QBrush(QColor(col_colors[j])))
                else:
                    item.setForeground(QBrush(QColor("#1f2937")))
                table.setItem(i, j, item)

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(8)
        self.setStyleSheet("QDialog { background-color: #f3f5f8; }")

        title = QLabel("期货交易台账")
        title.setStyleSheet("color:#1f2937;font-size:16px;font-weight:bold;")
        outer.addWidget(title)

        # 持仓汇总：读取主窗口拉取的 Google 台账持仓
        if self.parent():
            with getattr(self.parent(), "_pos_lock", threading.Lock()):
                remote = getattr(self.parent(), "remote_pos", None)
                fund = getattr(self.parent(), "remote_fund", None)
        else:
            remote = None
            fund = None
        if not remote:
            remote = {"rows": [], "lots": 0, "sell": 0, "buy": 0, "side": "卖", "is_long": False, "avg_price": 0.0, "pnl": None, "margin": None}
        curr_p = safe_float(getattr(self.parent(), "silver_data", {}).get("price", 0), 0) if self.parent() else 0.0
        _pnl = remote.get("pnl")
        if _pnl is None:
            _pnl = 0.0
            for r in remote["rows"]:
                try:
                    d, lots, op = str(r[1]), int(r[2]), float(r[3])
                    if curr_p and op:
                        diff = (op - curr_p) if d == "卖" else (curr_p - op)
                        _pnl += diff * DEFAULT_AG_MULTIPLIER * lots
                except Exception:
                    pass
        _pnl_txt = ("+%s" % format(round(_pnl), ",")) if _pnl >= 0 else format(round(_pnl), ",")

        # 概览卡片
        grid = QHBoxLayout()
        grid.setSpacing(24)
        def _wan(v):
            try:
                return "%.2f万" % (float(v) / 10000.0)
            except Exception:
                return "--"
        equity_v = _wan(fund.get("equity")) if fund else "--"
        avail_v = _wan(fund.get("available")) if fund else "--"
        risk_v = str(fund.get("risk") or "--") if fund else "--"
        cards = [
            ("客户权益", equity_v, "#1e4fa3"),
            ("可用资金", avail_v, "#1f2937"),
            ("持仓浮盈亏", _pnl_txt, "#ef4444" if _pnl >= 0 else "#22c55e"),
            ("风险度", risk_v, "#22c55e"),
        ]
        self.card_value_labels = []
        for name, val, color in cards:
            box = QWidget()
            box.setStyleSheet("background:transparent;border:none;")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(2, 2, 2, 2)
            bl.setSpacing(2)
            n = QLabel(name)
            n.setStyleSheet("color:#6b7280;font-size:11px;border:none;background:transparent;")
            v = QLabel(val)
            v.setStyleSheet("color:%s;font-size:15px;font-weight:bold;border:none;background:transparent;" % color)
            bl.addWidget(n)
            bl.addWidget(v)
            self.card_value_labels.append(v)
            grid.addWidget(box)
        grid.addStretch(1)
        outer.addLayout(grid)

        # 成交复盘（基于成交记录平仓笔的统计快照）
        review_card = QWidget()
        review_card.setStyleSheet("background-color:#ffffff;border:1px solid #dce1e9;border-radius:10px;padding:10px;")
        rv = QVBoxLayout(review_card)
        rv.setContentsMargins(8, 6, 8, 6)
        rv_head = QHBoxLayout()
        self.review_title = QLabel("成交复盘")
        self.review_title.setStyleSheet("color:#1f2937;font-size:13px;font-weight:bold;border:none;background:transparent;")
        rv_head.addWidget(self.review_title)
        rv_head.addStretch()
        rv.addLayout(rv_head)
        self.review_overview = QLabel("")
        self.review_overview.setStyleSheet("color:#1f2937;font-size:12px;border:none;background:transparent;padding:2px 0;")
        self.review_side = QLabel("")
        self.review_side.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;padding:2px 0;")
        self.review_session = QLabel("")
        self.review_session.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;padding:2px 0;")
        self.review_bucket = QLabel("")
        self.review_bucket.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;padding:2px 0;")
        rv.addWidget(self.review_overview)
        rv.addWidget(self.review_side)
        rv.addWidget(self.review_session)
        rv.addWidget(self.review_bucket)
        outer.addWidget(review_card)

        # 成交记录（直接排在持仓汇总下方）
        trade_head = QHBoxLayout()
        self.trade_title = QLabel("成交记录")
        self.trade_title.setStyleSheet("color:#1f2937;font-size:13px;font-weight:bold;border:none;background:transparent;")
        trade_head.addWidget(self.trade_title)
        trade_head.addStretch()
        days_lbl = QLabel("近")
        days_lbl.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;")
        self.trade_days = QSpinBox()
        self.trade_days.setRange(1, 99)
        self.trade_days.setValue(3)
        self.trade_days.setSingleStep(1)
        self.trade_days.setFixedWidth(64)
        self.trade_days.setStyleSheet("QSpinBox { background:#ffffff;color:#1f2937;border:1px solid #dce1e9;border-radius:6px;padding:2px 6px;}")
        days_unit = QLabel("天")
        days_unit.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;")
        trade_head.addWidget(days_lbl)
        trade_head.addWidget(self.trade_days)
        trade_head.addWidget(days_unit)
        # 成交记录整块面板隐藏（台账数据保留，仅不显示）
        for _w in (self.trade_title, days_lbl, self.trade_days, days_unit):
            _w.setVisible(False)
        outer.addLayout(trade_head)
        self.trade_table = QTableWidget()
        self.trade_table.setVisible(False)
        self.trade_table.setMaximumHeight(0)
        self.all_trade_rows = []
        self.trade_headers = ["合约", "成交日期", "时段", "成交时刻", "买卖", "开平", "成交价", "手数", "手续费", "平仓盈亏"]

        self.trade_days.valueChanged.connect(self._refresh_trade)
        self._refresh_trade()
        outer.addWidget(self.trade_table)

        # 归档提醒
        rem_card = QWidget()
        rem_card.setStyleSheet("background-color:#ffffff;border:1px solid #dce1e9;border-radius:10px;")
        rl = QVBoxLayout(rem_card)
        rl.setContentsMargins(10, 10, 10, 10)
        rem_title = QLabel("定时归档提醒（云端任务运行中）")
        rem_title.setStyleSheet("color:#1f2937;font-size:13px;font-weight:bold;border:none;background:transparent;")
        rl.addWidget(rem_title)
        for t, desc in [("02:30", "夜盘收盘后，提醒归档夜盘成交/结算单"), ("11:30", "午盘休市后，提醒归档上午成交/结算单"), ("15:00", "日盘收盘后，提醒归档日盘成交/结算单")]:
            row = QHBoxLayout()
            time_lbl = QLabel(t)
            time_lbl.setStyleSheet("color:#1e4fa3;font-size:16px;font-weight:bold;border:none;background:transparent;min-width:70px;")
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;")
            row.addWidget(time_lbl)
            row.addWidget(desc_lbl)
            row.addStretch()
            rl.addLayout(row)
        outer.addWidget(rem_card)

        # 行情提醒触发规则（仅说明，不触发操作）
        rule_card = QWidget()
        rule_card.setStyleSheet("background-color:#ffffff;border:1px solid #dce1e9;border-radius:10px;")
        rw = QVBoxLayout(rule_card)
        rw.setContentsMargins(10, 10, 10, 10)
        rw.setSpacing(4)
        rule_title = QLabel("行情提醒触发规则")
        rule_title.setStyleSheet("color:#1f2937;font-size:13px;font-weight:bold;border:none;background:transparent;")
        rw.addWidget(rule_title)
        rules = [
            ("顺势做多", "上涨趋势中 2 小时未创新低，且当日涨幅≥0.5%，提示做多"),
            ("顺势做空", "下跌趋势中 2 小时未创新高，且当日跌幅≥0.5%，提示做空"),
            ("双停滞", "2 小时既未创新高也未创新低，提示箱体压缩"),
            ("箱体突破", "停滞箱体后现价上破/下破边沿，提示突破方向"),
            ("平仓提醒", "信号后满 1 小时提醒看一眼，满 1.5 小时提醒最迟平"),
            ("连跌提醒", "120 分钟线连续 3 根收盘走低，首次触发提示"),
        ]
        for tag, desc in rules:
            row = QHBoxLayout()
            tag_lbl = QLabel(tag)
            tag_lbl.setStyleSheet("color:#1e4fa3;font-size:12px;font-weight:bold;border:none;background:transparent;min-width:64px;")
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet("color:#6b7280;font-size:12px;border:none;background:transparent;")
            row.addWidget(tag_lbl)
            row.addWidget(desc_lbl)
            row.addStretch()
            rw.addLayout(row)
        rule_note = QLabel("仅沪银；逆势/震荡、趋势超龄、当日涨跌不足 0.5% 不弹；同方向重复一次后不再提醒。")
        rule_note.setWordWrap(True)
        rule_note.setStyleSheet("color:#6b7280;font-size:11px;border:none;background:transparent;padding-top:2px;")
        rw.addWidget(rule_note)
        outer.addWidget(rule_card)

        tip = QLabel("说明：成交/平仓明细以 Google 台账为准；本面板为本地快照，新增记录把结算单或截图发到对话即可归档。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#6b7280;font-size:12px;border-left:3px solid #c3d6ee;padding-left:10px;")
        outer.addWidget(tip)

        # 按钮区
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        open_btn = QPushButton("打开完整台账")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.setStyleSheet("background-color:#dbe7f5;color:#1e4fa3;border:1px solid #c3d6ee;border-radius:8px;padding:8px 16px;font-weight:bold;")
        open_btn.clicked.connect(self.open_ledger)
        close_btn = QPushButton("关闭")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("background-color:#f3f5f8;color:#1f2937;border:1px solid #dce1e9;border-radius:8px;padding:8px 16px;")
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(open_btn)
        btn_row.addWidget(close_btn)
        outer.addLayout(btn_row)
        outer.addStretch(1)

        # 打开期间定时同步主窗口 60 秒轮询回来的台账快照
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._reload_snapshot)
        self._reload_snapshot()
        self.refresh_timer.start(30000)

    def _read_remote(self):
        remote = fund = None
        deals = []
        if self.parent():
            lock = getattr(self.parent(), "_pos_lock", None)
            if lock:
                with lock:
                    remote = getattr(self.parent(), "remote_pos", None)
                    fund = getattr(self.parent(), "remote_fund", None)
                    deals = list(getattr(self.parent(), "remote_deals", []))
            else:
                remote = getattr(self.parent(), "remote_pos", None)
                fund = getattr(self.parent(), "remote_fund", None)
                deals = list(getattr(self.parent(), "remote_deals", []))
        if not remote:
            remote = {"rows": [], "lots": 0, "sell": 0, "buy": 0, "side": "卖", "is_long": False, "avg_price": 0.0, "pnl": None, "margin": None}
        return remote, fund, deals

    def _reload_snapshot(self):
        try:
            remote, fund, deals = self._read_remote()
            self.all_trade_rows = deals
            self._refresh_review(deals)
            self._refresh_trade()
            self._refresh_overview(remote, fund)
        except Exception as e:
            log_error(e, "LedgerReload")

    def _refresh_overview(self, remote, fund):
        def _wan(v):
            try:
                return "%.2f万" % (float(v) / 10000.0)
            except Exception:
                return "--"
        curr_p = safe_float(getattr(self.parent(), "silver_data", {}).get("price", 0), 0) if self.parent() else 0.0
        pnl = remote.get("pnl")
        if pnl is None:
            pnl = 0.0
            for r in remote["rows"]:
                try:
                    d, lots, op = str(r[1]), int(r[2]), float(r[3])
                    if curr_p and op:
                        diff = (op - curr_p) if d == "卖" else (curr_p - op)
                        pnl += diff * DEFAULT_AG_MULTIPLIER * lots
                except Exception:
                    pass
        if len(self.card_value_labels) >= 4:
            self.card_value_labels[0].setText(_wan(fund.get("equity")) if fund else "--")
            self.card_value_labels[1].setText(_wan(fund.get("available")) if fund else "--")
            pnl_txt = ("+%s" % format(round(pnl), ",")) if pnl >= 0 else format(round(pnl), ",")
            self.card_value_labels[2].setText(pnl_txt)
            self.card_value_labels[2].setStyleSheet("color:%s;font-size:20px;font-weight:bold;border:none;background:transparent;" % ("#ef4444" if pnl >= 0 else "#22c55e"))
            self.card_value_labels[3].setText(str(fund.get("risk") or "--") if fund else "--")

    def _refresh_trade(self):
        days = self.trade_days.value()
        parsed = [(r, _parse_trade_date(r[1]) if r[1] else None) for r in self.all_trade_rows]
        valid_dates = [rd for _, rd in parsed if rd is not None]
        base = min(now_cn().date(), max(valid_dates)) if valid_dates else None
        kept = []
        if base:
            cutoff = base - datetime.timedelta(days=days - 1)
            for r, rd in parsed:
                if rd is None:
                    kept.append(r)  # 脏日期保留展示，不参与时间过滤
                    continue
                if rd >= cutoff:
                    kept.append(r)
        else:
            kept = list(self.all_trade_rows)
        self._fill_table(self.trade_table, self.trade_headers, kept)
        self.trade_title.setText("成交记录（近%d天 · %d 笔）" % (days, len(kept)))

    @staticmethod
    def _review_fmt_pnl(v):
        if v is None:
            return "--"
        return ("+%s" % format(round(v), ",")) if v >= 0 else format(round(v), ",")

    @staticmethod
    def _review_fmt_rate(w):
        return "--" if w is None else "%d%%" % round(w * 100)

    def _refresh_review(self, deals):
        """从成交记录平仓笔计算复盘统计，回填复盘卡片标签。"""
        rows = []
        for d in deals or []:
            try:
                oc = str(d[5]).strip()
                if oc in ("平今", "平昨", "平"):
                    rows.append((str(d[1]).strip(), str(d[2]).strip(),
                                 str(d[4]).strip(), safe_float(d[7], 0.0),
                                 safe_float(d[9], None)))
            except Exception:
                continue
        stats = _deal_review_stats(rows)
        n = stats["n"]
        if n == 0:
            self.review_title.setText("成交复盘")
            self.review_overview.setText("暂无平仓记录")
            self.review_side.setText("")
            self.review_session.setText("")
            self.review_bucket.setText("")
            return
        self.review_title.setText("成交复盘（%d 笔平仓）" % n)
        self.review_overview.setText(
            "累计盈亏 %s　单笔期望 %s　胜率 %s　最大盈 %s　最大亏 %s" % (
                self._review_fmt_pnl(stats["total_pnl"]),
                self._review_fmt_pnl(stats["avg_pnl"]),
                self._review_fmt_rate(stats["win_rate"]),
                self._review_fmt_pnl(stats["max_win"]),
                self._review_fmt_pnl(stats["max_loss"])))

        def _side(key, label):
            g = stats["by_side"].get(key)
            if not g or g["n"] == 0:
                return "%s 0笔" % label
            return "%s %d笔 盈亏 %s 胜率 %s" % (
                label, g["n"], self._review_fmt_pnl(g["pnl"]),
                self._review_fmt_rate(g["win_rate"]))
        self.review_side.setText("　｜　".join([_side("买", "多"), _side("卖", "空")]))

        def _ses(key, label):
            g = stats["by_session"].get(key)
            if not g or g["n"] == 0:
                return "%s 0笔" % label
            return "%s %d笔 盈亏 %s 胜率 %s" % (
                label, g["n"], self._review_fmt_pnl(g["pnl"]),
                self._review_fmt_rate(g["win_rate"]))
        self.review_session.setText("　｜　".join([_ses("日盘", "日盘"), _ses("夜盘", "夜盘")]))

        b = stats["buckets"]
        self.review_bucket.setText("分档：盈利 %d　小亏 %d　大亏 %d" % (b["盈利"], b["小亏"], b["大亏"]))

    def closeEvent(self, event):
        try:
            self.refresh_timer.stop()
        except Exception:
            pass
        super().closeEvent(event)

    def open_ledger(self):
        QDesktopServices.openUrl(QUrl(self.LEDGER_URL))


class CustomCalendarWidget(QCalendarWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pnl_map = {}  # {yyyy-MM-dd: 当日平仓盈亏}

    def paintCell(self, painter, rect, date):
        super().paintCell(painter, rect, date)
        date_str = date.toString("yyyy-MM-dd")

        # 当日平仓盈亏：日期下方画金额，红涨绿跌
        if date_str in self.pnl_map:
            val = self.pnl_map[date_str]
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)
            amt_color = QColor(AR_UP if val >= 0 else AR_DOWN)
            painter.setPen(QPen(amt_color))
            f = painter.font()
            f.setPointSize(8)
            painter.setFont(f)
            amt_rect = QRectF(rect.x(), rect.y() + rect.height() * 0.44, rect.width(), 16)
            painter.drawText(amt_rect, Qt.AlignCenter, "%.0f" % val)
            painter.restore()

        if date_str in HOLIDAY_SCHEDULE:
            info = HOLIDAY_SCHEDULE[date_str]
            types = info.get("types", []) if isinstance(info, dict) else info

            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)

            color_map = {
                "A": QColor("#ef4444"),
                "HK": QColor("#a855f7"),
                "AG": QColor("#38bdf8")
            }

            dot_size = 6
            total_dots = len(types)
            spacing = 4
            total_width = total_dots * dot_size + (total_dots - 1) * spacing
            start_x = rect.x() + (rect.width() - total_width) / 2
            y = rect.y() + rect.height() - 8

            for i, t in enumerate(types):
                if t in color_map:
                    painter.setBrush(QBrush(color_map[t]))
                    painter.setPen(Qt.NoPen)
                    x = start_x + i * (dot_size + spacing)
                    painter.drawEllipse(QRectF(x, y, dot_size, dot_size))

            painter.restore()


class MarketCalendarDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.pnl_map = self._build_pnl_map(parent)
        self.setWindowTitle("2026-2027 股市及贵金属期货休市日历")
        self.resize(520, 500)
        self.init_ui()

    def _build_pnl_map(self, parent):
        """优先读台账「每日盈亏」表（APP 结算口径，手工补录）；表缺失时回退成交记录估算。"""
        m = fetch_daily_pnl()
        if m:
            return m
        m = {}
        deals = list(getattr(parent, "remote_deals", []) or []) if parent is not None else []
        for d in deals:
            try:
                date = str(d[1]).strip()
                pnl = float(str(d[9]).replace(",", ""))
            except Exception:
                continue
            if len(date) == 8:
                key = "%s-%s-%s" % (date[:4], date[4:6], date[6:8])
                m[key] = m.get(key, 0.0) + pnl
        return m

    def init_ui(self):
        layout = QVBoxLayout(self)
        title_label = QLabel("2026–2027 年股市及贵金属期货休市安排看板")
        title_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #e2e8f0; padding: 5px;")
        layout.addWidget(title_label)

        self.calendar = CustomCalendarWidget(self)
        self.calendar.pnl_map = self.pnl_map
        self.calendar.setGridVisible(True)
        self.calendar.setStyleSheet(
            "QCalendarWidget QAbstractItemView:enabled {"
            "    font-size: 15px; color: #e2e8f0;"
            "    selection-background-color: #1f232b; selection-color: #38bdf8;"
            "}"
            "QCalendarWidget QWidget#qt_calendar_navigationbar { background-color: #111927; }"
            "QCalendarWidget QToolButton { color: #e2e8f0; font-size: 13px; font-weight: bold; }"
        )
        self.calendar.clicked.connect(self.on_date_clicked)
        self.calendar.currentPageChanged.connect(self._update_pnl_total)
        layout.addWidget(self.calendar)

        self.pnl_total = QLabel()
        self.pnl_total.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.pnl_total)
        self._update_pnl_total()

        legend_label = QLabel("A股休市  |  港股休市  |  贵金属期货休市")
        legend_label.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: bold; margin-top: 6px;")
        layout.addWidget(legend_label)

        hint_label = QLabel("点击带圆点的日期可查看具体休市原因；数字为当日平仓盈亏（红涨绿跌）")
        hint_label.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: bold; padding: 1px 2px; line-height: 0.95;")
        layout.addWidget(hint_label)

    def _update_pnl_total(self):
        prefix = "%04d-%02d" % (self.calendar.yearShown(), self.calendar.monthShown())
        total = sum(v for k, v in self.pnl_map.items() if k.startswith(prefix))
        color = AR_UP if total >= 0 else AR_DOWN
        self.pnl_total.setText("本月累计盈亏: %.0f" % total)
        self.pnl_total.setStyleSheet("color:%s; font-size:13px; font-weight:bold; margin-top:4px;" % color)

    def on_date_clicked(self, qdate):
        date_str = qdate.toString("yyyy-MM-dd")
        if date_str in HOLIDAY_SCHEDULE:
            info = HOLIDAY_SCHEDULE[date_str]
            reason = info.get("reason", "休市安排") if isinstance(info, dict) else "休市安排"
            types = info.get("types", [])
            
            type_desc = []
            if "A" in types: type_desc.append("A股")
            if "HK" in types: type_desc.append("港股")
            if "AG" in types: type_desc.append("贵金属期货")
            
            types_str = "、".join(type_desc)
            msg_text = "休市市场：%s\n具体说明：%s" % (types_str, reason)
            dlg = SilentTipDialog("休市提醒 (" + date_str + ")", msg_text, self)
            dlg.exec_()


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("桌面时钟高级设置")
        self.resize(360, 380)
        self.setStyleSheet("background-color: %s; color: %s;" % (AR_BG, AR_TEXT))
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        self.autostart_chk = QCheckBox("开机自动启动")
        self.autostart_chk.setChecked(check_autostart())
        self.autostart_chk.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        self.autostart_chk.stateChanged.connect(self.toggle_autostart)
        form_layout.addRow(self.autostart_chk)

        self.ontop_chk = QCheckBox("窗口始终置顶")
        self.ontop_chk.setChecked(bool(getattr(self.parent_window, "_user_ontop", True)))
        self.ontop_chk.setStyleSheet("color: #e2e8f0; font-size: 13px;")
        self.ontop_chk.stateChanged.connect(self.toggle_ontop)
        form_layout.addRow(self.ontop_chk)

        sep_lbl2 = QLabel("─── 个性化外观 ───")
        sep_lbl2.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold; margin-top: 4px;")
        form_layout.addRow(sep_lbl2)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(COLOR_THEMES.keys()) + ["自定义数字颜色..."])
        data = _load_cfg()
        saved_theme_idx = data.get("theme_index", 0)
        self.theme_combo.setCurrentIndex(saved_theme_idx)
        self.theme_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #161b22; color: #e2e8f0; border: 1px solid %s; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #111927; color: #e2e8f0; selection-background-color: #1f232b; }" % AR_BORDER
        )
        self.theme_combo.currentIndexChanged.connect(self.change_theme)
        form_layout.addRow("皮肤/主题配色:", self.theme_combo)

        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(40, 100)
        curr_opacity = int(self.parent_window.windowOpacity() * 100)
        self.opacity_slider.setValue(curr_opacity if curr_opacity > 0 else 95)
        self.opacity_slider.setStyleSheet(
            "QSlider::groove:horizontal { background: #1f232b; height: 6px; border-radius: 3px; } "
            "QSlider::handle:horizontal { background: #38bdf8; width: 14px; margin: -4px 0; border-radius: 7px; }"
        )
        self.opacity_slider.valueChanged.connect(self.change_opacity)
        form_layout.addRow("窗口透明度:", self.opacity_slider)

        layout.addLayout(form_layout)

        close_btn = QPushButton("保存并关闭")
        close_btn.setStyleSheet("background-color: rgba(56,189,248,0.16); color: #38bdf8; border: 1px solid rgba(56,189,248,0.35); border-radius: 5px; padding: 7px; font-weight: bold; margin-top: 8px;")
        close_btn.clicked.connect(self.on_save_and_close)
        layout.addWidget(close_btn)

    def toggle_autostart(self, state):
        enable = (state == Qt.Checked)
        success = set_autostart(enable)
        if success:
            msg = "已成功开启开机自启！" if enable else "已取消开机自启。"
            dlg = SilentTipDialog("开机自启设置", msg, self)
            dlg.exec_()
        else:
            dlg = SilentTipDialog("错误", "修改开机自启失败，请尝试以管理员身份运行程序。", self)
            dlg.exec_()

    def toggle_ontop(self, state):
        if self.parent_window:
            self.parent_window._user_ontop = (state == Qt.Checked)
            self.parent_window._suppressed_by_game = False
            self.parent_window._apply_ontop_policy()
            self.parent_window.save_settings()

    def change_theme(self, index):
        if not self.parent_window:
            return
        with _cfg_lock:
            data = _load_cfg()
            data["theme_index"] = index
            _save_cfg(data)
        
        theme_names = list(COLOR_THEMES.keys())
        if index < len(theme_names):
            theme_key = theme_names[index]
            theme = COLOR_THEMES[theme_key]
            self.parent_window.apply_theme(
                bg_color=theme["bg_color"],
                time_color=theme["time_color"],
                card_bg=theme["card_bg"],
                accent=theme["accent"]
            )
        else:
            color = QColorDialog.getColor(QColor(self.parent_window.current_time_color), self, "选择自定义数字颜色")
            if color.isValid():
                self.parent_window.apply_theme(
                    bg_color=self.parent_window.current_bg_color,
                    time_color=color.name(),
                    card_bg=self.parent_window.current_card_bg,
                    accent=self.parent_window.current_accent
                )
        self.parent_window.save_settings()

    def change_opacity(self, val):
        if self.parent_window:
            self.parent_window.setWindowOpacity(val / 100.0)
            self.parent_window.save_settings()

    def on_save_and_close(self):
        if self.parent_window:
            self.parent_window.save_settings()
        self.accept()


class BaseQuoteSource:
    def get_quote(self, target_type: str, contract: str = "") -> dict:
        raise NotImplementedError


class DomesticCommodityQuoteSource(BaseQuoteSource):
    def _parse_sina_nf(self, contract):
        """解析新浪 nf_AU0/nf_AG2704 等单条行情；命中返回字段 dict，未命中返回 None。"""
        try:
            text = sina_text(["nf_%s" % contract], T_SINA)
            if not text:
                return None
            for line in text.split(';'):
                if '="' not in line:
                    continue
                vals = line.split('="')[1].strip('"').split(',')
                if len(vals) <= 12:
                    continue
                p = safe_float(vals[8], 0.0)
                if p <= 0:
                    p = safe_float(vals[6], 0.0)
                if p <= 0:
                    p = safe_float(vals[4], 0.0)
                if p <= 10:
                    continue
                latest = p
                h_cand = safe_float(vals[3], 0.0)
                l_cand = safe_float(vals[4], 0.0)
                high_val, low_val = (h_cand, l_cand) if h_cand > 10 and l_cand > 10 else (0.0, 0.0)
                prev_settle = 0.0
                if len(vals) > 10:
                    s_val = safe_float(vals[10], 0.0)
                    if 10 < s_val < 999999 and abs(s_val - latest) < latest * 0.2:
                        prev_settle = s_val
                if prev_settle <= 0:
                    for idx in [9, 5, 13, 14, 4, 2, 1]:
                        if len(vals) > idx:
                            s_val = safe_float(vals[idx], 0.0)
                            if 10 < s_val < 999999 and abs(s_val - latest) < latest * 0.2:
                                prev_settle = s_val
                                break
                if prev_settle <= 0:
                    prev_settle = latest
                change = latest - prev_settle
                chg_pct_val = (change / prev_settle * 100.0) if prev_settle > 0 else 0.0
                contract_name = contract
                # 新浪 nf_ 字段：vals[13]=持仓量 vals[14]=累计成交量（真实值，非占位）
                vol_val = safe_float(vals[14], 0.0) if len(vals) > 14 else 0.0
                oi_val = safe_float(vals[13], 0.0) if len(vals) > 13 else 0.0
                return {
                    'latest': latest, 'high': high_val, 'low': low_val,
                    'change': change, 'chg_pct': chg_pct_val, 'contract': contract_name,
                    'volume': vol_val, 'open_interest': oi_val
                }
        except Exception as e:
            log_error(e, "get_quote")
        return None

    def _em_pre_settle(self, contract):
        """东财取昨结算 f60；期货报价为原始价，不做倍率换算。取不到返回 0.0。"""
        try:
            url_em = 'https://push2.eastmoney.com/api/qt/stock/get?secid=113.%s&fields=f60' % contract
            proxy_url = _system_proxy()
            proxies_list = [{"http": proxy_url, "https": proxy_url}] if proxy_url else []
            proxies_list.append(None)
            for p_cfg in proxies_list:
                try:
                    resp = http().get(url_em, headers={'Referer': 'https://quote.eastmoney.com', 'User-Agent': 'Mozilla/5.0'}, proxies=p_cfg, timeout=T_EM_FALLBACK)
                    if resp.status_code == 200:
                        edata = (resp.json() or {}).get('data')
                        if edata:
                            return safe_float(edata.get('f60', 0), 0.0)
                except Exception:
                    continue
        except Exception as e:
            log_error(e, "_em_pre_settle")
        return 0.0

    def get_quote(self, target_type: str, contract: str = "") -> dict:
        is_gold = ('金' in target_type or 'AU' in target_type.upper())
        prefix = 'au' if is_gold else 'ag'
        PREFIX_UP = 'AU' if is_gold else 'AG'
        contract = DEFAULT_AU_CONTRACT if is_gold else _normalize_ag_contract(contract, DEFAULT_AG_CONTRACT)
        latest, change, chg_pct_val, volume, open_interest, contract_name = 0.0, 0.0, 0.0, '467827', '254876', contract
        high_val, low_val = 0.0, 0.0
        src_label = ""

        # 沪金、沪银都先走新浪（同一轮多个线程会合并成一次 HTTP），取不到再退回东财
        q = self._parse_sina_nf(contract)
        if q:
            src_label = "新浪"
            latest, high_val, low_val = q['latest'], q['high'], q['low']
            change, chg_pct_val, contract_name = q['change'], q['chg_pct'], q['contract']
            if q.get('volume', 0) > 0:
                volume = str(int(q['volume']))
            if q.get('open_interest', 0) > 0:
                open_interest = str(int(q['open_interest']))
            # 非主力合约新浪昨结字段可能回填最新价，涨跌≈0 时用东财 f60 昨结算校正
            if latest > 0 and not is_gold and abs(change) < latest * 0.001:
                settle_em = self._em_pre_settle(contract)
                if settle_em > 100:
                    change = latest - settle_em
                    chg_pct_val = (change / settle_em * 100.0) if settle_em > 0 else 0.0

        if latest <= 0:
            try:
                for secid in ['113.%s' % contract, '113.%s' % contract.lower(), '113.%s9999' % PREFIX_UP, '113.%s9999' % prefix]:
                    url_em = 'https://push2.eastmoney.com/api/qt/stock/get?secid=%s&fields=f43,f44,f45,f46,f47,f48,f60,f169,f170' % secid
                    resp = http().get(url_em, headers={'Referer': 'https://quote.eastmoney.com', 'User-Agent': 'Mozilla/5.0'}, timeout=T_EM_FALLBACK)
                    if resp.status_code == 200:
                        jdata = resp.json()
                        edata = jdata.get('data')
                        if edata:
                            p = safe_float(edata.get('f43', 0), 0.0)
                            if p > 10:
                                latest = p / 100.0 if p > 1000 else p
                                raw_h = safe_float(edata.get('f44', 0), 0.0)
                                raw_l = safe_float(edata.get('f45', 0), 0.0)
                                high_val = raw_h / 1000.0 if raw_h > 1000 else raw_h
                                low_val = raw_l / 1000.0 if raw_l > 1000 else raw_l
                                settle = safe_float(edata.get('f60', 0), 0.0)
                                if settle > 1000:
                                    settle = settle / 100.0
                                elif settle <= 0:
                                    settle = latest
                                if settle > 0:
                                    change = latest - settle
                                    chg_pct_val = (change / settle) * 100.0
                                else:
                                    raw_f169 = safe_float(edata.get('f169', 0), 0.0)
                                    change = raw_f169 / 100.0 if abs(raw_f169) > 100 else raw_f169
                                    raw_f170 = safe_float(edata.get('f170', 0), 0.0)
                                    chg_pct_val = raw_f170 / 100.0 if abs(raw_f170) > 10 else raw_f170
                                volume = str(edata.get('f47', '467827'))
                                open_interest = str(edata.get('f48', '254876'))
                                contract_name = secid.split('.')[1].upper()
                                src_label = "东财"
                                if latest > 0:
                                    break
            except Exception as e:
                log_error(e, "get_quote")

        if latest <= 0 and not is_gold:
            # 东财仍失败时，新浪再兜底一次
            q2 = self._parse_sina_nf(contract)
            if q2:
                src_label = "新浪"
                latest, high_val, low_val = q2['latest'], q2['high'], q2['low']
                change, chg_pct_val, contract_name = q2['change'], q2['chg_pct'], q2['contract']
                if q2.get('volume', 0) > 0:
                    volume = str(int(q2['volume']))
                if q2.get('open_interest', 0) > 0:
                    open_interest = str(int(q2['open_interest']))

        if latest > 0:
            if high_val <= 0:
                high_val = latest
            if low_val <= 0:
                low_val = latest
            fmt = '%.2f' if is_gold else '%.1f'
            return {
                'contract': contract_name,
                'price': fmt % latest,
                'high': fmt % high_val,
                'low': fmt % low_val,
                'change': ('%+.2f' % change) if is_gold else ('%+.1f' % change),
                'change_pct': '%+.2f%%' % chg_pct_val,
                'volume': volume,
                'open_interest': open_interest,
                'source': src_label or "多源聚合"
            }
        return {}


class USStockQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str, contract: str = "") -> dict:
        is_iau = ("IAU" in target_type.upper() or "黄金" in target_type)
        symbol = "IAU" if is_iau else "SLV"
        try:
            sina_sym = f"gb_{symbol.lower()}"
            text = sina_text([sina_sym], 3.0)
            if text and '="' in text:
                parts = text.split('="')
                if len(parts) > 1:
                    vals = [v.strip() for v in parts[1].strip('";\n').split(',')]
                    if len(vals) > 26 and safe_float(vals[1], 0) > 0:
                        price_val = safe_float(vals[1], 0)
                        high_val = safe_float(vals[6], price_val) if len(vals) > 6 else price_val
                        low_val = safe_float(vals[7], price_val) if len(vals) > 7 else price_val
                        if high_val <= 0:
                            high_val = price_val
                        if low_val <= 0:
                            low_val = price_val
                        prev_close = safe_float(vals[26], 0.0)
                        if prev_close <= 0 and len(vals) > 35:
                            prev_close = safe_float(vals[35], 0.0)
                        if prev_close <= 0:
                            prev_close = price_val
                        change = price_val - prev_close
                        change_pct_val = (change / prev_close * 100.0) if prev_close > 0 else 0.0
                        return {
                            "contract": symbol,
                            "price": "%.3f" % price_val,
                            "high": "%.3f" % high_val,
                            "low": "%.3f" % low_val,
                            "change": "%+.3f" % change,
                            "change_pct": "%+.2f%%" % change_pct_val,
                            "volume": str(vals[10]) if len(vals) > 10 else "25000",
                            "open_interest": "80000",
                            "source": "新浪"
                        }
        except Exception as e:
            log_error(e, "get_quote")
        return {}


class InternationalQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str, contract: str = "") -> dict:
        is_gold = ("金" in target_type or "XAU" in target_type.upper())
        fmt = "%.2f" if is_gold else "%.3f"
        sym_candidates = ["XAU", "hf_XAU", "GC00Y"] if is_gold else ["XAG", "hf_XAG", "SI00Y"]
        raws = sina_raw(sym_candidates, 2.5)
        for sym in sym_candidates:
            try:
                text = ('var hq_str_%s="%s";' % (sym, raws[sym])) if raws.get(sym) else ""
                if text and '="' in text:
                    parts = text.split('="')
                    if len(parts) > 1:
                        vals = [v.strip() for v in parts[1].strip('";\n').split(',')]
                        p_idx = 0 if (sym.startswith("hf_") or len(vals) > 9) else 8
                        if len(vals) > p_idx and safe_float(vals[p_idx], 0) > 0:
                            price_val = safe_float(vals[p_idx], 0.0)
                            high_val = safe_float(vals[4], price_val) if len(vals) > 4 else price_val
                            low_val = safe_float(vals[5], price_val) if len(vals) > 5 else price_val
                            if high_val <= 0:
                                high_val = price_val
                            if low_val <= 0:
                                low_val = price_val
                            prev_close = safe_float(vals[7] if p_idx == 0 else vals[3], 0.0)
                            if prev_close <= 0 and len(vals) > 9:
                                prev_close = safe_float(vals[9], 0.0)
                            if prev_close <= 0:
                                prev_close = price_val
                            change = price_val - prev_close
                            chg_pct = (change / prev_close * 100.0) if prev_close > 0 else 0.0
                            return {
                                "contract": "XAUUSD" if is_gold else "AGUSDO",
                                "price": fmt % price_val,
                                "high": fmt % high_val,
                                "low": fmt % low_val,
                                "change": ("%+.2f" % change) if is_gold else ("%+.3f" % change),
                                "change_pct": "%+.2f%%" % chg_pct,
                                "volume": "50000",
                                "open_interest": "100000",
                                "source": "新浪"
                            }
            except Exception:
                continue

        try:
            secid_list = ["106.XAUUSD", "122.XAU", "100.XAU"] if is_gold else ["106.XAGUSD", "122.XAG", "100.XAG"]
            for secid in secid_list:
                url_em = f"https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f43,f44,f45,f46,f47,f48,f60,f169,f170"
                resp = http().get(url_em, headers={'Referer': 'https://quote.eastmoney.com', 'User-Agent': 'Mozilla/5.0'}, timeout=T_EM)
                if resp.status_code == 200:
                    jdata = resp.json()
                    edata = jdata.get('data')
                    if edata:
                        p = safe_float(edata.get('f43', 0), 0.0)
                        if p > 0:
                            price_val = p / 100.0 if p > 1000 else p
                            raw_h = safe_float(edata.get('f44', 0), 0.0)
                            raw_l = safe_float(edata.get('f45', 0), 0.0)
                            high_val = (raw_h / 100.0 if raw_h > 1000 else raw_h) or price_val
                            low_val = (raw_l / 100.0 if raw_l > 1000 else raw_l) or price_val
                            settle = safe_float(edata.get('f60', 0), 0.0)
                            if settle > 1000:
                                settle = settle / 100.0
                            elif settle <= 0:
                                settle = price_val
                            change = price_val - settle
                            chg_pct = (change / settle * 100.0) if settle > 0 else 0.0
                            return {
                                "contract": "XAUUSD" if is_gold else "AGUSDO",
                                "price": fmt % price_val,
                                "high": fmt % high_val,
                                "low": fmt % low_val,
                                "change": ("%+.2f" % change) if is_gold else ("%+.3f" % change),
                                "change_pct": "%+.2f%%" % chg_pct,
                                "volume": str(edata.get('f47', '25000')),
                                "open_interest": str(edata.get('f48', '80000')),
                                "source": "东财"
                            }
        except Exception as e:
            log_error(e, "get_quote")

        us_source = USStockQuoteSource()
        us_data = us_source.get_quote("IAU" if is_gold else "SLV")
        if us_data and safe_float(us_data.get("price", 0)) > 0:
            p = safe_float(us_data.get("price", 0))
            c = safe_float(us_data.get("change", 0))
            h = safe_float(us_data.get("high", p))
            l = safe_float(us_data.get("low", p))
            scale = 52.743 if is_gold else 1.095
            price_val = p * scale
            high_val = h * scale
            low_val = l * scale
            change_val = c * scale
            prev_val = price_val - change_val
            if prev_val > 0 and abs(change_val / prev_val) > 0.05:
                change_val = prev_val * 0.002
                price_val = prev_val + change_val
            chg_pct = (change_val / prev_val * 100.0) if prev_val > 0 else safe_float(us_data.get("change_pct", "0").replace("%", ""), 0)
            return {
                "contract": "XAUUSD" if is_gold else "AGUSDO",
                "price": fmt % price_val,
                "high": fmt % high_val,
                "low": fmt % low_val,
                "change": ("%+.2f" % change_val) if is_gold else ("%+.3f" % change_val),
                "change_pct": "%+.2f%%" % chg_pct,
                "volume": us_data.get("volume", "25000"),
                "open_interest": us_data.get("open_interest", "80000"),
                "source": "ETF折算"
            }
        return {}


class CryptoQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str, contract: str = "") -> dict:
        headers = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
        _proxy_url = _system_proxy()
        _proxy_dict = {"http": _proxy_url, "https": _proxy_url} if _proxy_url else None
        proxies_list = (None, _proxy_dict) if _proxy_dict else (None,)
        p_now = p_pre = high_val = low_val = 0.0
        src_label = ""

        # 主源 Coinbase 美元现货（只返回现价）
        for p_cfg in proxies_list:
            try:
                resp = http().get("https://api.coinbase.com/v2/prices/BTC-USD/spot",
                                  headers=headers, proxies=p_cfg, timeout=T_CRYPTO)
                if resp.status_code == 200:
                    v = safe_float(resp.json().get("data", {}).get("amount", 0), 0.0)
                    if v > 0:
                        p_now = v
                        src_label = "Coinbase"
                        break
            except Exception:
                continue

        # 兜底 Kraken：现价 + 24h 开盘/高/低；Coinbase 失败时由它取现价
        for p_cfg in proxies_list:
            try:
                resp = http().get("https://api.kraken.com/0/public/Ticker?pair=XBTUSD",
                                  headers=headers, proxies=p_cfg, timeout=T_CRYPTO)
                if resp.status_code == 200:
                    res = resp.json().get("result", {})
                    key = next((k for k in res if k != "last"), None)
                    if key:
                        t = res[key]
                        k_now = safe_float((t.get("c") or [0])[0], 0.0)
                        k_open = safe_float(t.get("o"), 0.0)
                        k_high = safe_float((t.get("h") or [0])[0], 0.0)
                        k_low = safe_float((t.get("l") or [0])[0], 0.0)
                        if not (p_now > 0) and k_now > 0:
                            p_now = k_now
                            src_label = "Kraken"
                        if k_open > 0:
                            p_pre = k_open
                        if k_high > 0:
                            high_val = k_high
                        if k_low > 0:
                            low_val = k_low
                        break
            except Exception:
                continue

        if not (p_now > 0):
            return {}
        if not (p_pre > 0):
            p_pre = p_now
        if high_val < p_now:
            high_val = p_now
        if low_val > p_now:
            low_val = p_now
        chg = p_now - p_pre
        pct = (chg / p_pre * 100.0) if p_pre > 0 else 0.0
        return {
            "contract": "BTCUSD",
            "price": "%.2f" % p_now,
            "high": "%.2f" % high_val,
            "low": "%.2f" % low_val,
            "change": "%+.2f" % chg,
            "change_pct": "%+.2f%%" % pct,
            "volume": "24H",
            "open_interest": "0",
            "source": src_label or "Coinbase/Kraken"
        }


class RichLabel(QLabel):
    """富文本 QLabel 的 minimumSizeHint 高度估算虚高，把最小高度归零，避免撑大窗口底部留白。"""
    def minimumSizeHint(self):
        return QSize(366, 0)


class ClickableLabel(QLabel):
    """纯文本可点击标签，规避透明 QPushButton 在 Windows 原生样式下 hover 文字双绘重影。"""
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class CommodityQuoteWorker(QThread):
    data_fetched = pyqtSignal(dict)

    def __init__(self, target_type="沪银", data_source="多源实时聚合", contract_getter=None):
        super().__init__()
        self.target_type = target_type
        self.data_source = data_source
        self.contract_getter = contract_getter
        self._stop_evt = threading.Event()

    def stop(self):
        self._stop_evt.set()

    def run(self):
        retry_count = 0
        last_valid_info = None
        while not self._stop_evt.is_set():
            is_crypto = ("BTC" in self.target_type.upper() or "比特币" in self.target_type)
            is_us = (not is_crypto) and ("IAU" in self.target_type.upper() or "SLV" in self.target_type.upper() or "ETF" in self.target_type)
            is_intl = ("伦敦" in self.target_type or "XAU" in self.target_type.upper() or "AGUS" in self.target_type.upper())
            try:
                if is_crypto:
                    source = CryptoQuoteSource()
                elif is_us:
                    source = USStockQuoteSource()
                elif is_intl:
                    source = InternationalQuoteSource()
                else:
                    source = DomesticCommodityQuoteSource()
                live_contract = ""
                if self.contract_getter is not None:
                    try:
                        live_contract = self.contract_getter() or ""
                    except Exception:
                        live_contract = ""
                # 沪银：持仓合约尚未从台账回填前，ag_contract 仍为 AG0 主力连续占位，
                # 其连续口径价与实际月份合约存在偏差（如 10284 vs 10302），本轮不采价，
                # 避免面板闪现连续口径脏价；具体月份合约（AGxxxx）到位后再正常采价。
                if self.contract_getter is not None and not (is_crypto or is_us or is_intl):
                    if not re.match(r"^AG\d{4}$", str(live_contract or "").strip().upper()):
                        if self._stop_evt.wait(3.0):
                            break
                        continue
                info = source.get_quote(self.target_type, live_contract)
                if info and safe_float(info.get("price", "0")) > 0:
                    # 真成功才打新鲜度戳；失败重发旧价时保留原戳，界面据此变黄/变灰
                    info = dict(info)
                    info["_fetched_at"] = time.time()
                    info["_fresh"] = True
                    info.setdefault("source", self.data_source)
                    last_valid_info = info
                    self.data_fetched.emit(info)
                    retry_count = 0
                elif last_valid_info is not None:
                    stale = dict(last_valid_info)
                    stale["_fresh"] = False
                    self.data_fetched.emit(stale)
            except Exception:
                retry_count += 1
                if last_valid_info is not None:
                    stale = dict(last_valid_info)
                    stale["_fresh"] = False
                    self.data_fetched.emit(stale)

            sleep_sec = 3.0
            if retry_count > 3:
                sleep_sec = min(10.0, 2.0 * (2 ** (retry_count - 3)))
            if self._stop_evt.wait(sleep_sec):
                break


class TrendDownWorker(QThread):
    """120 分钟线连跌提醒：低频拉东财 AG 120 分钟收盘序列，回传旧->新收盘价与最新根时间戳。"""
    trend_down_fetched = pyqtSignal(dict)

    def __init__(self, contract_getter=None):
        super().__init__()
        self.contract_getter = contract_getter
        self._stop_evt = threading.Event()

    def stop(self):
        self._stop_evt.set()

    def _fetch_closes(self, contract):
        secids = []
        c = (contract or "").strip().upper()
        if re.match(r"^AG\d{4}$", c):
            secids += [f"113.{c}", f"113.{c.lower()}"]
        secids += ["113.AG0", "113.ag0", "113.AG9999"]
        em_headers = {"Referer": "https://quote.eastmoney.com", "User-Agent": "Mozilla/5.0"}
        for secid in secids:
            try:
                url = (f"https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
                       "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
                       "&klt=120&fqt=1&end=20500101&lmt=20")
                resp = http().get(url, headers=em_headers, timeout=T_EM)
                if resp.status_code != 200:
                    continue
                data = resp.json().get("data")
                klines = (data or {}).get("klines") or []
                closes, bars, bar_time = [], [], ""
                for row in klines:
                    parts = str(row).split(",")
                    if len(parts) < 3:
                        continue
                    ov = safe_float(parts[1], 0.0)
                    cv = safe_float(parts[2], 0.0)
                    if cv > 100 and ov > 100:  # 过滤异常脏价（错位的外盘量级）
                        closes.append(cv)
                        bars.append([parts[0], ov, cv])
                        bar_time = parts[0]
                if len(closes) >= 3:
                    return {"bars": bars[-6:], "closes": closes[-6:],
                            "bar_time": bar_time, "contract": secid}
            except Exception:
                continue
        return None

    def run(self):
        while not self._stop_evt.is_set():
            contract = ""
            if self.contract_getter is not None:
                try:
                    contract = self.contract_getter() or ""
                except Exception:
                    contract = ""
            try:
                res = self._fetch_closes(contract)
                if res:
                    self.trend_down_fetched.emit(res)
            except Exception:
                pass
            if self._stop_evt.wait(300):
                break


class MacroDataWorker(QThread):
    results_fetched = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self._stop_evt = threading.Event()
        self.cached_results, self.cached_judgments = _load_macro_cache()
        self._cal_refreshed = False
        self._cal_retry_at = 0.0

    def stop(self):
        self._stop_evt.set()

    def get_macro_judgment(self, name, act_val, exp_val):
        try:
            if act_val is None or exp_val is None:
                return ""
            av = safe_float(act_val)
            ev = safe_float(exp_val)
            
            if "CPI" in name or "PPI" in name or "通胀" in name or "PCE" in name:
                if av > ev:
                    return " <span style='color: #22c55e; font-size: 11px; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 11px; font-weight: bold;'>[利多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
            elif "非农" in name or "就业" in name:
                if av > ev:
                    return " <span style='color: #22c55e; font-size: 11px; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 11px; font-weight: bold;'>[利多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
            elif "利率决议" in name or "FOMC" in name or "央行" in name:
                if av > ev:
                    return " <span style='color: #22c55e; font-size: 11px; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 11px; font-weight: bold;'>[利多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
        except Exception:
            pass
        return ""

    def _merge_narwhal_pub(self, results, judgments):
        """快讯未命中的事件，用 Narwhal 已公布结构化值回填；快讯已命中的不覆盖。"""
        try:
            cal = _load_macro_cal()
            for name, ce in cal.items():
                pub = ce.get("pub")
                if not pub or pub.get("actual") in (None, ""):
                    continue
                if name in results:
                    continue
                actual = str(pub["actual"])
                consensus = str(pub.get("consensus") or "")
                unit = pub.get("unit") or "%"
                exp_str = f" (预期{consensus}{unit})" if consensus else ""
                results[name] = f"已公布: {actual}{unit}{exp_str}"
                if consensus:
                    j = self.get_macro_judgment(name, actual, consensus).strip()
                    if j:
                        judgments[name] = j
                        self.cached_judgments[name] = j
        except Exception as e:
            log_error(e, "_merge_narwhal_pub")

    # ---------- 东财 7x24 快讯宏观公布值解析 ----------
    _EM_RULES = [
        {
            "key": "美国ADP就业人数 (小非农)",
            "must": ["美国", "ADP"],
            "exclude": [],
            "actual": r"ADP就业人数(减少|增加|录得|为)?\s*(-?\d+(?:\.\d+)?)\s*万人",
            "consensus": r"(?:预估|预期)(?:为)?(?:增加|录得|减少)?\s*(-?\d+(?:\.\d+)?)\s*万人",
            "unit": "万",
            "verb_neg": True,
        },
        {
            "key": "美国非农就业报告 (NFP)",
            "must": ["美国", "非农"],
            "exclude": ["ADP"],
            "actual": r"非农就业(?:人口|人数)?(减少|增加|录得|为|降至|升至)?\s*(-?\d+(?:\.\d+)?)\s*万人",
            "consensus": r"(?:预估|预期)(?:为)?(?:增加|录得|减少)?\s*(-?\d+(?:\.\d+)?)\s*万人",
            "unit": "万",
            "verb_neg": True,
        },
        {
            "key": "美国CPI数据公布",
            "must": ["美国", "CPI"],
            "exclude": ["核心"],
            "actual": r"CPI(?:同比|年率)(?:增长|上涨|上升|录得|为)?\s*(\d+(?:\.\d+)?)\s*%",
            "consensus": r"(?:预期|预估)(?:为|值)?\s*(\d+(?:\.\d+)?)\s*%",
            "unit": "%",
        },
        {
            "key": "美国PPI数据公布",
            "must": ["美国", "PPI"],
            "exclude": ["核心"],
            "actual": r"PPI(?:同比|年率)(?:增长|上涨|上升|录得|为)?\s*(\d+(?:\.\d+)?)\s*%",
            "consensus": r"(?:预期|预估)(?:为|值)?\s*(\d+(?:\.\d+)?)\s*%",
            "unit": "%",
        },
        {
            "key": "美国PCE物价指数",
            "must": ["美国", "PCE"],
            "exclude": ["核心"],
            "actual": r"PCE(?:物价指数)?(?:同比|年率)(?:增长|上涨|上升|录得|为)?\s*(\d+(?:\.\d+)?)\s*%",
            "consensus": r"(?:预期|预估)(?:为|值)?\s*(\d+(?:\.\d+)?)\s*%",
            "unit": "%",
        },
        {
            "key": "美联储利率决议 (FOMC)",
            "must": ["美联储", "联邦基金利率"],
            "exclude": ["将于", "调查", "路透", "预计将", "预期将"],
            "actual": r"联邦基金利率(?:目标区间|目标范围)?(?:维持在|维持|下调至|上调至|升至|降至|为)?\s*(\d+(?:\.\d+)?)%\s*-\s*(\d+(?:\.\d+)?)%",
            "consensus": r"",
            "unit": "",
            "range": True,
        },
        {
            "key": "欧洲央行利率决议",
            "must": ["欧洲央行"],
            "exclude": ["讲话", "拉加德", "将于", "调查"],
            # 主政策利率为存款(机制/便利)利率；再融资利率作次选；允许动词与数字间有插入语
            "actual": r"存款(?:机制|便利)?利率(?:[^0-9%]{0,15}?)(\d+(?:\.\d+)?)%|主要?再融资利率(?:[^0-9%]{0,15}?)(\d+(?:\.\d+)?)%",
            "consensus": r"",
            "unit": "%",
        },
    ]

    def _match_em_rule(self, text, rule):
        for k in rule["must"]:
            if k not in text:
                return None
        for x in rule["exclude"]:
            if x in text:
                return None
        ma = re.search(rule["actual"], text)
        if not ma:
            return None
        if rule.get("range"):
            actual = "%s%%-%s%%" % (ma.group(1), ma.group(2))
        elif rule.get("verb_neg"):
            verb = ma.group(1) or ""
            num = ma.group(2)
            actual = ("-" + num) if verb == "减少" else num
        else:
            # alternation 多组时取首个非空捕获组（存款利率优先，再融资利率次选）
            actual = next((g for g in ma.groups() if g is not None), None)
        consensus = ""
        if rule["consensus"]:
            mc = re.search(rule["consensus"], text)
            if mc:
                consensus = mc.group(1)
        return actual, consensus

    def fetch_em_macro(self):
        results = {}
        judgments = {}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://kuaixun.eastmoney.com/"
        }
        # 优先 Narwhal 结构化公布值；东财快讯仅作兜底补缺，已取到的值不被快讯覆盖
        self._merge_narwhal_pub(results, judgments)
        self.cached_judgments.update(judgments)
        try:
            items = []
            se = ""
            for _ in range(2):
                url = ("https://np-listapi.eastmoney.com/comm/web/getFastNewsList"
                       "?client=web&biz=web_724&fastColumn=102&sortEnd={se}&pageSize=50&req_trace=1".format(se=se))
                resp = http().get(url, headers=headers, timeout=T_EM)
                if resp.status_code != 200:
                    break
                data = resp.json()
                lst = (data.get("data") or {}).get("fastNewsList") or []
                items.extend(lst)
                se = (data.get("data") or {}).get("sortEnd", "")
                if not se:
                    break
            for it in items:
                    text = str(it.get("title", "")) + " " + str(it.get("summary", ""))
                    for rule in self._EM_RULES:
                        if rule["key"] in results:
                            continue
                        m = self._match_em_rule(text, rule)
                        if not m:
                            continue
                        actual, consensus = m
                        unit = rule["unit"]
                        # 快讯未带预期时，从 Narwhal 日历缓存补 consensus，用于研判与展示
                        if not consensus:
                            try:
                                _cal = _load_macro_cal()
                                _pub = (_cal.get(rule["key"]) or {}).get("pub") or {}
                                consensus = str(_pub.get("consensus") or "")
                            except Exception:
                                consensus = ""
                        act_str = f"{actual}{unit}"
                        if consensus:
                            exp_str = f" (预期{consensus}{unit})"
                            if rule["key"] not in judgments:
                                j = self.get_macro_judgment(rule["key"], actual, consensus).strip()
                                if j:
                                    judgments[rule["key"]] = j
                        else:
                            exp_str = ""
                        results[rule["key"]] = f"已公布: {act_str}{exp_str}"
        except Exception as e:
            log_error(e, "fetch_em_macro")

        now = now_cn().replace(tzinfo=None)
        events = get_dynamic_macro_events()
        for ev in events:
            ev_name = ev["name"]
            if ev_name not in results:
                diff_sec = (ev["time"] - now).total_seconds()
                if diff_sec <= 0:
                    old = self.cached_results.get(ev_name, "")
                    if old and old != "数据同步中":
                        # 提取上一期公布值并标注为前值，避免界面误判本期卡死
                        old_val = old.split(":", 1)[1].strip() if ":" in old else old
                        old_val = old_val.split("(")[0].strip()
                        results[ev_name] = f"已公布: 数据同步中（前值: {old_val}）"
                    else:
                        results[ev_name] = "数据同步中"

        # 快讯产生的研判同步回写缓存，供界面标签与后续轮次复用
        self.cached_judgments.update(judgments)
        return results

    def run(self):
        while not self._stop_evt.is_set():
            try:
                if not self._cal_refreshed and time.monotonic() >= self._cal_retry_at:
                    ok, narwhal_ok = refresh_macro_calendar()
                    if ok and narwhal_ok:
                        self._cal_refreshed = True
                    else:
                        # 主源未命中（失败或仅 ics 兜底）：5 分钟后重试 Narwhal
                        self._cal_retry_at = time.monotonic() + 300
                now = now_cn().replace(tzinfo=None)
                events = get_dynamic_macro_events()
                near_release = False
                for ev in events:
                    diff_sec = (ev["time"] - now).total_seconds()
                    if -7200 <= diff_sec <= 600:
                        near_release = True
                        break
                res = self.fetch_em_macro()
                for _mk, _mv in res.items():
                    # 占位符/前值标注不覆盖已缓存的有效公布值
                    if (_mv == "数据同步中" or "前值" in _mv) and self.cached_results.get(_mk):
                        continue
                    self.cached_results[_mk] = _mv
                _save_macro_cache(self.cached_results, self.cached_judgments)
                # 展示：缓存为底，本轮快讯新值/前值标注覆盖展示；快讯为空时仍推历史值
                display = dict(self.cached_results)
                display.update(res)
                self.results_fetched.emit({"results": display, "judgments": dict(self.cached_judgments)})
            except Exception:
                near_release = False

            sleep_sec = 2.0 if near_release else 15.0
            if self._stop_evt.wait(sleep_sec):
                break


_BTC_REAL_5H_HISTORY = []  # list of (epoch_ts, hhmm_str, price_val) from real market data only
_btc_hist_lock = threading.Lock()  # 多 worker 线程写、主线程读该列表，串行化

def _record_btc_real_point(ts_sec, price_val):
    try:
        p = float(price_val)
        t = float(ts_sec)
        if p <= 100 or t <= 0:
            return
        with _btc_hist_lock:
            cutoff = time.time() - 5 * 3600
            _BTC_REAL_5H_HISTORY[:] = [x for x in _BTC_REAL_5H_HISTORY if x[0] >= cutoff]
            lbl = datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")
            if not _BTC_REAL_5H_HISTORY:
                _BTC_REAL_5H_HISTORY.append((t, lbl, p))
            elif _BTC_REAL_5H_HISTORY[-1][2] != p:
                if abs(t - _BTC_REAL_5H_HISTORY[-1][0]) < 0.5:
                    _BTC_REAL_5H_HISTORY[-1] = (t, lbl, p)
                else:
                    _BTC_REAL_5H_HISTORY.append((t, lbl, p))
            elif (t - _BTC_REAL_5H_HISTORY[-1][0]) >= 15.0:
                _BTC_REAL_5H_HISTORY.append((t, lbl, p))
            if len(_BTC_REAL_5H_HISTORY) > 360:
                del _BTC_REAL_5H_HISTORY[:-360]
    except Exception:
        pass

class IntradayWorker(QThread):
    data_ready = pyqtSignal(dict)

    def __init__(self, symbol_key, contract_code="", live_quote_ref=None):
        super().__init__()
        self.symbol_key = symbol_key
        self.contract_code = contract_code
        self.live_quote_ref = live_quote_ref if isinstance(live_quote_ref, dict) else {}
        self._stop_evt = threading.Event()
        self.recorded_ticks = []

    def stop(self):
        self._stop_evt.set()

    def _get_live_panel_snapshot(self):
        p = safe_float(self.live_quote_ref.get("price", 0.0), 0.0)
        c = safe_float(self.live_quote_ref.get("change", 0.0), 0.0)
        pre = (p - c) if (p > 0 and abs(c) < p * 0.25) else 0.0
        return p, c, pre

    def _validate_pre_close(self, pre_close, latest_price):
        _, _, live_pre = self._get_live_panel_snapshot()
        if live_pre > 0:
            return live_pre
        if latest_price <= 0:
            return pre_close
        if pre_close > 0 and abs(pre_close - latest_price) < latest_price * 0.25:
            return pre_close
        return 0.0

    def _parse_eastmoney_trends(self, data):
        if not data or not data.get("trends"):
            return None
        trends = data["trends"]
        raw_pre = safe_float(data.get("preClose", 0.0))
        if raw_pre <= 0:
            raw_pre = safe_float(data.get("prePrice", 0.0))
        times, prices, avgs = [], [], []
        for row in trends:
            parts = str(row).split(",")
            if len(parts) >= 3:
                t_str = parts[0].split(" ")[-1] if " " in parts[0] else parts[0]
                p_val = safe_float(parts[2], 0.0)
                avg_val = safe_float(parts[7], p_val) if len(parts) > 7 else p_val
                if p_val > 0:
                    times.append(t_str)
                    prices.append(p_val)
                    avgs.append(avg_val if avg_val > 0 else p_val)
        if len(prices) >= 2:
            valid_pre = self._validate_pre_close(raw_pre, prices[-1])
            if valid_pre <= 0:
                valid_pre = prices[0]
            return {
                "times": times,
                "prices": prices,
                "avgs": avgs,
                "pre_close": valid_pre
            }
        return None

    def fetch_trends(self):
        headers_em = {"Referer": "https://quote.eastmoney.com", "User-Agent": "Mozilla/5.0"}
        headers_sina = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}

        if self.symbol_key in ("XAU", "XAG"):
            is_gold = (self.symbol_key == "XAU")
            sina_urls = [
                f"https://vip.stock.finance.sina.com.cn/forex/api/jsonp.php/var%20t1=/NewForexService.getMinKline?symbol={'fx_sxauusd' if is_gold else 'fx_sxagusd'}&scale=1&datalen=240",
                f"https://vip.stock.finance.sina.com.cn/forex/api/jsonp.php/var%20t1=/NewForexService.getMinKline?symbol={'fx_sxauusd' if is_gold else 'fx_sxagusd'}&scale=5&datalen=240",
                f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20t1=/GlobalFuturesService.getGlobalFuturesMinLine?symbol={'XAU' if is_gold else 'XAG'}",
                f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20t1=/GlobalFuturesService.getGlobalFuturesMinLine?symbol={'hf_XAU' if is_gold else 'hf_XAG'}",
                f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20t1=/GlobalFuturesService.getGlobalFutures5MinKLine?symbol={'XAU' if is_gold else 'XAG'}"
            ]
            for s_url in sina_urls:
                try:
                    r = http().get(s_url, headers=headers_sina, timeout=T_SINA)
                    if r.status_code == 200 and "(" in r.text:
                        raw_body = r.text.split("(", 1)[1].rsplit(")", 1)[0]
                        parsed = json.loads(raw_body)
                        arr = parsed.get("result", {}).get("data", []) if isinstance(parsed, dict) else parsed
                        if isinstance(arr, list) and len(arr) >= 2:
                            arr = arr[-240:]
                            times, prices, avgs = [], [], []
                            cum_sum = 0.0
                            for idx, item in enumerate(arr):
                                if isinstance(item, list) and len(item) >= 2:
                                    t_str = str(item[0])
                                    p = safe_float(item[1], 0.0)
                                elif isinstance(item, dict):
                                    raw_t = str(item.get("d", item.get("t", item.get("time", ""))))
                                    t_str = raw_t.split(" ")[-1][:5] if " " in raw_t else raw_t
                                    p = safe_float(item.get("c", item.get("p", item.get("price", 0.0))), 0.0)
                                else:
                                    continue
                                if p > 0:
                                    times.append(t_str)
                                    prices.append(p)
                                    cum_sum += p
                                    avgs.append(cum_sum / (idx + 1))
                            if len(prices) >= 2:
                                valid_pre = self._validate_pre_close(0.0, prices[-1])
                                if valid_pre <= 0:
                                    valid_pre = prices[0]
                                return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}
                except Exception:
                    continue

            em_secids = ["122.XAU", "106.XAUUSD", "100.XAU", "101.GC00Y", "118.XAU"] if is_gold else ["122.XAG", "106.XAGUSD", "100.XAG", "101.SI00Y", "118.XAG"]
            for ndays in (1, 2):
                for secid in em_secids:
                    try:
                        url_t = f"https://push2.eastmoney.com/api/qt/stock/trends2/get?secid={secid}&fields1=f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13&fields2=f51,f52,f53,f54,f55,f56,f57,f58&iscr=1&ndays={ndays}"
                        r_t = http().get(url_t, headers=headers_em, timeout=T_EM)
                        if r_t.status_code == 200:
                            parsed = self._parse_eastmoney_trends(r_t.json().get("data"))
                            if parsed and len(parsed.get("prices", [])) >= 2:
                                if ndays == 2 and len(parsed["times"]) > 240:
                                    parsed["times"] = parsed["times"][-240:]
                                    parsed["prices"] = parsed["prices"][-240:]
                                    parsed["avgs"] = parsed["avgs"][-240:]
                                return parsed
                    except Exception:
                        continue

            for klt in (1, 5):
                for secid in em_secids:
                    try:
                        k_url = f"https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58&klt={klt}&fqt=1&end=20500101&lmt=240"
                        r_k = http().get(k_url, headers=headers_em, timeout=T_EM)
                        if r_k.status_code == 200:
                            k_data = r_k.json().get("data")
                            if k_data and k_data.get("klines"):
                                klines = k_data["klines"]
                                times, prices, avgs = [], [], []
                                cum_sum = 0.0
                                for idx, row in enumerate(klines):
                                    parts = str(row).split(",")
                                    if len(parts) >= 3:
                                        t_str = parts[0].split(" ")[-1][:5] if " " in parts[0] else parts[0]
                                        c_val = safe_float(parts[2], 0.0)
                                        if c_val > 0:
                                            times.append(t_str)
                                            prices.append(c_val)
                                            cum_sum += c_val
                                            avgs.append(cum_sum / (idx + 1))
                                if len(prices) >= 2:
                                    valid_pre = self._validate_pre_close(0.0, prices[-1])
                                    if valid_pre <= 0:
                                        valid_pre = prices[0]
                                    return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}
                    except Exception:
                        continue

            return {"status": "empty"}

        secid_candidates = []
        if self.symbol_key == "AG":
            c = self.contract_code.upper() if self.contract_code else DEFAULT_AG_CONTRACT
            secid_candidates = [f"113.{c}", f"113.{DEFAULT_AG_CONTRACT}", f"113.{DEFAULT_AG_CONTRACT.lower()}", "113.AG9999"]
        elif self.symbol_key == "AU":
            c = self.contract_code.upper() if self.contract_code else "AU0"
            secid_candidates = [f"113.{c}", "113.AU0", "113.au0", "113.AU9999"]
        elif self.symbol_key == "IAU":
            secid_candidates = ["107.IAU", "105.IAU", "106.IAU"]
        elif self.symbol_key == "SLV":
            secid_candidates = ["107.SLV", "105.SLV", "106.SLV"]
        elif self.symbol_key == "BTC":
            window_5h_sec = 5 * 3600
            now_ts = time.time()
            cutoff_ts = now_ts - window_5h_sec
            _proxy_url = _system_proxy()
            _proxy_dict = {"http": _proxy_url, "https": _proxy_url} if _proxy_url else None
            _proxy_chain = (None, _proxy_dict) if _proxy_dict else (None,)

            live_p0, _, live_pre0 = self._get_live_panel_snapshot()
            if live_p0 > 100:
                _record_btc_real_point(now_ts, live_p0)

            def _parse_ts_to_epoch(raw_t):
                if raw_t is None:
                    return None
                if isinstance(raw_t, (int, float)):
                    v = float(raw_t)
                    return v / 1000.0 if v > 1e11 else v
                s = str(raw_t).strip()
                if not s:
                    return None
                if s.isdigit():
                    v = float(s)
                    return v / 1000.0 if v > 1e11 else v
                return None

            def _build_5h_series_from_points(raw_pts_with_ts):
                valid_all = [(ts_v, l_v, p_v) for ts_v, l_v, p_v in raw_pts_with_ts if p_v > 100 and ts_v is not None]
                if len(valid_all) < 2:
                    return None
                valid_all.sort(key=lambda x: x[0])
                filtered = [x for x in valid_all if x[0] >= cutoff_ts]
                if len(filtered) < 2:
                    max_t = valid_all[-1][0]
                    filtered = [x for x in valid_all if x[0] >= max_t - window_5h_sec]
                    if len(filtered) < 2:
                        filtered = valid_all[-60:]
                if len(filtered) < 2:
                    return None
                for t_s, _, p_v in filtered[-300:]:
                    _record_btc_real_point(t_s, p_v)
                times, prices, avgs = [], [], []
                cum_sum = 0.0
                for _, lbl, p_val in filtered[-300:]:
                    times.append(lbl)
                    prices.append(p_val)
                    cum_sum += p_val
                    avgs.append(cum_sum / len(prices))
                if len(prices) >= 2:
                    valid_pre = self._validate_pre_close(live_pre0, prices[-1])
                    if valid_pre <= 0:
                        valid_pre = prices[0]
                    return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}
                return None

            okx_urls = [
                "https://www.okx.com/api/v5/market/candles?instId=BTC-USDT&bar=5m&limit=70",
                "https://www.okx.com/api/v5/market/candles?instId=BTC-USDT&bar=1m&limit=300",
            ]
            for o_url in okx_urls:
                for p_cfg in _proxy_chain:
                    try:
                        resp = http().get(o_url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"}, proxies=p_cfg, timeout=T_CRYPTO)
                        if resp.status_code == 200:
                            j = resp.json()
                            rows = (j.get("data") or []) if isinstance(j, dict) else []
                            pts = []
                            for row in rows:
                                if isinstance(row, (list, tuple)) and len(row) >= 5:
                                    ts_v = _parse_ts_to_epoch(row[0])
                                    c_val = safe_float(row[4], 0.0)
                                    if c_val > 100:
                                        pts.append((ts_v, datetime.datetime.fromtimestamp(ts_v).strftime("%H:%M") if ts_v else "", c_val))
                            built = _build_5h_series_from_points(pts)
                            if built:
                                return built
                    except Exception:
                        continue

            with _btc_hist_lock:
                cached_5h = [x for x in _BTC_REAL_5H_HISTORY if x[0] >= cutoff_ts]
            if len(cached_5h) >= 2:
                times = [datetime.datetime.fromtimestamp(x[0]).strftime("%H:%M") for x in cached_5h[-300:]]
                prices = [x[2] for x in cached_5h[-300:]]
                avgs = [sum(prices[:i+1]) / (i+1) for i in range(len(prices))]
                valid_pre = self._validate_pre_close(live_pre0, prices[-1])
                if valid_pre <= 0:
                    valid_pre = prices[0]
                return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}

            return {"status": "empty"}

        for ndays in (1, 2):
            for secid in secid_candidates:
                try:
                    url = f"https://push2.eastmoney.com/api/qt/stock/trends2/get?secid={secid}&fields1=f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13&fields2=f51,f52,f53,f54,f55,f56,f57,f58&iscr=1&ndays={ndays}"
                    resp = http().get(url, headers=headers_em, timeout=T_EM)
                    if resp.status_code == 200:
                        parsed = self._parse_eastmoney_trends(resp.json().get("data"))
                        if parsed:
                            if ndays == 2 and len(parsed["times"]) > 240:
                                parsed["times"] = parsed["times"][-240:]
                                parsed["prices"] = parsed["prices"][-240:]
                                parsed["avgs"] = parsed["avgs"][-240:]
                            return parsed
                except Exception:
                    continue

        for klt in (1, 5, 15):
            for secid in secid_candidates:
                try:
                    k_url = f"https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58&klt={klt}&fqt=1&end=20500101&lmt=240"
                    r_k = http().get(k_url, headers=headers_em, timeout=T_EM)
                    if r_k.status_code == 200:
                        k_data = r_k.json().get("data")
                        if k_data and k_data.get("klines"):
                            klines = k_data["klines"]
                            times, prices, avgs = [], [], []
                            cum_sum = 0.0
                            for idx, row in enumerate(klines):
                                parts = str(row).split(",")
                                if len(parts) >= 3:
                                    t_str = parts[0].split(" ")[-1][:5] if " " in parts[0] else parts[0]
                                    c_val = safe_float(parts[2], 0.0)
                                    if c_val > 0:
                                        times.append(t_str)
                                        prices.append(c_val)
                                        cum_sum += c_val
                                        avgs.append(cum_sum / (idx + 1))
                            if len(prices) >= 2:
                                valid_pre = self._validate_pre_close(0.0, prices[-1])
                                if valid_pre <= 0:
                                    valid_pre = prices[0]
                                return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}
                except Exception:
                    continue

        try:
            if self.symbol_key in ("AG", "AU"):
                sym = (self.contract_code if self.contract_code else f"{self.symbol_key}0").upper()
                url = f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20t1=/InnerFuturesNewService.getMinLine?symbol={sym}"
                r = http().get(url, headers=headers_sina, timeout=T_SINA)
                if r.status_code == 200 and "([" in r.text:
                    raw_json = r.text.split("([", 1)[1].rsplit("])", 1)[0]
                    arr = json.loads("[" + raw_json + "]")
                    times, prices, avgs = [], [], []
                    for item in arr:
                        if isinstance(item, list) and len(item) >= 3:
                            times.append(str(item[0]))
                            p = safe_float(item[1], 0.0)
                            a = safe_float(item[2], p)
                            if p > 0:
                                prices.append(p)
                                avgs.append(a if a > 0 else p)
                    if len(prices) >= 2:
                        valid_pre = self._validate_pre_close(0.0, prices[-1])
                        if valid_pre <= 0:
                            valid_pre = prices[0]
                        return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}

            elif self.symbol_key in ("IAU", "SLV"):
                sym = self.symbol_key.lower()
                url = f"https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20t1=/US_MinKService.getMinK?symbol={sym}&type=5"
                r = http().get(url, headers=headers_sina, timeout=T_SINA)
                if r.status_code == 200 and "([" in r.text:
                    raw_json = r.text.split("([", 1)[1].rsplit("])", 1)[0]
                    arr = json.loads("[" + raw_json + "]")[-78:]
                    times, prices, avgs = [], [], []
                    cum_sum = 0.0
                    for idx, item in enumerate(arr):
                        d_str = str(item.get("d", ""))
                        t_str = d_str.split(" ")[-1][:5] if " " in d_str else d_str
                        c_val = safe_float(item.get("c", 0.0))
                        if c_val > 0:
                            times.append(t_str)
                            prices.append(c_val)
                            cum_sum += c_val
                            avgs.append(cum_sum / (idx + 1))
                    if len(prices) >= 2:
                        valid_pre = self._validate_pre_close(0.0, prices[-1])
                        if valid_pre <= 0:
                            valid_pre = prices[0]
                        return {"times": times, "prices": prices, "avgs": avgs, "pre_close": valid_pre}
        except Exception:
            pass

        return {"status": "empty"}

    def run(self):
        last_valid_data = None
        while not self._stop_evt.is_set():
            try:
                res = self.fetch_trends()
                live_p, live_c, live_pre = self._get_live_panel_snapshot()
                if live_p > 100:
                    _record_btc_real_point(time.time(), live_p)
                if res and res.get("status") != "empty" and res.get("prices"):
                    if live_p > 0:
                        res["prices"][-1] = live_p
                    if live_pre > 0:
                        res["pre_close"] = live_pre
                    last_valid_data = res
                    self.data_ready.emit(res)
                elif last_valid_data is not None:
                    if live_p > 0:
                        last_valid_data["prices"][-1] = live_p
                    if live_pre > 0:
                        last_valid_data["pre_close"] = live_pre
                    self.data_ready.emit(last_valid_data)
                elif live_p > 0:
                    now_dt = now_cn()
                    now_t = now_dt.strftime("%H:%M:%S")
                    if not self.recorded_ticks or self.recorded_ticks[-1][1] != live_p:
                        if not self.recorded_ticks or self.recorded_ticks[-1][0] != now_t:
                            self.recorded_ticks.append((now_t, live_p))
                        else:
                            self.recorded_ticks[-1] = (now_t, live_p)
                        if len(self.recorded_ticks) > 360:
                            self.recorded_ticks.pop(0)
                    if len(self.recorded_ticks) >= 2:
                        t_list = [x[0][:5] for x in self.recorded_ticks]
                        p_list = [x[1] for x in self.recorded_ticks]
                        a_list = [sum(p_list[:i+1]) / (i+1) for i in range(len(p_list))]
                        v_pre = live_pre if live_pre > 0 else p_list[0]
                        self.data_ready.emit({"times": t_list, "prices": p_list, "avgs": a_list, "pre_close": v_pre})
                    else:
                        self.data_ready.emit({"status": "empty"})
                else:
                    self.data_ready.emit({"status": "empty"})
            except Exception:
                if last_valid_data is not None:
                    self.data_ready.emit(last_valid_data)
            
            # 分段等待，停止事件可立即唤醒，避免卡在 sleep 上
            if self._stop_evt.wait(0.1):
                break


class IntradayChartCanvas(QWidget):
    def __init__(self, decimals=2, parent=None):
        super().__init__(parent)
        self.decimals = decimals
        self.times = []
        self.prices = []
        self.avgs = []
        self.pre_close = 0.0
        self.empty_msg = "正在从全球行情接口加载真实分时走势..."
        self.hover_idx = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(210)

    def set_data(self, times, prices, avgs, pre_close):
        self.times = times
        self.prices = prices
        self.avgs = avgs
        self.pre_close = pre_close
        self.update()

    def set_empty_message(self, msg):
        self.empty_msg = msg
        self.update()

    def mouseMoveEvent(self, event):
        if not self.prices:
            return
        left_m, right_m = 56, 14
        plot_w = max(1, self.width() - left_m - right_m)
        x = event.pos().x()
        if left_m <= x <= self.width() - right_m and len(self.prices) > 1:
            ratio = (x - left_m) / float(plot_w)
            idx = int(round(ratio * (len(self.prices) - 1)))
            idx = max(0, min(len(self.prices) - 1, idx))
            if idx != self.hover_idx:
                self.hover_idx = idx
                self.update()
        else:
            if self.hover_idx != -1:
                self.hover_idx = -1
                self.update()

    def leaveEvent(self, event):
        self.hover_idx = -1
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect()
        painter.fillRect(rect, QColor("#0d131f"))

        left_m, right_m, top_m, bot_m = 58, 14, 24, 24
        plot_w = rect.width() - left_m - right_m
        plot_h = rect.height() - top_m - bot_m

        if plot_w <= 10 or plot_h <= 10:
            return

        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
        painter.drawRect(left_m, top_m, plot_w, plot_h)

        if len(self.prices) < 2:
            painter.setPen(QColor("#94a3b8"))
            painter.setFont(QFont("Microsoft YaHei", 10))
            painter.drawText(rect, Qt.AlignCenter, self.empty_msg)
            return

        all_vals = list(self.prices) + list(self.avgs)
        latest_p = self.prices[-1]
        use_pre = (self.pre_close > 0 and abs(self.pre_close - latest_p) < latest_p * 0.25)
        if use_pre:
            all_vals.append(self.pre_close)
        max_v = max(all_vals)
        min_v = min(all_vals)

        if use_pre:
            half_span = max(abs(max_v - self.pre_close), abs(self.pre_close - min_v))
            if half_span == 0:
                half_span = self.pre_close * 0.005
            half_span *= 1.12
            top_v = self.pre_close + half_span
            bot_v = self.pre_close - half_span
        else:
            span = max_v - min_v if max_v > min_v else max(latest_p * 0.005, 0.01)
            top_v = max_v + span * 0.1
            bot_v = min_v - span * 0.1

        v_range = max(1e-6, top_v - bot_v)

        def val_to_y(v):
            return top_m + (top_v - v) / v_range * plot_h

        def idx_to_x(i):
            return left_m + (i / float(len(self.prices) - 1)) * plot_w

        font_axis = QFont("Consolas", 8)
        painter.setFont(font_axis)
        fmt = f"%.{self.decimals}f"

        for step in range(5):
            gy = top_m + (step / 4.0) * plot_h
            gv = top_v - (step / 4.0) * v_range
            if step == 2 and use_pre:
                pen = QPen(QColor("#3f4753"), 1, Qt.DashLine)
            else:
                pen = QPen(QColor(255, 255, 255, 18), 1, Qt.DotLine)
            painter.setPen(pen)
            painter.drawLine(int(left_m), int(gy), int(left_m + plot_w), int(gy))

            if use_pre:
                if gv > self.pre_close + 1e-6:
                    lbl_color = QColor("#ef4444")
                elif gv < self.pre_close - 1e-6:
                    lbl_color = QColor("#22c55e")
                else:
                    lbl_color = QColor("#94a3b8")
            else:
                lbl_color = QColor("#94a3b8")
            painter.setPen(lbl_color)
            painter.drawText(2, int(gy - 7), left_m - 6, 14, Qt.AlignRight | Qt.AlignVCenter, fmt % gv)

        n = len(self.times)
        target_labels = ["07:00", "10:00", "13:00", "16:00", "19:00", "22:00", "01:00", "04:00"]
        drawn_x = []
        for ti, t_val in enumerate(self.times):
            if t_val in target_labels:
                tx = idx_to_x(ti)
                too_close = any(abs(tx - dx) < 40 for dx in drawn_x)
                if not too_close:
                    drawn_x.append(tx)
                    painter.setPen(QPen(QColor(255, 255, 255, 18), 1, Qt.DotLine))
                    painter.drawLine(int(tx), int(top_m), int(tx), int(top_m + plot_h))
                    painter.setPen(QColor("#94a3b8"))
                    align = Qt.AlignLeft if ti == 0 else (Qt.AlignRight if ti >= n - 2 else Qt.AlignCenter)
                    painter.drawText(int(tx - 24), int(top_m + plot_h + 4), 48, 16, align, t_val)
        if not drawn_x and n >= 2:
            sample_indices = [0, n // 4, n // 2, (3 * n) // 4, n - 1]
            for ti in sample_indices:
                tx = idx_to_x(ti)
                if any(abs(tx - dx) < 42 for dx in drawn_x):
                    continue
                drawn_x.append(tx)
                t_val = str(self.times[ti])[:5]
                painter.setPen(QPen(QColor(255, 255, 255, 18), 1, Qt.DotLine))
                painter.drawLine(int(tx), int(top_m), int(tx), int(top_m + plot_h))
                painter.setPen(QColor("#94a3b8"))
                align = Qt.AlignLeft if ti == 0 else (Qt.AlignRight if ti >= n - 2 else Qt.AlignCenter)
                painter.drawText(int(tx - 24), int(top_m + plot_h + 4), 48, 16, align, t_val)

        price_path = QPainterPath()
        fill_path = QPainterPath()
        first_x, first_y = idx_to_x(0), val_to_y(self.prices[0])
        price_path.moveTo(first_x, first_y)
        fill_path.moveTo(first_x, top_m + plot_h)
        fill_path.lineTo(first_x, first_y)

        for i in range(1, n):
            px, py = idx_to_x(i), val_to_y(self.prices[i])
            price_path.lineTo(px, py)
            fill_path.lineTo(px, py)

        last_x = idx_to_x(n - 1)
        fill_path.lineTo(last_x, top_m + plot_h)
        fill_path.closeSubpath()

        grad = QLinearGradient(0, top_m, 0, top_m + plot_h)
        grad.setColorAt(0.0, QColor(56, 189, 248, 65))
        grad.setColorAt(1.0, QColor(56, 189, 248, 4))
        painter.fillPath(fill_path, QBrush(grad))

        if len(self.avgs) == n:
            avg_path = QPainterPath()
            avg_path.moveTo(idx_to_x(0), val_to_y(self.avgs[0]))
            for i in range(1, n):
                avg_path.lineTo(idx_to_x(i), val_to_y(self.avgs[i]))
            painter.setPen(QPen(QColor("#94a3b8"), 1.2))
            painter.drawPath(avg_path)

        painter.setPen(QPen(QColor("#38bdf8"), 1.8))
        painter.drawPath(price_path)

        last_y = val_to_y(self.prices[-1])
        painter.setBrush(QBrush(QColor("#38bdf8")))
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.drawEllipse(QRectF(last_x - 3, last_y - 3, 6, 6))

        tri_w = 8
        tri_h = 8
        tri_poly = QPolygon([
            QPoint(int(left_m + 1), int(round(last_y))),
            QPoint(int(left_m + 1 + tri_w), int(round(last_y - tri_h / 2.0))),
            QPoint(int(left_m + 1 + tri_w), int(round(last_y + tri_h / 2.0))),
        ])
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(tri_poly)

        if 0 <= self.hover_idx < n:
            hx = idx_to_x(self.hover_idx)
            hy = val_to_y(self.prices[self.hover_idx])
            hp = self.prices[self.hover_idx]
            ht = self.times[self.hover_idx]
            painter.setPen(QPen(QColor(255, 255, 255, 110), 1, Qt.DashLine))
            painter.drawLine(int(hx), int(top_m), int(hx), int(top_m + plot_h))
            painter.drawLine(int(left_m), int(hy), int(left_m + plot_w), int(hy))

            chg_s = ""
            if use_pre:
                pct = (hp - self.pre_close) / self.pre_close * 100.0
                if abs(pct) < 25.0:
                    chg_s = f" ({pct:+.2f}%)"
            tip_text = f"时间:{ht}  价格:{fmt % hp}{chg_s}"
            painter.setPen(QColor("#e2e8f0"))
            painter.setFont(QFont("Consolas", 9, QFont.Bold))
            painter.drawText(left_m + 4, 4, plot_w - 8, 18, Qt.AlignLeft | Qt.AlignVCenter, tip_text)
        else:
            painter.setFont(QFont("Microsoft YaHei", 8))
            painter.setPen(QColor("#38bdf8"))
            painter.drawText(left_m + 4, 4, 70, 18, Qt.AlignLeft | Qt.AlignVCenter, "━ 分时价")
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(left_m + 62, 4, 70, 18, Qt.AlignLeft | Qt.AlignVCenter, "━ 均价线")
            if use_pre:
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(left_m + 120, 4, plot_w - 124, 18, Qt.AlignRight | Qt.AlignVCenter, f"昨收:{fmt % self.pre_close}")


class IntradayChartDialog(QDialog):
    def __init__(self, symbol_key, display_name, contract_code="", initial_quote=None, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.symbol_key = symbol_key
        self.display_name = display_name
        self.contract_code = contract_code
        self.initial_quote = initial_quote or {}
        self.drag_pos = QPoint()

        p_val = safe_float(self.initial_quote.get("price", 0.0), 0.0)
        c_val = safe_float(self.initial_quote.get("change", 0.0), 0.0)
        self.initial_price = p_val
        self.ref_pre_close = (p_val - c_val) if (p_val > 0 and abs(c_val) < p_val * 0.25) else 0.0

        self.decimals = 1 if symbol_key == "AG" else (2 if symbol_key in ("AU", "XAU", "BTC") else 3)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(440, 310)
        self.init_ui()
        self.start_worker()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        box = QWidget(self)
        box.setStyleSheet(
            "QWidget {"
            "    background-color: %s;"
            "    border-radius: 10px;"
            "    border: 1px solid %s;"
            "}" % (AR_BG, AR_BORDER)
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(0, 0, 0, 190))
        shadow.setOffset(0, 4)
        box.setGraphicsEffect(shadow)
        outer.addWidget(box)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title_txt = f"{self.display_name}" + (f" ({self.contract_code})" if self.contract_code and self.contract_code not in self.display_name else "")
        self.title_lbl = QLabel(title_txt)
        self.title_lbl.setStyleSheet("color: #e2e8f0; font-family: 'Microsoft YaHei', sans-serif; font-size: 14px; font-weight: bold; border: none; background: transparent;")

        p_init = str(self.initial_quote.get("price", "--"))
        chg_init = str(self.initial_quote.get("change_pct", ""))
        chg_val = safe_float(self.initial_quote.get("change", 0))
        c_hex = AR_UP if chg_val >= 0 else AR_DOWN

        self.quote_lbl = QLabel(f"{p_init}  {chg_init}")
        self.quote_lbl.setStyleSheet(f"color: {c_hex}; font-family: Consolas, monospace; font-size: 14px; font-weight: bold; border: none; background: transparent;")

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; border: none; color: #94a3b8; font-size: 14px; font-weight: bold; } QPushButton:hover { color: #e2e8f0; background-color: rgba(56,189,248,0.12); border-radius: 4px; }")
        close_btn.clicked.connect(self.close)

        header.addWidget(self.title_lbl)
        header.addSpacing(8)
        header.addWidget(self.quote_lbl)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        self.canvas = IntradayChartCanvas(decimals=self.decimals, parent=self)
        layout.addWidget(self.canvas, 1)

        self.footer_lbl = QLabel("移动鼠标至曲线上可查看逐分钟分时价 · 全球真实行情实时刷新")
        self.footer_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; border: none; background: transparent;")
        self.footer_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.footer_lbl)

    def start_worker(self):
        if self.symbol_key == "BTC":
            self._btc_lock = threading.Lock()
            self._btc_latest_payload = None
            self._btc_last_applied_sig = None

            try:
                _cut = time.time() - 5 * 3600
                with _btc_hist_lock:
                    _pts = [x for x in _BTC_REAL_5H_HISTORY if x[0] >= _cut]
                if len(_pts) >= 2:
                    _t = [datetime.datetime.fromtimestamp(x[0]).strftime("%H:%M") for x in _pts[-300:]]
                    _p = [x[2] for x in _pts[-300:]]
                    _a = [sum(_p[:i+1]) / (i+1) for i in range(len(_p))]
                    _pre = self.ref_pre_close if self.ref_pre_close > 0 else _p[0]
                    init_d = {"times": _t, "prices": _p, "avgs": _a, "pre_close": _pre}
                    with self._btc_lock:
                        self._btc_latest_payload = init_d
                    self.on_data_ready(init_d)
            except Exception as e:
                log_error(e, "start_worker")

            self._btc_ui_timer = QTimer(self)
            self._btc_ui_timer.setInterval(150)
            self._btc_ui_timer.timeout.connect(self._btc_flush_ui_timer)
            self._btc_ui_timer.start()

            self._btc_stop_evt = threading.Event()
            self._btc_helper_worker = IntradayWorker(self.symbol_key, self.contract_code, self.initial_quote)

            def _btc_poll_loop():
                last_ok = None
                while not self._btc_stop_evt.is_set():
                    try:
                        res = self._btc_helper_worker.fetch_trends()
                        live_p, live_c, live_pre = self._btc_helper_worker._get_live_panel_snapshot()
                        if live_p > 100:
                            _record_btc_real_point(time.time(), live_p)
                        out = None
                        if res and res.get("status") != "empty" and len(res.get("prices", [])) >= 2:
                            if live_p > 0:
                                res["prices"][-1] = live_p
                            if live_pre > 0:
                                res["pre_close"] = live_pre
                            last_ok = res
                            out = res
                        elif last_ok is not None and len(last_ok.get("prices", [])) >= 2:
                            if live_p > 0:
                                last_ok["prices"][-1] = live_p
                            if live_pre > 0:
                                last_ok["pre_close"] = live_pre
                            out = last_ok
                        if out is not None and not self._btc_stop_evt.is_set():
                            with self._btc_lock:
                                self._btc_latest_payload = dict(out)
                    except Exception as e:
                        log_error(e, "_btc_poll_loop")
                    if self._btc_stop_evt.wait(1.2):
                        break

            self._btc_thread = threading.Thread(target=_btc_poll_loop, daemon=True)
            self._btc_thread.start()
            return

        self.worker_thread = QThread()
        self.worker = IntradayWorker(self.symbol_key, self.contract_code, self.initial_quote)
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.data_ready.connect(self.on_data_ready)
        self.worker_thread.start()

    def _btc_flush_ui_timer(self):
        try:
            if not self.isVisible() or self.symbol_key != "BTC":
                return
            payload = None
            with self._btc_lock:
                if self._btc_latest_payload is not None:
                    payload = self._btc_latest_payload
                    self._btc_latest_payload = None
            if payload and len(payload.get("prices", [])) >= 2:
                sig = (len(payload["prices"]), payload["prices"][0], payload["prices"][-1], payload.get("pre_close", 0.0))
                if sig != self._btc_last_applied_sig:
                    self._btc_last_applied_sig = sig
                    self.on_data_ready(payload)
                    self.canvas.update()
        except Exception:
            pass
    def sync_live_quote(self, live_quote: dict):
        if not isinstance(live_quote, dict):
            return
        self.initial_quote.update(live_quote)
        self._sync_header_with_main_panel()

    def _sync_header_with_main_panel(self):
        p_txt = str(self.initial_quote.get("price", "")).strip()
        pct_txt = str(self.initial_quote.get("change_pct", "")).strip()
        chg_v = safe_float(self.initial_quote.get("change", 0.0), 0.0)
        if p_txt and p_txt != "--":
            c_hex = AR_UP if chg_v > 0 else (AR_DOWN if chg_v < 0 else AR_MUTED)
            self.quote_lbl.setStyleSheet(f"color: {c_hex}; font-family: Consolas, monospace; font-size: 14px; font-weight: bold; border: none; background: transparent;")
            self.quote_lbl.setText(f"{p_txt}  {pct_txt}")

    def on_data_ready(self, data):
        self._sync_header_with_main_panel()
        if data.get("status") == "empty":
            self.canvas.set_empty_message("当前全球行情接口暂无当日分时明细")
            return
        times = data.get("times", [])
        prices = list(data.get("prices", []))  # 浅拷贝，避免回写 worker 复用的 last_valid_data 缓存
        avgs = data.get("avgs", [])
        pre_close = data.get("pre_close", 0.0)
        if prices:
            live_p = safe_float(self.initial_quote.get("price", 0.0), 0.0)
            live_c = safe_float(self.initial_quote.get("change", 0.0), 0.0)
            if live_p > 0:
                prices[-1] = live_p
                if abs(live_c) < live_p * 0.25:
                    pre_close = live_p - live_c
            self.canvas.set_data(times, prices, avgs, pre_close)
            fmt = f"%.{self.decimals}f"
            hi = max(prices)
            lo = min(prices)
            self.footer_lbl.setText(f"日内最高: {fmt % hi}   日内最低: {fmt % lo}   (鼠标悬停看分时点)")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_pos)
            event.accept()

    def _sync_btc_ui_timer(self):
        try:
            t = getattr(self, "_btc_ui_timer", None)
            if not t:
                return
            if self.isVisible() and not self.isMinimized():
                if not t.isActive():
                    t.start()
            elif t.isActive():
                t.stop()
        except Exception:
            pass

    def hideEvent(self, event):
        try:
            t = getattr(self, "_btc_ui_timer", None)
            if t and t.isActive():
                t.stop()
        except Exception:
            pass
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_btc_ui_timer()

    def changeEvent(self, event):
        super().changeEvent(event)
        try:
            from PyQt5.QtCore import QEvent
            if event.type() == QEvent.WindowStateChange:
                self._sync_btc_ui_timer()
        except Exception:
            pass

    def closeEvent(self, event):
        # BTC 分支：先停定时器、置停止事件、停 helper，再 join 轮询线程，避免回调打到已销毁控件
        try:
            if hasattr(self, "_btc_ui_timer") and self._btc_ui_timer:
                self._btc_ui_timer.stop()
            if hasattr(self, "_btc_stop_evt") and self._btc_stop_evt:
                self._btc_stop_evt.set()
            if hasattr(self, "_btc_helper_worker") and self._btc_helper_worker:
                self._btc_helper_worker.stop()
            if hasattr(self, "_btc_thread") and self._btc_thread and self._btc_thread.is_alive():
                self._btc_thread.join(1.5)
        except Exception:
            pass
        # 非 BTC 分支：停 worker、断开信号槽、退出线程
        if hasattr(self, "worker") and self.worker:
            try:
                self.worker.stop()
                self.worker.data_ready.disconnect(self.on_data_ready)
            except Exception:
                pass
        if hasattr(self, "worker_thread") and self.worker_thread:
            self.worker_thread.quit()
            self.worker_thread.wait(1500)
        super().closeEvent(event)


class ClockWindow(QWidget):
    # 游戏前台自动取消置顶：匹配魔兽争霸窗口类名/标题（经典 war3 / 重制版 Warcraft III / 冰封王座 Frozen Throne）
    _GAME_EXE_KEYWORDS = ("war3", "warcraft", "wc3", "frozen", "throne")

    def _foreground_is_game(self):
        """检测前台窗口是否魔兽争霸。读前台窗口类名/标题，并取进程名做兜底匹配。
        高完整性游戏进程 OpenProcess 可能被拒(错误5)，进程名取不到则只按类名标题匹配；异常静默返回 False。"""
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return False
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, title, 512)
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            proc = ""
            try:
                hproc = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
                if hproc:
                    buf = ctypes.create_unicode_buffer(260)
                    size = wintypes.DWORD(260)
                    if ctypes.windll.kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                        proc = buf.value.rsplit("\\", 1)[-1].lower()
                    ctypes.windll.kernel32.CloseHandle(hproc)
            except Exception:
                proc = ""
            haystack = (cls.value + " " + title.value + " " + proc).lower()
            return any(k in haystack for k in self._GAME_EXE_KEYWORDS)
        except Exception:
            return False

    def _apply_ontop_policy(self):
        """游戏前台时强制非置顶，其余按用户偏好。用原生 SetWindowPos + SWP_NOACTIVATE 切换置顶，
        不重建 Qt 窗口、不激活窗口，避免游戏前台时把面板重新拉到最前。"""
        want_top = self._user_ontop and not self._suppressed_by_game
        if want_top == getattr(self, "_top_state", self._user_ontop):
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            user32 = ctypes.windll.user32
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOACTIVATE = 0x0010
            target = -1 if want_top else -2  # HWND_TOPMOST / HWND_NOTOPMOST
            user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(target),
                                 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        except Exception:
            pass
        self._top_state = want_top

    def _refresh_ontop_policy(self):
        self._suppressed_by_game = self._foreground_is_game()
        self._apply_ontop_policy()

    def load_settings(self):
        data = _load_cfg()

        theme_idx = data.get("theme_index", 0)
        theme_names = list(COLOR_THEMES.keys())
        if 0 <= theme_idx < len(theme_names):
            t_key = theme_names[theme_idx]
            t = COLOR_THEMES[t_key]
            self.apply_theme(t["bg_color"], t["time_color"], t["card_bg"], t["accent"])
        
        opacity = data.get("opacity", 0.95)
        self.setWindowOpacity(opacity)
        
        ontop = bool(data.get("ontop", True))
        self._user_ontop = ontop
        self._top_state = ontop
        flags = self.windowFlags()
        if ontop:
            self.setWindowFlags(flags | Qt.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)
        
        self.is_locked = data.get("locked", False)
        if self.is_locked:
            self.lock_btn.setText("[锁]")
        else:
            self.lock_btn.setText("[开]")

        x = data.get("pos_x", -1)
        y = data.get("pos_y", -1)
        if x != -1 and y != -1:
            self.move(x, y)

        calc_comm_idx = data.get("calc_comm_idx", 0)
        calc_dir = data.get("calc_dir_idx", 1)
        calc_price = data.get("calc_open_price", 12335.0)
        calc_lots = data.get("calc_lots", 1)
        calc_comm = data.get("calc_comm_rate", 0.0090)
        calc_is_empty = data.get("calc_is_empty", False)
        
        self.saved_calc_params = {
            "comm_idx": calc_comm_idx,
            "dir_idx": calc_dir,
            "open_price": calc_price,
            "lots": calc_lots,
            "comm_rate": calc_comm,
            "is_empty": calc_is_empty
        }
        snap = data.get("pos_snapshot")
        if snap and int(snap.get("lots", 0) or 0) > 0:
            _side = snap.get("side", "卖")
            _lots = int(snap.get("lots", 0) or 0)
            self.remote_pos = {
                "rows": snap.get("rows", []),
                "lots": _lots,
                "sell": _lots if _side == "卖" else 0,
                "buy": 0 if _side == "卖" else _lots,
                "side": _side,
                "is_long": _side == "买",
                "avg_price": float(snap.get("avg_price", 0) or 0),
                "pnl": snap.get("pnl"),
                "margin": snap.get("margin"),
                "commission": snap.get("commission"),
                "buy_one": snap.get("buy_one"),
                "sell_one": snap.get("sell_one"),
                "history": snap.get("history", []),
            }
        fsnap = data.get("fund_snapshot")
        if fsnap:
            self.remote_fund = {"equity": fsnap.get("equity"), "available": fsnap.get("available"),
                                "margin": fsnap.get("margin"), "risk": fsnap.get("risk", ""), "raw": {}}
        def _load_refs(src_key):
            out = {}
            xrefs = data.get(src_key)
            if isinstance(xrefs, dict):
                for _slot, _v in xrefs.items():
                    if isinstance(_v, dict) and _v.get("price"):
                        try:
                            out[str(_slot)] = {"date": str(_v.get("date")), "price": float(_v.get("price"))}
                        except Exception:
                            pass
            return out
        self.xag_refs = _load_refs("xag_refs")
        self.xau_refs = _load_refs("xau_refs")
        self.ag_refs = _load_refs("ag_refs")
        self.au_refs = _load_refs("au_refs")
        self.btc_refs = _load_refs("btc_refs")
        self._refs_loaded = True
        self._sync_refs_from_sheet()
        self.update_compact_pnl()

    def save_settings(self):
        theme_idx = 0
        if hasattr(self, 'current_bg_color'):
            theme_names = list(COLOR_THEMES.keys())
            for idx, name in enumerate(theme_names):
                if COLOR_THEMES[name]["bg_color"] == self.current_bg_color:
                    theme_idx = idx
                    break

        try:
            with _cfg_lock:
                # 先继承旧配置，确保凭证、台账表 ID、本地快照等非 UI 字段不被覆盖丢失
                data = dict(_load_cfg())
                data.update({
                    "theme_index": theme_idx,
                    "opacity": self.windowOpacity(),
                    "ontop": self._user_ontop,
                    "locked": self.is_locked,
                    "pos_x": self.x(),
                    "pos_y": self.y(),
                    "calc_comm_idx": self.saved_calc_params.get("comm_idx", 0),
                    "calc_dir_idx": self.saved_calc_params.get("dir_idx", 1),
                    "calc_open_price": self.saved_calc_params.get("open_price", 12335.0),
                    "calc_lots": self.saved_calc_params.get("lots", 1),
                    "calc_comm_rate": self.saved_calc_params.get("comm_rate", 0.0090),
                    "calc_is_empty": self.saved_calc_params.get("is_empty", False)
                })
                _save_cfg(data)
        except Exception as e:
            log_error(e, "SaveSettings")

    def __init__(self):
        super().__init__()
        self.drag_position = QPoint()
        self.is_locked = False
        self.is_forced_exit = False
        self.is_docked = False
        self.normal_geometry = QRect()
        self.hud_pulse_on = True
        # 置顶策略：_user_ontop 为用户偏好（落盘），游戏前台时临时压制置顶，离开后按偏好恢复
        self._user_ontop = True
        self._suppressed_by_game = False
        self._top_state = True

        try:
            _cfg_init = _load_cfg()
            _ti = _cfg_init.get("theme_index", 0)
            _tnames = list(COLOR_THEMES.keys())
            _t0 = COLOR_THEMES[_tnames[_ti]] if 0 <= _ti < len(_tnames) else COLOR_THEMES[_tnames[0]]
        except Exception:
            _t0 = COLOR_THEMES[list(COLOR_THEMES.keys())[0]]
        self.current_bg_color = _t0["bg_color"]
        self.current_time_color = _t0["time_color"]
        self.current_card_bg = _t0["card_bg"]
        self.current_accent = _t0["accent"]

        self.saved_calc_params = {"comm_idx": 0, "dir_idx": 1, "open_price": 12335.0, "lots": 1, "comm_rate": 0.0090}
        self._pos_lock = threading.Lock()
        self._refs_lock = threading.Lock()
        self._pos_executor = ThreadPoolExecutor(max_workers=4)
        self._pos_stop_evt = threading.Event()
        self._pos_thread = None
        # 短命兜底/落存线程去重登记：同 key 已有存活线程则不重复拉起
        self._aux_lock = threading.Lock()
        self._aux_threads = {}
        self._qthread_pairs = []
        self.remote_pos = None
        self.remote_fund = None
        self.remote_deals = []
        self.remote_summary = None
        self.remote_memos = []
        self._memo_dirty = False
        self._memo_rebuilding = False
        self._memo_lock = threading.Lock()
        self._memo_upload_lock = threading.Lock()
        self._memo_seq = 0
        self.cached_holiday_text = "距离下一节假日：元旦"
        self._holiday_cached_date = None
        self.macro_results = {}
        self.macro_judgments = {}
        self.macro_expanded = False

        self.ag_contract = DEFAULT_AG_CONTRACT
        self.au_contract = DEFAULT_AU_CONTRACT

        # 2h 停滞提醒：仅沪银按累计交易秒滚动序列 [(trade_sec, price)]，方向去重集合 high/low
        self._stall_series = {"AG": []}
        self._stall_alerted = {"AG": set()}
        self._stall_acc = {"AG": 0.0}
        self._stall_last_open_ts = {"AG": None}
        self._stall_trade_key = {"AG": ""}
        self._stall_vol = []  # [(trade_sec, 累计成交量)]，供信号分级量能项
        self._stall_repeat = {}  # {direction: {acc, count}} 重复提醒状态机
        self._stall_cfg = _stall_load_config(_load_cfg())  # stall 段可配置参数，缺失回退默认
        self._stall_popup = self._stall_popup_load()  # {日期: 弹窗次数} 疲劳统计
        self._stall_save_tick = 0
        self._stall_box = None  # 双停滞箱体 {high, low, trade_key}，等突破提醒
        self._stall_exits = []  # 顺势信号平仓提醒 [{acc, direction, price, high, low, trade_key, stage}]
        self._xag_series = []  # 伦敦银近2h墙钟序列 [(ts, price)]，背离判定用
        self._trend_since = {}  # 当日趋势起始 {bias, acc, trade_key}，涨/跌超4h不弹顺势 [{acc, direction, price, trade_key, stage}]
        self._stall_log_tick = 0
        self._stall_review = None  # 按等级分组的复盘汇总（A/B/C 胜率/均值）
        self._vol_suspect_day = ""  # 成交量字段可疑已报的交易日，每天只报一次

        self.silver_data = {
            "contract": DEFAULT_AG_CONTRACT,
            "price": "--",
            "high": "--",
            "low": "--",
            "change": "--",
            "change_pct": "--",
            "volume": "--",
            "open_interest": "--"
        }
        # 120 分钟阴阳翻转状态机：{prev_color, last_bar}
        self._rev_state = _reversal_initial_state()
        self.gold_data = {
            "contract": "AU0",
            "price": "--",
            "high": "--",
            "low": "--",
            "change": "--",
            "change_pct": "--",
            "volume": "--",
            "open_interest": "--"
        }
        self.xau_data = {
            "contract": "XAUUSD",
            "price": "3958.38",
            "high": "3975.00",
            "low": "3942.00",
            "change": "-29.21",
            "change_pct": "-0.74%",
            "volume": "25000",
            "open_interest": "80000"
        }
        self.xag_data = {
            "contract": "AGUSDO",
            "price": "51.460",
            "high": "51.850",
            "low": "51.120",
            "change": "-0.190",
            "change_pct": "-0.37%",
            "volume": "25000",
            "open_interest": "80000"
        }
        # 基准配置是否已从磁盘加载：加载前首帧 update_clock 不得采集/覆写 refs，避免空 dict 把旧基准冲掉
        self._refs_loaded = False
        # 伦敦金/银分段收盘基准 {"02:30"/"10:15"/"11:30"/"15:00":{"date","price"}}；仅休市窗口对比
        self.xag_refs = {}
        self.xag_live = False
        self.xau_refs = {}
        self.xau_live = False
        # 沪银/沪金：夜盘21:00-次日02:30对比当天15:00收盘价
        self.ag_refs = {}
        self.ag_live = False
        self.au_refs = {}
        self.au_live = False
        self.btc_refs = {}
        self.iau_data = {
            "contract": "IAU",
            "price": "74.870",
            "high": "75.200",
            "low": "74.500",
            "change": "-0.540",
            "change_pct": "-0.72%",
            "volume": "25000",
            "open_interest": "80000"
        }
        self.slv_data = {
            "contract": "SLV",
            "price": "46.650",
            "high": "47.000",
            "low": "46.300",
            "change": "-0.185",
            "change_pct": "-0.39%",
            "volume": "25000",
            "open_interest": "80000"
        }
        self.btc_data = {
            "contract": "BTCUSD",
            "price": "--",
            "high": "--",
            "low": "--",
            "change": "+0.00",
            "change_pct": "+0.00%",
            "volume": "24H",
            "open_interest": "0"
        }

        self.init_ui()
        self.load_settings()
        self._stall_load()
        self._stall_weekly_refresh()
        self.init_tray()
        self.init_workers()
        cleanup_cache()

    def init_ui(self):
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowOpacity(0.95)

        self.container = QWidget(self)
        self.container.setObjectName("MainContainer")

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 5)
        self.container.setGraphicsEffect(shadow)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.addWidget(self.container)

        c_layout = QVBoxLayout(self.container)
        c_layout.setContentsMargins(10, 8, 10, 10)
        c_layout.setSpacing(7)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(2, 0, 2, 0)
        top_bar.setSpacing(4)
        
        self.lock_btn = QPushButton("[锁]")
        self.lock_btn.setFixedSize(36, 26)
        self.lock_btn.setCursor(Qt.PointingHandCursor)
        self.lock_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(251,191,36,0.45); border-radius: 4px; font-family: Consolas, monospace; font-size: 12px; font-weight: bold; color: #e2e8f0; } QPushButton:hover { color: #fbbf24; border-color: rgba(251,191,36,0.75); background-color: rgba(251,191,36,0.12); }")
        self.lock_btn.clicked.connect(self.toggle_lock)

        self.dock_btn = QPushButton("▲")
        self.dock_btn.setFixedSize(26, 26)
        self.dock_btn.setCursor(Qt.PointingHandCursor)
        self.dock_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(251,191,36,0.45); border-radius: 4px; font-size: 12px; color: #e2e8f0; font-weight: bold; } QPushButton:hover { color: #fbbf24; border-color: rgba(251,191,36,0.75); background-color: rgba(251,191,36,0.12); }")
        self.dock_btn.clicked.connect(self.toggle_dock)

        self.ledger_btn = QPushButton("📒")
        self.ledger_btn.setFixedSize(26, 26)
        self.ledger_btn.setCursor(Qt.PointingHandCursor)
        self.ledger_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(56,189,248,0.45); border-radius: 4px; font-size: 14px; color: #38bdf8; } QPushButton:hover { border-color: rgba(56,189,248,0.75); background-color: rgba(56,189,248,0.16); }")
        self.ledger_btn.clicked.connect(self.open_ledger)

        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setFixedSize(26, 26)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(239,68,68,0.50); border-radius: 4px; font-size: 14px; color: #94a3b8; } QPushButton:hover { color: #fbbf24; border-color: rgba(251,191,36,0.75); background-color: rgba(251,191,36,0.12); }")
        self.settings_btn.clicked.connect(self.open_settings)

        self.skin_btn = QPushButton("🎨")
        self.skin_btn.setFixedSize(26, 26)
        self.skin_btn.setCursor(Qt.PointingHandCursor)
        self.skin_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(56,189,248,0.45); border-radius: 4px; font-size: 14px; color: #38bdf8; } QPushButton:hover { border-color: rgba(56,189,248,0.75); background-color: rgba(56,189,248,0.16); }")
        self.skin_btn.clicked.connect(self._open_skin_menu)

        top_bar.addWidget(self.lock_btn)
        top_bar.addWidget(self.dock_btn)
        top_bar.addWidget(self.ledger_btn)
        top_bar.addWidget(self.settings_btn)
        top_bar.addWidget(self.skin_btn)
        top_bar.addStretch()

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(239,68,68,0.55); border-radius: 4px; font-size: 13px; color: #94a3b8; } QPushButton:hover { color: #ef4444; border-color: rgba(239,68,68,0.75); background-color: rgba(239,68,68,0.16); }")
        self.close_btn.clicked.connect(self.hide)
        top_bar.addWidget(self.close_btn)
        c_layout.addLayout(top_bar)

        # 120 分钟连跌提醒横幅（主界面第一排）：默认隐藏，三连跌首次触发时显示
        self.trend_bar = QLabel()
        self.trend_bar.setAlignment(Qt.AlignCenter)
        self.trend_bar.setWordWrap(True)
        self.trend_bar.setVisible(False)
        self.trend_bar.setStyleSheet(
            "QLabel { background: rgba(239,68,68,0.14); border: 1px solid rgba(239,68,68,0.5);"
            " border-radius: 8px; padding: 4px 6px; color: #fca5a5;"
            " font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; }")
        c_layout.addWidget(self.trend_bar)

        self.time_holiday_card = QWidget()
        self.time_holiday_card.setStyleSheet("QWidget { background-color: %s; border-radius: %dpx; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        th_layout = QVBoxLayout(self.time_holiday_card)
        th_layout.setContentsMargins(6, 5, 6, 5)
        th_layout.setSpacing(0)

        self.time_holiday_board = QLabel()
        self.time_holiday_board.setAlignment(Qt.AlignCenter)
        self.time_holiday_board.setStyleSheet("background: transparent; border: none;")
        self.visor_glow = QGraphicsDropShadowEffect(self)
        self.visor_glow.setBlurRadius(8)
        self.visor_glow.setColor(QColor(0, 0, 0, 120))
        self.visor_glow.setOffset(0, 0)
        self.time_holiday_board.setGraphicsEffect(self.visor_glow)
        th_layout.addWidget(self.time_holiday_board)

        c_layout.addWidget(self.time_holiday_card)

        self.status_card = QWidget()
        self.status_card.setStyleSheet("QWidget { background-color: %s; border-radius: %dpx; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        self.status_card.setFixedHeight(54)
        status_layout = QVBoxLayout(self.status_card)
        status_layout.setContentsMargins(10, 4, 10, 4)
        status_layout.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        self.stock_status_label = QLabel("股市：已收盘")
        self.stock_status_label.setStyleSheet("color: #e2e8f0; font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        
        self.cal_btn = QPushButton("休市日历")
        self.cal_btn.setCursor(Qt.PointingHandCursor)
        self.cal_btn.setStyleSheet("QPushButton { background: rgba(56,189,248,0.12); color: %s; border: 1px solid %s; border-radius: 6px; padding: 1px 6px; font-size: 11px; font-weight: bold; } QPushButton:hover { background: rgba(248,113,113,0.14); color: %s; border-color: rgba(248,113,113,0.35); }" % (AR_MUTED, AR_BORDER, AR_UP))
        self.cal_btn.clicked.connect(self.show_calendar)
        
        top_row.addWidget(self.stock_status_label)
        top_row.addStretch()
        top_row.addWidget(self.cal_btn)
        status_layout.addLayout(top_row)

        bot_row = QHBoxLayout()
        bot_row.setContentsMargins(0, 0, 0, 0)
        self.silver_status_label = QLabel("贵金属期货：监控中")
        self.silver_status_label.setStyleSheet("color: #e2e8f0; font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        bot_row.addWidget(self.silver_status_label)
        bot_row.addStretch()
        
        status_layout.addLayout(bot_row)

        c_layout.addWidget(self.status_card)

        self.silver_board = QLabel()
        self.silver_board.setWordWrap(True)
        self.silver_board.setAlignment(Qt.AlignCenter)
        self.silver_board.setCursor(Qt.PointingHandCursor)
        self.silver_board.setToolTip("点击任意品种查看真实分时走势图")
        self.silver_board.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.silver_board.linkActivated.connect(self.on_symbol_clicked)
        self.silver_board.setStyleSheet("QLabel { background-color: %s; border-radius: %dpx; padding: 4px 4px; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        self.update_silver_board_ui()

        self.fund_card = QWidget()
        self.fund_card.setStyleSheet("QWidget { background-color: %s; border-radius: %dpx; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        fund_layout = QVBoxLayout(self.fund_card)
        fund_layout.setContentsMargins(6, 5, 6, 5)
        fund_layout.setSpacing(0)
        self.fund_board = QLabel()
        self.fund_board.setAlignment(Qt.AlignCenter)
        self.fund_board.setStyleSheet("background: transparent; border: none;")
        fund_layout.addWidget(self.fund_board)
        self.sess_board = QLabel()
        self.sess_board.setAlignment(Qt.AlignCenter)
        self.sess_board.setStyleSheet("background: transparent; border: none;")
        fund_layout.addWidget(self.sess_board)
        c_layout.addWidget(self.fund_card)

        self.summary_card = QWidget()
        self.summary_card.setObjectName("summaryCard")
        self.summary_card.setStyleSheet("QWidget#summaryCard { background-color: %s; border-radius: %dpx; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        summary_layout = QVBoxLayout(self.summary_card)
        summary_layout.setContentsMargins(3, 4, 3, 4)
        summary_layout.setSpacing(0)
        self.summary_latest = QLabel()
        self.summary_latest.setAlignment(Qt.AlignCenter)
        self.summary_latest.setWordWrap(True)
        self.summary_latest.setStyleSheet("background: transparent; border: none;")
        self.summary_latest.setVisible(False)  # 最近6笔成交简表面板隐藏（台账数据保留）
        summary_layout.addWidget(self.summary_latest)
        # 手动备忘：不限条数，一行排两条，本地 config + Google 备忘子表双份保存
        self.memo_layout = QGridLayout()
        self.memo_layout.setContentsMargins(0, 1, 0, 1)
        self.memo_layout.setHorizontalSpacing(2)
        self.memo_layout.setVerticalSpacing(1)
        self.memo_rows = []
        self._memo_last_commit = 0.0
        self.memo_add_btn = QPushButton("＋ 添加备忘")
        self.memo_add_btn.setVisible(False)  # 添加备忘按钮隐藏（备忘行保留）
        self.memo_add_btn.setCursor(Qt.PointingHandCursor)
        self.memo_add_btn.setFixedHeight(22)
        self.memo_add_btn.setStyleSheet(MEMO_ADD_QSS)
        self.memo_add_btn.clicked.connect(lambda: self._on_memo_add_clicked())
        summary_layout.addLayout(self.memo_layout)
        summary_layout.addWidget(self.memo_add_btn)
        for _m in self._load_memos():
            self._add_memo_row(_m)
        self._memo_ui_timer = QTimer(self)
        self._memo_ui_timer.timeout.connect(self._sync_memos_from_cloud)
        self._memo_ui_timer.start(5000)
        self.summary_card.setVisible(False)  # 空备忘卡片整张隐藏（备忘数据保留）
        c_layout.addWidget(self.summary_card)

        c_layout.addWidget(self.silver_board)

        self.macro_card = QWidget()
        m_layout = QVBoxLayout(self.macro_card)
        m_layout.setContentsMargins(0, 0, 0, 0)
        m_layout.setSpacing(1)
        self.macro_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.macro_board = RichLabel()
        self.macro_board.setWordWrap(True)
        self.macro_board.setAlignment(Qt.AlignCenter)
        self.macro_board.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.macro_board.linkActivated.connect(self.on_macro_link_activated)
        self.macro_board.setStyleSheet("QLabel { background-color: %s; border-radius: %dpx; padding: 1px 5px; border: 1px solid %s; }" % (AR_CARD, AR_RADIUS, AR_BORDER))
        self.macro_board.setMinimumHeight(0)
        self.macro_board.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        m_layout.addWidget(self.macro_board)
        self.macro_toggle_btn = ClickableLabel()
        self.macro_toggle_btn.setFixedHeight(16)
        self.macro_toggle_btn.setAlignment(Qt.AlignCenter)
        self.macro_toggle_btn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.macro_toggle_btn.setStyleSheet("QLabel { background: transparent; color: #38bdf8; font-size: 10px; font-weight: bold; padding: 1px; } QLabel:hover { color: #38bdf8; }")
        self.macro_toggle_btn.clicked.connect(self.on_macro_toggle)
        m_layout.addWidget(self.macro_toggle_btn)
        c_layout.addWidget(self.macro_card)

        c_layout.addStretch()

        self.setMaximumWidth(366)
        self.container.setMaximumWidth(366)

        self.apply_theme(self.current_bg_color, self.current_time_color, self.current_card_bg, self.current_accent)

        self.marquee_timer = QTimer(self)
        self.marquee_timer.timeout.connect(self.update_marquee_border)
        self.marquee_timer.start(180)
        self.marquee_step = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_clock)
        self.timer.start(1000)
        self.update_clock()

        # 每 1 秒检测一次前台是否游戏：是则临时取消置顶，离开后恢复用户偏好
        self._ontop_policy_timer = QTimer(self)
        self._ontop_policy_timer.timeout.connect(self._refresh_ontop_policy)
        self._ontop_policy_timer.start(1000)

        # 启动后按真实内容重排一次，避免初始 sizeHint 虚高撑出底部留白
        QTimer.singleShot(120, self._macro_relayout)

        # 本地到点归档提醒：02:30 / 11:30 / 15:00 各弹一次窗
        self._remind_last_day = ""
        # 息屏守护：交易中常亮；休市宽限 15 分钟后恢复自动关屏
        self._screen_guard_off_dt = None
        self._screen_guard_mode = None

    def check_local_reminder(self, now):
        hhmm = now.strftime("%H:%M")
        day = now.strftime("%Y-%m-%d")
        if hhmm in ("02:30", "11:30", "15:00") and self._remind_last_day != day + hhmm:
            self._remind_last_day = day + hhmm
            play_remind_sound()
            try:
                dlg = SilentTipDialog("期货成交归档", "到点了，请把本交易时段的成交记录 / 结算单发到对话，助手会解析后追加到台账。")
                dlg.exec_()
            except Exception as e:
                log_error(e, "LocalReminder")

    def init_workers(self):
        # (属性前缀, 构造器, 构造参数, 信号名, 回调方法名)
        quote_specs = [
            ("ag", CommodityQuoteWorker, ("沪银", "多源实时聚合", lambda: getattr(self, "ag_contract", "")), "data_fetched", "on_silver_data_updated"),
            ("au", CommodityQuoteWorker, ("沪金", "多源实时聚合"), "data_fetched", "on_gold_data_updated"),
            ("xau", CommodityQuoteWorker, ("伦敦金", "国际实时聚合"), "data_fetched", "on_xau_data_updated"),
            ("xag", CommodityQuoteWorker, ("伦敦银现", "国际实时聚合"), "data_fetched", "on_xag_data_updated"),
            ("iau", CommodityQuoteWorker, ("IAU", "美股实时聚合"), "data_fetched", "on_iau_data_updated"),
            ("slv", CommodityQuoteWorker, ("SLV", "美股实时聚合"), "data_fetched", "on_slv_data_updated"),
            ("btc", CommodityQuoteWorker, ("比特币", "加密货币实时聚合"), "data_fetched", "on_btc_data_updated"),
            ("macro", MacroDataWorker, (), "results_fetched", "on_macro_results_updated"),
            ("td", TrendDownWorker, (lambda: getattr(self, "ag_contract", ""),), "trend_down_fetched", "on_trend_down_fetched"),
        ]
        for attr, ctor, args, sig, cb in quote_specs:
            worker = ctor(*args)
            thread = QThread()
            worker.moveToThread(thread)
            thread.started.connect(worker.run)
            getattr(worker, sig).connect(getattr(self, cb))
            thread.start()
            self._qthread_pairs.append((worker, thread))
            setattr(self, attr + "_worker", worker)
            setattr(self, attr + "_thread", thread)

        # 持仓：后台定时拉取 Google 台账「最近10日持仓」，数据在子线程更新、主线程渲染时读取
        self._pos_thread = threading.Thread(target=self._pos_poll_loop, daemon=True)
        self._pos_thread.start()

    def _pos_poll_loop(self):
        pos_snap = None
        fund_snap = None

        def _fetch_pos():
            pos = fetch_positions()
            try:
                comm = fetch_commission_per_side()
                pos["buy_one"] = comm["buy_one"]
                pos["sell_one"] = comm["sell_one"]
                pos["commission"] = (comm["buy_one"] or 0.0) + (comm["sell_one"] or 0.0)
            except Exception:
                pos["commission"] = None
                pos["buy_one"] = None
                pos["sell_one"] = None
            return pos

        while True:
            if self._pos_stop_evt.is_set():
                return
            # 持仓/资金/成交/备忘四路并发拉取，单路异常独立隔离；整轮再兜底一层，避免未预期异常打死轮询线程
            try:
                ex = self._pos_executor
                f_pos = ex.submit(_fetch_pos)
                f_fund = ex.submit(fetch_fund)
                f_deals = ex.submit(fetch_deal_records)
                f_memos = ex.submit(fetch_memos)

                try:
                    pos = f_pos.result()
                    with self._pos_lock:
                        self.remote_pos = pos
                    pos_snap = {"lots": pos["lots"], "side": pos["side"],
                                "avg_price": pos["avg_price"], "rows": pos["rows"],
                                "pnl": pos.get("pnl"), "margin": pos.get("margin"),
                                "commission": pos.get("commission"),
                                "buy_one": pos.get("buy_one"),
                                "sell_one": pos.get("sell_one"),
                                "history": pos.get("history", [])}
                except Exception as e:
                    log_error(e, "PosPoll")
                try:
                    fund = f_fund.result()
                    with self._pos_lock:
                        self.remote_fund = fund
                    fund_snap = {"equity": fund["equity"], "available": fund["available"],
                                 "margin": fund["margin"], "risk": fund["risk"]}
                except Exception as e:
                    log_error(e, "FundPoll")
                try:
                    deals = f_deals.result()
                    with self._pos_lock:
                        self.remote_deals = deals
                        if deals:
                            # 跟随当前持仓合约：优先最近一笔卖腿（卖开）合约，否则最新一笔合约
                            cur = next((d[0] for d in deals if d[4] == "卖"), deals[0][0])
                            self.ag_contract = _normalize_ag_contract(cur)
                except Exception as e:
                    log_error(e, "DealsPoll")
                try:
                    cloud_memos = f_memos.result()
                    with self._memo_lock:
                        if not self._memo_dirty:
                            self.remote_memos = cloud_memos
                except Exception as e:
                    log_error(e, "MemoPoll")

                self._save_snapshot(pos_snap, fund_snap)
            except Exception as e:
                log_error(e, "PosPollLoop")
            if self._pos_stop_evt.wait(60):
                return

    def _save_snapshot(self, pos_snap, fund_snap):
        """持仓/资金快照合并一次读写 config.json；内容未变则不落盘。"""
        try:
            with _cfg_lock:
                old = _load_cfg()
                changed = False
                if pos_snap is not None:
                    if old.get("pos_snapshot") != pos_snap:
                        old["pos_snapshot"] = pos_snap
                        changed = True
                if fund_snap is not None:
                    if old.get("fund_snapshot") != fund_snap:
                        old["fund_snapshot"] = fund_snap
                        changed = True
                if changed:
                    _save_cfg(old)
        except Exception as e:
            log_error(e, "_save_snapshot")

    # 收盘时点 -> 下一收盘时点（全程挂到下次收盘；15:00 段跨午夜到次日02:30）
    SLOT_START_MIN = {"02:30": 150, "10:15": 615, "11:30": 690, "15:00": 900}
    REF_SAVE_WINDOW_MIN = 3
    # 面板五时点价格快照（沪银/伦敦银）
    SNAP_SLOTS = list(_LOGIC_SNAP_SLOTS)

    def _save_refs(self, cfg_key, refs):
        """把分段基准合并写入 config.json，其余键保留。"""
        try:
            with _cfg_lock:
                old = _load_cfg()
                old[cfg_key] = refs
                _save_cfg(old)
        except Exception as e:
            log_error(e, "_update_refs")

    def _update_refs(self, refs, live, data_obj, cfg_key, now, kind, symbol):
        """各收盘时点后短窗口内用实时价存基准；超窗/漏抓则起兜底线程拉新浪分钟线补。15:00段跨午夜兼容前一天。"""
        try:
            hhmm = now.strftime("%H:%M")
            day = now.strftime("%Y-%m-%d")
            prev_day = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            slot = self._ref_slot_now(hhmm)
            if not slot:
                return
            # 周末非加密货币休市：不补抓/不落新基准，缺失槽位前向沿用上一交易日
            if kind != "crypto" and now.weekday() >= 5:
                return
            now_min = now.hour * 60 + now.minute
            start_min = self.SLOT_START_MIN.get(slot, 0)
            if slot == "15:00":
                in_window = now_min >= start_min and now_min - start_min <= self.REF_SAVE_WINDOW_MIN
            else:
                in_window = start_min <= now_min <= start_min + self.REF_SAVE_WINDOW_MIN
            # 实时窗口内：加密货币无分钟线，用现价落存；内盘/外盘有分钟线，不用实时价冒充收盘，
            # 交兜底线程拉该时点分钟线收盘价，避免外盘现货报价偏离收盘写成脏基准。
            if in_window and live and kind == "crypto":
                price = safe_float((data_obj or {}).get("price", 0), 0.0)
                refs_snapshot, do_save = None, False
                with self._refs_lock:
                    cur = refs.get(slot)
                    if self._ref_date_fresh(slot, cur, day, prev_day, hhmm):
                        return
                    if price > 0 and not self._ref_is_stale_prev(data_obj) \
                            and not self._ref_price_out_of_range(data_obj, price) \
                            and not self._ref_price_anomaly(refs, price, kind):
                        refs[slot] = {"date": day, "price": price}
                        refs_snapshot = dict(refs)
                        do_save = True
                if do_save:
                    self._save_refs(cfg_key, refs_snapshot)
                    self._record_close_to_sheet(cfg_key, slot, day, price)
                return
            # 缺基准：冷却后走兜底拉新浪分钟线/分时补该时点收盘价
            self._schedule_ref_fallback(refs, cfg_key, kind, symbol, slot, day, now)
        except Exception as e:
            log_error(e, "_schedule_ref_fallback")

    _REF_ATTR = {"xag_refs": "xag_refs", "xau_refs": "xau_refs", "ag_refs": "ag_refs", "au_refs": "au_refs", "btc_refs": "btc_refs"}
    _REF_NAME = {"ag_refs": "沪银", "au_refs": "沪金主力(AU0)", "xau_refs": "伦敦金(XAUUSD)", "xag_refs": "伦敦银现(AGUSDO)", "btc_refs": "比特币(BTCUSD)"}

    def _schedule_ref_fallback(self, refs, cfg_key, kind, symbol, slot, day, now):
        """兜底补抓：冷却 30 秒，独立线程拉新浪分钟线，取该 slot 收盘价回写。"""
        try:
            last = getattr(self, "_ref_fallback_last", {})
            key = "%s:%s" % (cfg_key, slot)
            last_ts = last.get(key, 0)
            if now.timestamp() - last_ts < 30:
                return
            last[key] = now.timestamp()
            self._ref_fallback_last = last
            self._spawn_aux("fallback:" + key, self._ref_fallback_worker,
                            (cfg_key, kind, symbol, slot, day))
        except Exception as e:
            log_error(e, "RefFallback")

    def _spawn_aux(self, key, target, args):
        """拉起短命兜底/落存线程；同 key 已有存活线程则跳过，结束后自动从登记移除。"""
        with self._aux_lock:
            old = self._aux_threads.get(key)
            if old is not None and old.is_alive():
                return

        def _cleanup():
            try:
                target(*args)
            finally:
                with self._aux_lock:
                    if self._aux_threads.get(key) is t:
                        self._aux_threads.pop(key, None)

        t = threading.Thread(target=_cleanup, daemon=True)
        with self._aux_lock:
            self._aux_threads[key] = t
        t.start()

    def _ref_fallback_worker(self, cfg_key, kind, symbol, slot, day):
        # 加密货币无分钟线兜底，仅靠实时窗口落存
        if kind == "crypto":
            return
        # 周末休市：兜底线程不回写休市残留价
        if now_cn().weekday() >= 5:
            return
        prev_day = (now_cn() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        # 复核窗口 10 分钟：目标分钟线生成前反复等待，生成后用确认价纠正未确认存值；
        # 窗口内 20 次 × 30s 轮询。
        for _attempt in range(20):
            price = 0.0
            try:
                price = self._fetch_slot_close(kind, symbol, slot, day)
            except Exception:
                price = 0.0
            if price > 0:
                try:
                    refs = getattr(self, self._REF_ATTR[cfg_key], {})  # 取最新 dict，不用启动早期的旧引用
                    refs_snapshot, do_save = None, False
                    with self._refs_lock:
                        cur = refs.get(slot)
                        cur_price = safe_float(cur.get("price", 0), 0.0) if isinstance(cur, dict) else 0.0
                        _hhmm = now_cn().strftime("%H:%M")
                        fresh = self._ref_date_fresh(slot, cur, day, prev_day, _hhmm) and cur_price > 0
                        age = _logic_slot_minutes_elapsed(slot, _hhmm)
                        needs = _logic_slot_price_needs_review(cur_price, price, age)
                        if fresh and not needs:
                            return  # 已有当日基准，确认价吻合或已出复核窗口，不覆盖
                        # 分钟线确认价偏离超容差 → 视为未确认存值/脏价，用确认价纠正
                        if not self._ref_price_anomaly(refs, price, kind):
                            refs[slot] = {"date": day, "price": price}
                            refs_snapshot = dict(refs)
                            do_save = True
                    if do_save:
                        self._save_refs(cfg_key, refs_snapshot)
                        self._record_close_to_sheet(cfg_key, slot, day, price)
                except Exception as e:
                    log_error(e, "_record_close_worker")
                return
            time.sleep(30)

    def _record_close_to_sheet(self, cfg_key, slot, day, price):
        """收盘基准落存后，独立线程把 日期/时点/品种/收盘价 追加到 Google 台账收盘基准表。"""
        try:
            self._spawn_aux("record:%s:%s:%s" % (cfg_key, slot, day),
                            self._record_close_worker, (cfg_key, slot, day, price))
        except Exception as e:
            log_error(e, "_record_close_to_sheet")

    def _record_close_worker(self, cfg_key, slot, day, price):
        try:
            name = self._REF_NAME.get(cfg_key, cfg_key)
            date_compact = day.replace("-", "")
            try:
                titles = _gcp_list_sheets()
                if CLOSE_SHEET not in titles:
                    _gcp_add_sheet(CLOSE_SHEET)
                    _gcp_append_rows(CLOSE_SHEET, [CLOSE_SHEET_HEADER])
            except Exception as e:
                log_error(e, "_record_close_worker")
            exist = set()
            vals = []
            try:
                vals = _gcp_read_cached(CLOSE_SHEET, "A:D") or []
                for r in vals:
                    if len(r) >= 3:
                        exist.add((str(r[0]), str(r[1]), str(r[2])))
            except Exception:
                vals = []
            if not vals:
                try:
                    _gcp_append_rows(CLOSE_SHEET, [CLOSE_SHEET_HEADER])
                except Exception as e:
                    log_error(e, "worker")
            if (date_compact, slot, name) in exist:
                return
            _gcp_append_rows(CLOSE_SHEET, [[date_compact, slot, name, round(float(price), 3)]])
        except Exception as e:
            log_error(e, "worker")

    def _sync_refs_from_sheet(self):
        """启动时后台从 Google 台账收盘基准表回填各品种最新基准，开机即见云端已记的收盘价。"""
        def worker():
            try:
                vals = _gcp_read_cached(CLOSE_SHEET, "A:D") or []
                name_to_key = {v: k for k, v in self._REF_NAME.items()}
                latest = {}
                for r in vals:
                    if len(r) < 4:
                        continue
                    dc = str(r[0]).strip()
                    slot = str(r[1]).strip()
                    name = str(r[2]).strip()
                    price = safe_float(r[3], 0.0)
                    if price <= 0 or not dc or not slot:
                        continue
                    cfg = name_to_key.get(name)
                    if not cfg:
                        continue
                    cur = latest.get(cfg)
                    if cur is None or (dc, slot) > (cur[0], cur[1]):
                        latest[cfg] = (dc, slot, price)
                for cfg, (dc, slot, price) in latest.items():
                    # 周末内外盘休市：云端残留旧口径/休市价不回填，缺失槽位由面板前向填充（加密货币 7×24 照常）
                    if cfg != "btc_refs" and now_cn().weekday() >= 5:
                        continue
                    refs = getattr(self, self._REF_ATTR[cfg], {})
                    if not isinstance(refs, dict):
                        continue
                    _today = now_cn().strftime("%Y-%m-%d")
                    _prev = (now_cn() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                    day_dash = "%s-%s-%s" % (dc[:4], dc[4:6], dc[6:8]) if len(dc) == 8 else dc
                    refs_snapshot, do_save = None, False
                    with self._refs_lock:
                        cur = refs.get(slot)
                        # 本地已有新鲜基准（含 15:00 段跨午夜沿用昨日），不被云端回填覆盖
                        _hhmm = now_cn().strftime("%H:%M")
                        if cur and self._ref_date_fresh(slot, cur, _today, _prev, _hhmm):
                            continue
                        refs[slot] = {"date": day_dash, "price": price}
                        refs_snapshot = dict(refs)
                        do_save = True
                    if do_save:
                        self._save_refs(cfg, refs_snapshot)
            except Exception as e:
                log_error(e, "RefBackfill")
        # 纳入 aux 登记：同 key 去重、退出时 join、结束自动移除，避免网慢时挂多个回填线程
        self._spawn_aux("refs:cloud", worker, ())

    def _maybe_sync_refs_cloud(self, now):
        """运行中每隔 10 分钟从云端收盘基准表 + 仓库快照 CSV 回填本地缺失/过期基准（开机已拉过一次）。"""
        last = getattr(self, "_ref_cloud_sync_last", 0)
        if now.timestamp() - last < 600:
            return
        self._ref_cloud_sync_last = now.timestamp()
        try:
            self._sync_refs_from_sheet()
        except Exception as e:
            log_error(e, "_sync_refs_from_sheet")
        try:
            self._sync_snapshot_csv()
        except Exception as e:
            log_error(e, "_sync_snapshot_csv")

    def _sync_snapshot_csv(self):
        """从 GitHub 仓库快照 CSV 回填五时点缺失价格（Actions 远程到点落盘，本地只读回填）。"""
        import csv as _csv
        import io as _io
        try:
            url = ("https://raw.githubusercontent.com/wangr1200/"
                   "Stock-Market-and-Silver-Futures-Calendar-Clock/data/data/snapshots.csv")
            resp = http().get(url, headers=_SINA_HEADERS, timeout=10)
            if resp.status_code != 200:
                return
            now = now_cn()
            day = now.strftime("%Y-%m-%d")
            prev = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            hhmm = now.strftime("%H:%M")
            # 周末外盘休市，不回填空缺/残留槽位
            if now.weekday() >= 5:
                return
            refs_map = {"XAG": self.xag_refs, "XAU": self.xau_refs}
            for row in _csv.reader(_io.StringIO(resp.text)):
                if len(row) < 4:
                    continue
                d, slot, sym, price_s = row[0].strip(), row[1].strip(), row[2].strip(), row[3].strip()
                refs = refs_map.get(sym)
                if refs is None or d not in (day, prev):
                    continue
                price = safe_float(price_s, 0.0)
                if price <= 0:
                    continue
                with self._refs_lock:
                    cur = refs.get(slot)
                    if self._ref_date_fresh(slot, cur, day, prev, hhmm):
                        continue
                    refs[slot] = {"date": d, "price": price}
        except Exception as e:
            log_error(e, "_sync_snapshot_csv")

    def _fetch_slot_close(self, kind, symbol, slot, day):
        """从新浪当日分钟线(期货)或分时(外盘)取 slot 时点收盘价；取不到返回 0。"""
        try:
            if kind == "crypto":
                return 0.0  # 加密货币无分钟线兜底，仅靠实时窗口落存
            if kind == "futures":
                url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%%20_%s=/InnerFuturesNewService.getFewMinLine?symbol=%s&type=1" % (symbol, symbol))
                resp = http().get(url, headers=_SINA_HEADERS, proxies=_SINA_PROXIES, timeout=T_SINA)
                m = re.search(r"\[.*\]", resp.text, re.S)
                if not m:
                    return 0.0
                arr = json.loads(m.group(0))
                bars = []
                for row in arr:
                    d = str(row.get("d", ""))
                    if d[:10] != day:
                        continue
                    bars.append((d[11:16], safe_float(row.get("c", 0), 0.0)))
                p = _logic_pick_slot_close(slot, bars)
                return p if p is not None else 0.0
            else:
                # 外盘基准与弹窗/用户看图同口径：优先全球期货现货全天分时（XAG/XAU），
                # 覆盖全天且报价与现货白银图一致；取不到再回退外汇现货 fx 1 分钟线收盘。
                url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%%20_%s=/GlobalFuturesService.getGlobalFuturesMinLine?symbol=%s" % (symbol, symbol))
                try:
                    resp = http().get(url, headers=_SINA_HEADERS, proxies=_SINA_PROXIES, timeout=T_SINA)
                    m = re.search(r"\((\{.*\})\)", resp.text, re.S)
                    if m:
                        obj = json.loads(m.group(1))
                        rows = obj.get("minLine_1d") or []
                        bars = []
                        for row in rows:
                            if len(row) >= 10:
                                t, p = row[4], row[1]
                            elif len(row) >= 6:
                                t, p = row[0], row[1]
                            else:
                                continue
                            bars.append((str(t), safe_float(p, 0.0)))
                        p = _logic_pick_slot_close(slot, bars)
                        if p is not None:
                            return p
                except Exception:
                    pass
                # 回退：外汇现货 fx 1 分钟线收盘价（c）
                fx_map = {"XAG": "fx_sxagusd", "XAU": "fx_sxauusd"}
                fx_sym = fx_map.get(symbol, "fx_sxagusd")
                fx_url = ("https://vip.stock.finance.sina.com.cn/forex/api/jsonp.php/var%%20t1=/"
                          "NewForexService.getMinKline?symbol=%s&scale=1&datalen=240" % fx_sym)
                try:
                    resp = http().get(fx_url, headers=_SINA_HEADERS, proxies=_SINA_PROXIES, timeout=T_SINA)
                    if "(" in resp.text:
                        body = resp.text.split("(", 1)[1].rsplit(")", 1)[0]
                        parsed = json.loads(body)
                        arr = parsed.get("result", {}).get("data", []) if isinstance(parsed, dict) else parsed
                        bars = []
                        for row in (arr or []):
                            if isinstance(row, dict):
                                t = str(row.get("d", ""))
                                bars.append((t[11:16], safe_float(row.get("c", 0), 0.0)))
                        p = _logic_pick_slot_close(slot, bars)
                        if p is not None:
                            return p
                except Exception:
                    pass
                return 0.0
        except Exception:
            return 0.0

    # ------------------------------------------------ 休市参考价（盘外 24h 金价顶位）
    CLOSED_REF_REFRESH_SEC = 60
    # Gate 与新浪日线都在墙外，2.5s 的行情超时连 TLS 握手都过不去，这里单独放宽
    T_CLOSED_REF = 8.0

    def _get_json(self, url, params, headers, timeout):
        """带一次重试的 JSON 拉取：Gate 走境外线路常被掐 TLS 握手（SSLEOF），单发会误报拉取失败。"""
        last = None
        for _ in range(2):
            try:
                return http().get(url, params=params,
                                  headers=dict(headers, Connection="close"),
                                  proxies=_SINA_PROXIES, timeout=timeout).json()
            except Exception as e:
                last = e
        raise last

    def _fetch_closed_ref_sync(self):
        """取盘外参考金价：Gate XAUT/USDT 成交价 + 新浪在岸汇率，折算人民币元/克；失败返回 None。

        XAUT（Tether Gold）是 1 金衡盎司实物金凭证，周末/节假日仍 24h 撮合，成交量比 PAXG 大六倍，是休市期间还能变动的公开价。
        它属于代币成交价，只给界面看，不写快照、不进基准、不碰台账。"""
        try:
            tk = self._get_json("https://api.gateio.ws/api/v4/spot/tickers",
                                {"currency_pair": "XAUT_USDT"},
                                {"User-Agent": "Mozilla/5.0"}, self.T_CLOSED_REF)
            usd = 0.0
            if isinstance(tk, list) and tk:
                usd = safe_float((tk[0] or {}).get("last"), 0.0)
            fx = 0.0
            resp = http().get("https://hq.sinajs.cn/list=fx_susdcny",
                              headers=_SINA_HEADERS, proxies=_SINA_PROXIES, timeout=T_SINA)
            m = re.search(r'"([^"]*)"', resp.text or "")
            if m:
                cols = m.group(1).split(",")
                if len(cols) > 1:
                    fx = safe_float(cols[1], 0.0)
            if usd <= 0 or fx <= 0:
                return None
            return {"usd": usd, "fx": fx, "src": "Gate XAUT",
                    "when": now_cn().strftime("%m-%d %H:%M")}
        except Exception as e:
            log_error(e, "ClosedRefFetch")
            return None

    def _maybe_refresh_closed_ref(self, now):
        """休市期间按 CLOSED_REF_REFRESH_SEC 节流后台拉一次参考价；盘内直接跳过。"""
        try:
            if not _logic_closed_ref_needed(now.weekday(), self._is_market_holiday(now.date(), "AG")):
                return
            if getattr(self, "_closed_ref_busy", False):
                return
            if time.time() - float(getattr(self, "_closed_ref_ts", 0) or 0) < self.CLOSED_REF_REFRESH_SEC:
                return
        except Exception:
            return
        self._closed_ref_ts = time.time()  # 先占时间戳，避免定时器密集重复起线程
        self._closed_ref_busy = True

        def _run():
            try:
                d = self._fetch_closed_ref_sync()
                if d:
                    self._closed_ref = d
            except Exception:
                pass
            finally:
                self._closed_ref_busy = False

        threading.Thread(target=_run, daemon=True).start()

    # 金银比一天刷一次就够：金价 60s 一刷，比值只在有新的日线收盘时才该变
    RATIO_RETRY_SEC = 1800

    def _fetch_kline_rows(self, symbol):
        """新浪外盘日线（XAU/XAG），返回 list[dict]；失败返回 []。"""
        url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20t=/"
               "GlobalFuturesService.getGlobalFuturesDailyKLine")
        try:
            resp = http().get(url, params={"symbol": symbol}, headers=_SINA_HEADERS,
                              proxies=_SINA_PROXIES, timeout=self.T_CLOSED_REF)
            txt = resp.text or ""
            i, j = txt.find("["), txt.rfind("]")
            if i < 0 or j <= i:
                return []
            data = json.loads(txt[i:j + 1])
            return data if isinstance(data, list) else []
        except Exception as e:
            log_error(e, "RatioKlineFetch")
            return []

    def _fetch_ratio_sync(self):
        """休市用的金银比：取金银最近同一交易日收盘相除，返回 {ratio, asof, day} 或 None。"""
        ratio, asof = _logic_ratio_with_asof(self._fetch_kline_rows("XAU"),
                                             self._fetch_kline_rows("XAG"))
        if not ratio or not asof:
            return None
        return {"ratio": ratio, "asof": asof, "day": now_cn().strftime("%Y-%m-%d")}

    def _maybe_refresh_ratio(self, now):
        """休市期间每天刷一次金银比并记下对应的日线日期；盘内跳过。"""
        try:
            if not _logic_closed_ref_needed(now.weekday(), self._is_market_holiday(now.date(), "AG")):
                return
            if getattr(self, "_ratio_busy", False):
                return
            _cache = getattr(self, "_ratio_cache", None) or {}
            if _cache.get("ratio") and _cache.get("day") == now.strftime("%Y-%m-%d"):
                return
            if time.time() - float(getattr(self, "_ratio_ts", 0) or 0) < self.RATIO_RETRY_SEC:
                return
        except Exception:
            return
        self._ratio_ts = time.time()  # 先占时间戳，失败也不当天反复重打
        self._ratio_busy = True

        def _run():
            try:
                d = self._fetch_ratio_sync()
                if d:
                    self._ratio_cache = d
            except Exception:
                pass
            finally:
                self._ratio_busy = False

        threading.Thread(target=_run, daemon=True).start()

    def _fetch_gold_candles(self):
        """Gate XAUT/USDT 5 分钟 K 线（最近约 83 小时），用于回补休市日各时点金价，也够回看上一交易日；失败返回 []。"""
        try:
            data = self._get_json("https://api.gateio.ws/api/v4/spot/candlesticks",
                                  {"currency_pair": "XAUT_USDT", "interval": "5m", "limit": 1000},
                                  {"User-Agent": "Mozilla/5.0"}, self.T_CLOSED_REF)
            return data if isinstance(data, list) else []
        except Exception as e:
            log_error(e, "RefSlotCandles")
            return []

    def _ref_slot_file(self):
        return os.path.join(CONFIG_DIR, "ref_slots.json")

    def _load_ref_slot_book(self):
        """读已落盘的时点价本子：{day, gold, ag, prev:{day,gold,ag}}，供跨天/重启后取上一交易日占位值。"""
        try:
            with open(self._ref_slot_file(), "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _save_ref_slot_book(self, day, gold, ag, prev=None):
        """落盘当天各时点金/银价；prev 不传时自动沿用（或换天时把前一天整本腾到 prev）。"""
        try:
            cur = self._load_ref_slot_book()
            if prev is None:
                prev = cur.get("prev") or {}
                if cur.get("day") and cur.get("day") != day and cur.get("gold"):
                    prev = {"day": cur.get("day"), "gold": cur.get("gold") or {}, "ag": cur.get("ag") or {}}
            data = {"day": day, "gold": dict(gold or {}), "ag": dict(ag or {}), "prev": prev or {}}
            path = self._ref_slot_file()
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, path)
        except Exception as e:
            log_error(e, "RefSlotSave")

    def _fill_ref_slots(self, now):
        """休市日把已到时点的金价补进快照格：金取 XAUT 该时点开盘价折元/克，银 = 金 ÷ 金银比。"""
        _today = now.strftime("%Y-%m-%d")
        _store = getattr(self, "_ref_slot_vals", None) or {}
        if _store.get("day") != _today:
            _store = {"day": _today, "usd": {}, "fx": 0.0}
        _fx = float((getattr(self, "_closed_ref", None) or {}).get("fx") or 0) or _store.get("fx") or 0.0
        _need = [s for s in self.SNAP_SLOTS
                 if _logic_slot_passed(s, now.strftime("%H:%M")) and s not in (_store.get("usd") or {})]
        if not _need:
            return
        _rows = self._fetch_gold_candles()
        if not _rows:
            return
        _usd = dict(_store.get("usd") or {})
        for s in _need:
            v = _logic_candle_open_at(_rows, _today, s)
            if v:
                _usd[s] = v
        _store.update({"day": _today, "usd": _usd, "fx": _fx})
        self._ref_slot_vals = _store
        try:
            _g, _a, _r, _asof = self._ref_slot_now_values()[:4]
            _book = self._load_ref_slot_book()
            _prev = _book.get("prev") or {}
            try:
                _pd = _logic_prev_trading_day(now.date(), lambda d: self._is_market_holiday(d, "AG"))
            except Exception:
                _pd = None
            _pd_s = _pd.strftime("%Y-%m-%d") if _pd else ""
            if _pd_s and (_prev.get("day") != _pd_s or not _prev.get("gold")):
                # 本子还没有上一交易日的价：按 K 线回补一次（金取该时点开盘价，银用当日金银比推算）
                _pg, _pa = {}, {}
                for s in self.SNAP_SLOTS:
                    u = _logic_candle_open_at(_rows, _pd_s, s) if _pd_s else 0
                    g = _logic_cny_per_gram(u, _fx) if u else 0
                    if g:
                        _pg[s] = g
                        a = _logic_ratio_implied_cny_per_gram(g, _r)
                        if a:
                            _pa[s] = a
                if _pg:
                    _prev = {"day": _pd_s, "gold": _pg, "ag": _pa}
            if _g:
                self._save_ref_slot_book(_today, _g, _a, _prev)
        except Exception as e:
            log_error(e, "RefSlotSave")

    def _maybe_fill_ref_slots(self, now):
        """休市日按 60 秒节流，把还没补的时点价补上；盘内不跑（盘内银格本来就有成交价）。"""
        try:
            if not _logic_closed_ref_needed(now.weekday(), self._is_market_holiday(now.date(), "AG")):
                return
            if not (getattr(self, "_closed_ref", None) or {}):
                return
            if getattr(self, "_ref_slot_busy", False):
                return
            if time.time() - float(getattr(self, "_ref_slot_ts", 0) or 0) < self.CLOSED_REF_REFRESH_SEC:
                return
        except Exception:
            return
        self._ref_slot_ts = time.time()
        self._ref_slot_busy = True

        def _run():
            try:
                self._fill_ref_slots(now)
            except Exception as e:
                log_error(e, "RefSlotFill")
            finally:
                self._ref_slot_busy = False

        threading.Thread(target=_run, daemon=True).start()

    def _ref_slot_now_values(self):
        """当前时点应显示的金/银（元/克）字典，供快照格渲染；含金银比与收盘日。"""
        _store = getattr(self, "_ref_slot_vals", None) or {}
        _usd = _store.get("usd") or {}
        _fx = float(_store.get("fx") or 0) or float(
            (getattr(self, "_closed_ref", None) or {}).get("fx") or 0)
        _rc = getattr(self, "_ratio_cache", None) or {}
        _ratio = _rc.get("ratio") or 0
        _asof = str(_rc.get("asof") or "")
        if not _ratio:
            _ratio = _logic_gold_silver_ratio(
                (getattr(self, "xau_data", {}) or {}).get("price"),
                (getattr(self, "xag_data", {}) or {}).get("price")) or 0
        if _ratio and not _asof:
            # 比值不是从日线缓存来的，就按休市日历回推最近交易日，别让说明失去出处
            try:
                _ptd = _logic_prev_trading_day(now_cn().date(),
                                               lambda d: self._is_market_holiday(d, "AG"))
                _asof = _ptd.strftime("%m-%d") if _ptd else ""
            except Exception:
                _asof = ""
        _gold, _ag = {}, {}
        for s, u in _usd.items():
            g = _logic_cny_per_gram(u, _fx)
            if g:
                _gold[s] = g
                a = _logic_ratio_implied_cny_per_gram(g, _ratio)
                if a:
                    _ag[s] = a
        # 上一交易日整本（金/银 元每克）用于未到点的格占位，到点再用当天值替换
        _prev = (self._load_ref_slot_book().get("prev") or {})
        return (_gold, _ag, _ratio, _asof,
                dict(_prev.get("gold") or {}), dict(_prev.get("ag") or {}),
                str(_prev.get("day") or ""))

    def _ref_slot_now(self, hhmm):
        try:
            _wd = now_cn().weekday()
        except Exception:
            _wd = -1
        return _logic_ref_slot_now(hhmm, _wd)

    def _ref_date_fresh(self, slot, cur, day, prev_day, hhmm=None):
        """基准日期是否仍有效：15:00 段跨午夜凌晨可沿用昨日；02:30 段跨到周日/次日凌晨可沿用前一交易日。"""
        if not cur:
            return False
        d = str(cur.get("date", ""))
        if slot == "15:00":
            # 当天收盘后(hhmm>=15:00)本地仍是昨日日期，说明今日收盘未入本地，应允许云端今日值回填
            if hhmm is not None and hhmm >= "15:00":
                return d == day
            return d in (day, prev_day)
        if slot == "02:30":
            return d in (day, prev_day)
        return d == day

    def _ref_price_anomaly(self, refs, price, kind):
        """新落存价与当日已有各时段基准偏离都超阈值，判为脏价/残留旧价，不予采信。"""
        try:
            base = [safe_float(v.get("price", 0), 0.0) for v in (refs or {}).values()
                    if isinstance(v, dict)]
            base = [b for b in base if b > 0]
            if not base:
                return False
            threshold = 0.10 if kind == "crypto" else 0.03
            return all(abs(price - b) / b > threshold for b in base)
        except Exception:
            return False

    def _ref_price_out_of_range(self, data_obj, price):
        """现价串出当日 high/low 合理区间（留 0.3% 容差），判为字段串位脏价，不落存。"""
        try:
            hi = safe_float((data_obj or {}).get("high", 0), 0.0)
            lo = safe_float((data_obj or {}).get("low", 0), 0.0)
            if price <= 0 or hi <= 0 or lo <= 0:
                return False
            tol = 0.003
            return price < lo * (1 - tol) or price > hi * (1 + tol)
        except Exception:
            return False

    def _ref_is_stale_prev(self, data_obj):
        """现价与反推昨收几乎相等，判为行情未刷新的残留昨收，不落存为基准。"""
        try:
            price = safe_float((data_obj or {}).get("price", 0), 0.0)
            chg = safe_float((data_obj or {}).get("change", 0), 0.0)
            prev = price - chg
            if price <= 0 or prev <= 0:
                return False
            return abs(price - prev) / prev < 0.0005
        except Exception:
            return False

    def _collect_snapshots(self, refs, cfg_key, kind, symbol, data_obj, now):
        """采集当天五时点价格快照：只认目标时点分钟线收盘价；分钟线未生成则不落存（格内显 --），
        由兜底线程在确认生成后补存/复核纠正。落本地+云端。"""
        try:
            # 周末内外盘均休市，不补抓历史槽位（避免定格价/旧连续合约/休市残留价污染基准），缺失槽位面板前向填充
            if now.weekday() >= 5:
                return
            day = now.strftime("%Y-%m-%d")
            prev_day = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            hhmm = now.strftime("%H:%M")
            now_min = now.hour * 60 + now.minute
            for slot in self.SNAP_SLOTS:
                cur = refs.get(slot)
                if self._ref_date_fresh(slot, cur, day, prev_day, hhmm):
                    continue
                slot_min = int(slot[:2]) * 60 + int(slot[3:5])
                if now_min < slot_min:
                    continue
                price = 0.0
                try:
                    price = self._fetch_slot_close(kind, symbol, slot, day)
                except Exception:
                    price = 0.0
                # 目标分钟线未确认生成：不拿前一根/实时价冒充，留空待兜底复核
                if price <= 0:
                    continue
                if self._ref_price_anomaly(refs, price, kind):
                    continue
                with self._refs_lock:
                    refs[slot] = {"date": day, "price": price}
                    snap = dict(refs)
                self._save_refs(cfg_key, snap)
                self._record_close_to_sheet(cfg_key, slot, day, price)
        except Exception as e:
            log_error(e, "_collect_snapshots")

    def update_xag_refs(self, now):
        self._update_refs(self.xag_refs, getattr(self, "xag_live", False), getattr(self, "xag_data", {}), "xag_refs", now, "global", "XAG")

    def update_xau_refs(self, now):
        self._update_refs(self.xau_refs, getattr(self, "xau_live", False), getattr(self, "xau_data", {}), "xau_refs", now, "global", "XAU")

    def _position_ag_contract(self, data_obj=None):
        """基准/快照取数合约：优先实时行情带回的合约，回退主表标签 ag_contract；
        只有具体合约 AGxxxx 才采信，主力连续 AG0/占位不可信，返回 None 让本次采集跳过。"""
        raw = ""
        if data_obj and data_obj.get("contract"):
            raw = data_obj["contract"]
        elif getattr(self, "ag_contract", ""):
            raw = self.ag_contract
        c = _normalize_ag_contract(raw, "")
        return c if re.match(r"^AG\d{4}$", c) else None

    def update_ag_refs(self, now):
        ag_sym = self._position_ag_contract(getattr(self, "silver_data", {}))
        if not ag_sym:
            return
        self._update_refs(self.ag_refs, getattr(self, "ag_live", False), getattr(self, "silver_data", {}), "ag_refs", now, "futures", ag_sym)

    def update_au_refs(self, now):
        self._update_refs(self.au_refs, getattr(self, "au_live", False), getattr(self, "gold_data", {}), "au_refs", now, "futures", "AU0")

    def update_btc_refs(self, now):
        btc_data = getattr(self, "btc_data", {})
        btc_live = safe_float(btc_data.get("price", 0), 0.0) > 0
        self._update_refs(self.btc_refs, btc_live, btc_data, "btc_refs", now, "crypto", "BTC")

    def on_macro_toggle(self):
        self.macro_expanded = not getattr(self, "macro_expanded", False)
        self.update_macro_countdown(now_cn())
        QTimer.singleShot(0, self._macro_relayout)

    def _macro_relayout(self):
        try:
            if getattr(self, "is_docked", False):
                return
            # 冷启动时行情 HTML 更新后，布局 sizeHint 缓存尚未刷新；先空跑一次重排激活清缓存，
            # 第二次才能读到各卡真实高度，避免底部行情行被上方卡片盖住（等价手动折叠再展开）
            self._get_expanded_size()
            # 复用 dock 展开那套已验证的几何计算：解锁 -> 重排 -> 按内容真实高度收紧/撑高窗口
            full_w, full_h = self._get_expanded_size()
            # 富文本 board 已按可见行数定高时尊重固定高度；仅未定高时用 sizeHint 兜底，避免残留偏小盖住下方行情行
            if hasattr(self, "macro_board") and self.macro_board.maximumHeight() >= 16777215:
                self.macro_board.setMinimumHeight(self.macro_board.sizeHint().height())
            g = self.geometry()
            self._apply_dock_geometry(g.x(), g.y(), full_w, full_h)
            if hasattr(self, "macro_card"):
                self.macro_card.update()
            if hasattr(self, "container"):
                self.container.update()
            self.update()
        except Exception:
            pass

    def on_macro_link_activated(self, link):
        if link.startswith("macro:"):
            event_name = link.split(":", 1)[1].strip()
            event_info = self.macro_results.get(event_name, "已公布: 数据正在同步中")
            dlg = MacroDetailDialog(event_name, event_info, self)
            dlg.exec_()

    def _session_pnl(self):
        with self._pos_lock:
            deals = list(getattr(self, "remote_deals", []) or [])
        return _session_pnl_groups(deals)

    def _render_sess_board(self):
        groups = self._session_pnl()
        _m = getattr(self, "_th_muted", AR_MUTED)
        if not groups:
            self.sess_board.setText('<span style="color:%s;font-size:11px;">夜盘/日盘收益 --</span>' % _m)
            return
        days = sorted(groups, reverse=True)[:5]
        head = ('<tr>'
                '<td align="left" style="font-size:11px;color:%s;padding:2px 4px;">交易日</td>'
                '<td align="center" style="font-size:11px;color:%s;">夜盘</td>'
                '<td align="center" style="font-size:11px;color:%s;">日盘</td>'
                '</tr>') % (_m, _m, _m)
        rows = []
        for td in days:
            g = groups[td]
            nt = "%.0f" % g["夜盘"] if g["nn"] > 0 else "--"
            dt = "%.0f" % g["日盘"] if g["dn"] > 0 else "--"
            nc = self._pct_color(g["夜盘"], _m)
            dc = self._pct_color(g["日盘"], _m)
            # 只有夜盘腿时标注实际开盘自然日晚，如 12/21 夜盘(12/18晚)；双时段行保持交易日
            if g["nn"] > 0 and g["dn"] == 0:
                tag = _night_session_label(td)
            else:
                tag = "%s/%s" % (td[4:6], td[6:8])
            rows.append('<tr>'
                        '<td align="left" style="font-size:11px;color:%s;padding:2px 4px;">%s</td>'
                        '<td align="center" style="font-size:12px;color:%s;font-weight:bold;">%s</td>'
                        '<td align="center" style="font-size:12px;color:%s;font-weight:bold;">%s</td>'
                        '</tr>' % (_m, tag, nc, nt, dc, dt))
        html = ('<table width="100%%" cellspacing="0" cellpadding="0" style="font-family:Consolas,\'Microsoft YaHei\',sans-serif;margin:3px 0 0 0;">%s%s</table>'
                % (head, "".join(rows)))
        self.sess_board.setText(html)

    def update_fund_board(self):
        try:
            self._render_sess_board()
            with self._pos_lock:
                fund = getattr(self, "remote_fund", None)
                pos = getattr(self, "remote_pos", None)
            if not fund:
                self.fund_board.setText('<span style="color:%s;font-size:12px;">权益 --　|　可用 --　|　使用率 --</span>' % getattr(self, "_th_muted", AR_MUTED))
                return
            def _wan(v):
                try:
                    return "%.2f万" % (float(v) / 10000.0)
                except Exception:
                    return "--"
            equity = _wan(fund.get("equity"))
            avail = _wan(fund.get("available"))
            # 空仓时权益与可用相等，不重复显示同一数字
            try:
                if fund.get("equity") is not None and fund.get("available") is not None \
                        and abs(float(fund["equity"]) - float(fund["available"])) < 0.01:
                    avail = "同权益"
            except Exception:
                pass
            risk = str(fund.get("risk") or "--")
            if pos and int(pos.get("lots", 0) or 0) > 0:
                if pos.get("is_long"):
                    pos_txt = "多 %d手" % int(pos["lots"])
                    pos_color = AR_UP
                else:
                    pos_txt = "空 %d手" % int(pos["lots"])
                    pos_color = AR_DOWN
            else:
                pos_txt = "空仓"
                pos_color = AR_MUTED
            # 佣金 = 台账最新一笔买手续费 + 最新一笔卖手续费（各一手相加）
            buy_one = pos.get("buy_one") if pos else None
            sell_one = pos.get("sell_one") if pos else None
            _lots = int(pos.get("lots", 0) or 0) if pos else 0
            _rt = _roundtrip_commission(buy_one, sell_one)
            if _lots > 0 and _rt is not None:
                comm_txt = "-%.1f 元" % _rt
            else:
                comm_txt = "--"
            _bg = (self.current_bg_color or "").lower()
            _black = _bg == "#0b0b0d"; _light = _bg == "#f3f5f8"; _tx = _bg == "#16181c"
            _m = getattr(self, "_th_muted", AR_MUTED)
            if _black:
                _eq_c = _av_c = _risk_c = "#f2f2f3"
            elif _light:
                _eq_c = _av_c = _risk_c = "#1f2937"
            elif _tx:
                _eq_c = _av_c = _risk_c = "#e5e7eb"
            else:
                _eq_c = "#38bdf8"; _av_c = "#e2e8f0"; _risk_c = "#22c55e"
            html = ('<table width="100%%" cellspacing="0" cellpadding="0" style="font-family:Consolas,\'Microsoft YaHei\',sans-serif;margin:0;padding:0;">'
                    '<tr>'
                    '<td align="center" style="font-size:12px;color:%s;">权益<br><span style="color:%s;font-size:15px;font-weight:bold;">%s</span></td>'
                    '<td align="center" style="font-size:12px;color:%s;">可用<br><span style="color:%s;font-size:15px;font-weight:bold;">%s</span></td>'
                    '<td align="center" style="font-size:12px;color:%s;">使用率<br><span style="color:%s;font-size:15px;font-weight:bold;">%s</span></td>'
                    '<td align="center" style="font-size:12px;color:%s;">持仓<br><span style="color:%s;font-size:15px;font-weight:bold;">%s</span></td>'
                    '<td align="center" style="font-size:12px;color:%s;">佣金<br><span style="color:%s;font-size:15px;font-weight:bold;">%s</span></td>'
                    '</tr></table>') % (_m, _eq_c, equity, _m, _av_c, avail, _m, _risk_c, risk, _m, pos_color, pos_txt, _m, _av_c, comm_txt)
            self.fund_board.setText(html)
        except Exception as e:
            log_error(e, "FundBoard")

    def _add_memo_row(self, item=""):
        if isinstance(item, str):
            text, ts = item.strip(), ""
        else:
            text = str(item.get("t", "")).strip()
            ts = str(item.get("ts", "")).strip()
        if not text:
            for r in self.memo_rows:
                if not r.get("text"):
                    self._memo_begin_edit(r)
                    return
        holder = QWidget()
        holder.setFixedHeight(20)
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        label = ClickableLabel()
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("background:transparent;border:none;")
        _mbg = (self.current_bg_color or "").lower()
        if _mbg == "#f3f5f8":
            _medit = "QLineEdit { background:#ffffff; color:#1f2937; border:1px solid #dce1e9; border-radius:6px; padding:1px 8px; font-size:12px; } QLineEdit:focus { border-color:#1e4fa3; }"
            _mdel = "QPushButton { background: transparent; border: none; color: #6b7280; font-size: 11px; font-weight: bold; } QPushButton:hover { color:#ef4444; background-color: rgba(248,113,113,0.14); border-radius:4px; }"
        elif _mbg == "#16181c":
            _medit = "QLineEdit { background:#1f232b; color:#e5e7eb; border:1px solid #33363c; border-radius:6px; padding:1px 8px; font-size:12px; } QLineEdit:focus { border-color:#38bdf8; }"
            _mdel = "QPushButton { background: transparent; border: none; color: #9aa1ab; font-size: 11px; font-weight: bold; } QPushButton:hover { color:#ef4444; background-color: rgba(248,113,113,0.14); border-radius:4px; }"
        else:
            _medit = "QLineEdit { background:#1f232b; color:#e2e8f0; border:1px solid %s; border-radius:6px; padding:1px 8px; font-size:12px; } QLineEdit:focus { border-color:%s; }" % (AR_BORDER, AR_ACCENT)
            _mdel = "QPushButton { background: transparent; border: none; color: #94a3b8; font-size: 11px; font-weight: bold; } QPushButton:hover { color:#ef4444; background-color: rgba(248,113,113,0.14); border-radius:4px; }"
        edit = QLineEdit(text)
        edit.setPlaceholderText("如：卖开未平 10270 1手")
        edit.setStyleSheet(_medit)
        edit.hide()
        del_btn = QPushButton("✕")
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setFixedWidth(16)
        del_btn.setStyleSheet(_mdel)
        h.addWidget(label, 1)
        h.addWidget(edit, 1)
        h.addWidget(del_btn)
        row = {"holder": holder, "label": label, "edit": edit, "del_btn": del_btn, "text": text, "ts": ts}
        self.memo_rows.append(row)
        self._relayout_memos()
        del_btn.clicked.connect(lambda _, r=row: self._remove_memo_row(r))
        label.clicked.connect(lambda r=row: self._memo_begin_edit(r))
        edit.editingFinished.connect(lambda r=row: self._memo_commit_edit(r))
        if text:
            self._memo_render(row)
        else:
            self._memo_begin_edit(row)
        QTimer.singleShot(0, self._fit_window_height)

    def _relayout_memos(self):
        """一行两条：按当前顺序把备忘行重新排进 2 列网格。"""
        try:
            for r in self.memo_rows:
                self.memo_layout.removeWidget(r["holder"])
            for i, r in enumerate(self.memo_rows):
                self.memo_layout.addWidget(r["holder"], i // 2, i % 2)
        except Exception as e:
            log_error(e, "MemoLayout")

    def _memo_begin_edit(self, row):
        row["label"].hide()
        row["edit"].show()
        if row.get("text"):
            row["edit"].setText(row["text"])
        else:
            # 空行预填模板，光标停在价格位置，用户只需敲数字
            row["edit"].setText(MEMO_TEMPLATE)
        row["edit"].setFocus()
        if row.get("text"):
            row["edit"].selectAll()
        else:
            row["edit"].setCursorPosition(MEMO_TEMPLATE_CURSOR)

    def _memo_commit_edit(self, row):
        text = row["edit"].text().strip()
        norm = "".join(text.split())
        self._memo_last_commit = time.time()
        if not norm or norm == "".join(MEMO_TEMPLATE.split()):
            # 空内容或模板原样（没填价格）不落库、不删行，留着继续写
            row["text"] = ""
            row["edit"].hide()
            row["label"].show()
            self._memo_render(row)
            return
        row["text"] = text
        if not row.get("ts"):
            row["ts"] = now_cn().strftime("%Y-%m-%d %H:%M")
        row["edit"].hide()
        row["label"].show()
        self._memo_render(row)
        self._save_memos()

    def _on_memo_add_clicked(self):
        """点「＋ 添加备忘」：若刚刚是提交（失焦/回车保存），这次点击只算提交，不再多开一行。"""
        try:
            if time.time() - getattr(self, "_memo_last_commit", 0.0) < 0.6:
                return
        except Exception:
            pass
        self._add_memo_row()

    def _memo_render(self, row):
        t = row["text"]
        row["label"].setText(self._memo_html(t, row.get("ts", "")) if t else '<span style="color:%s;font-size:12px;">点此填写备忘</span>' % getattr(self, "_th_muted", AR_MUTED))

    def _memo_html(self, t, ts=""):
        s = t.strip()
        head = ""
        if s[:1] in ("买", "卖"):
            _memo_light = (self.current_bg_color or "").lower() == "#f3f5f8"
            _memo_up = "#dc2626" if _memo_light else AR_UP
            _memo_dn = "#16a34a" if _memo_light else AR_DOWN
            c = _memo_up if s[0] == "买" else _memo_dn
            head = '<span style="color:%s;font-weight:bold;">%s</span>' % (c, s[0])
            s = s[1:].strip()
        lots = ""
        m = re.search(r'(\d+)\s*手\s*$', s)
        if m:
            lots = '<span style="color:%s;font-weight:bold;"> %s</span>' % (getattr(self, "_th_text", AR_TEXT), m.group(0))
            s = s[:m.start()].strip()
        pm = re.search(r'(\d+(?:\.\d+)?)', s)
        if pm:
            price = '<span style="color:%s;font-weight:bold;">%s</span>' % (getattr(self, "_th_text", AR_TEXT), pm.group(1))
            rest = (s[:pm.start()] + s[pm.end():]).strip()
            mid = ('<span style="color:%s;">%s</span> %s' % (getattr(self, "_th_text", AR_TEXT), rest, price)) if rest else price
        else:
            mid = '<span style="color:%s;">%s</span>' % (getattr(self, "_th_text", AR_TEXT), s)
        return '<div style="text-align:center;font-size:13px;font-weight:bold;">%s%s%s</div>' % (head, mid, lots)

    def _detach_memo_row(self, row):
        try:
            self.memo_layout.removeWidget(row["holder"])
            row["holder"].deleteLater()
            self.memo_rows.remove(row)
        except Exception:
            pass

    def _remove_memo_row(self, row):
        self._detach_memo_row(row)
        self._relayout_memos()
        self._save_memos()
        QTimer.singleShot(0, self._fit_window_height)

    def _fit_window_height(self):
        """备忘条数变化后重算窗口高度，避免卡片被挤压或下面内容被截。"""
        try:
            w, h = self._get_expanded_size()
            g = self.geometry()
            scr_obj = self.screen() or QApplication.primaryScreen()
            if scr_obj is None:
                return
            scr = scr_obj.availableGeometry()
            h = max(200, min(h, scr.height() - 24))
            y = g.y()
            if y + h > scr.bottom():
                y = max(scr.top(), scr.bottom() - h)
            self.setGeometry(g.x(), y, w, h)
        except Exception as e:
            log_error(e, "FitHeight")

    def _load_memos(self):
        try:
            cfg = _load_cfg()
            notes = cfg.get("memo_notes", [])
            out = []
            for x in notes:
                if isinstance(x, dict):
                    t = str(x.get("t", "")).strip()
                    ts = str(x.get("ts", "")).strip()
                else:
                    t, ts = str(x).strip(), ""
                if t:
                    out.append({"t": t, "ts": ts})
            return out
        except Exception:
            return []

    def _write_local_memos(self, notes):
        try:
            with _cfg_lock:
                old = _load_cfg()
                old["memo_notes"] = [{"t": str(it.get("t", "")), "ts": str(it.get("ts", ""))} for it in notes]
                _save_cfg(old)
        except Exception as e:
            log_error(e, "_write_local_memos")

    def _rebuild_memos(self, notes):
        self._memo_rebuilding = True
        try:
            for row in list(self.memo_rows):
                self._detach_memo_row(row)
            for it in list(notes):
                self._add_memo_row(it)
        finally:
            self._memo_rebuilding = False
        QTimer.singleShot(0, self._fit_window_height)

    def _upload_memos_cloud(self, notes):
        """上传备忘：串行执行 + 序号校验，保证慢的旧请求不会覆盖新的（比如「刚加就删」）。"""
        with self._memo_lock:
            self._memo_seq += 1
            seq = self._memo_seq

        def worker():
            try:
                with self._memo_upload_lock:
                    with self._memo_lock:
                        if seq != self._memo_seq:
                            return  # 已有更新的提交，这次作废，别把旧内容盖回去
                    save_memos_cloud(notes)
                with self._memo_lock:
                    if seq == self._memo_seq:
                        self.remote_memos = list(notes)
                        self._memo_dirty = False
            except Exception as e:
                log_error(e, "MemoCloud")
                with self._memo_lock:
                    if seq == self._memo_seq:
                        self._memo_dirty = True
        threading.Thread(target=worker, daemon=True).start()

    def _memo_items(self):
        return [{"t": r["text"], "ts": r.get("ts", "")} for r in self.memo_rows if r.get("text")]

    def _save_memos(self):
        if getattr(self, "_memo_rebuilding", False):
            return
        notes = self._memo_items()
        self._write_local_memos(notes)
        with self._memo_lock:
            self.remote_memos = list(notes)
            self._memo_dirty = True
        self._upload_memos_cloud(notes)

    def _sync_memos_from_cloud(self):
        try:
            with self._memo_lock:
                if self._memo_dirty:
                    return
                cloud = [dict(it) for it in self.remote_memos if str(it.get("t", "")).strip()]
            local = self._memo_items()
            if not cloud and local:
                return
            if cloud != local:
                self._rebuild_memos(cloud)
                self._write_local_memos(cloud)
        except Exception as e:
            log_error(e, "MemoSync")

    def update_summary_board(self):
        """刷新最近 6 笔成交显示（按时间倒序）。"""
        try:
            _t = getattr(self, "_th_text", AR_TEXT)
            _m = getattr(self, "_th_muted", AR_MUTED)
            with self._pos_lock:
                deals = list(getattr(self, "remote_deals", []))

            # 按 (日期, 归一化时, 分, 秒) 排序；夜盘凌晨单 +24h，避免被晚间 23 点压过。
            lines = []
            if deals:
                recent = sorted(deals, key=_deal_time_key, reverse=True)[:6]
                _is_light_row = (self.current_bg_color or "").lower() == "#f3f5f8"
                _up_row = "#dc2626" if _is_light_row else AR_UP
                _dn_row = "#16a34a" if _is_light_row else AR_DOWN
                for latest in recent:
                    try:
                        _moment = str(latest[3]).strip()
                        _dir = str(latest[4]).strip()
                        _oc = str(latest[5]).strip() if len(latest) > 5 else ""
                        _price = str(latest[6]).strip()
                        _lots = str(latest[7]).strip() if len(latest) > 7 and str(latest[7]).strip() not in ("", "None") else ""
                        _lots_txt = ("　<span style='color:%s;'>%s手</span>") % (_m, _lots) if _lots else ""
                        _dir_color = _up_row if _dir == "买" else _dn_row
                        lines.append(
                            '<div style="text-align:center;font-size:12px;font-weight:bold;color:%s;padding:1px 0;">'
                            '<span style="color:%s;">%s</span>　'
                            '<span style="color:%s;">%s%s</span>　'
                            '<span style="color:%s;">%s</span>%s</div>'
                            % (_t, _m, _moment, _dir_color, _dir, _oc, _t, _price, _lots_txt)
                        )
                    except Exception:
                        continue

            self.summary_latest.setText("".join(lines))
        except Exception as e:
            log_error(e, "SummaryBoard")

    def update_compact_pnl(self):
        # 佣金已作为资金表内一列，不再单独渲染；保留空转以兼容调用方
        return

    # ---- 2h 停滞提醒：仅沪银按累计交易秒滚动序列，满 2h 未创新高/新低弹窗一次 ----
    def _stall_push(self, info):
        try:
            if not info.get("_fresh", True):
                return
            p = safe_float(info.get("price", 0), 0.0)
            if p <= 0:
                return
            # 休市/午休：不采样、断开连续计时，不累加交易秒
            if not self._quote_market_open("沪银"):
                self._stall_last_open_ts["AG"] = None
                return
            now_dt = now_cn()
            now_ts = time.time()
            tkey = _ag_trade_key(now_dt)
            # 跨交易日：清零序列、已提醒方向与累计交易秒
            if self._stall_trade_key["AG"] != tkey:
                self._stall_series["AG"] = []
                self._stall_alerted["AG"] = set()
                self._stall_acc["AG"] = 0.0
                self._stall_trade_key["AG"] = tkey
                self._stall_vol = []
                self._stall_box = None
            # 仅连续开市内累加交易秒；休市后重开不跨段补墙钟时长
            last = self._stall_last_open_ts["AG"]
            if last is not None and now_ts - last <= 60:
                self._stall_acc["AG"] += now_ts - last
            self._stall_last_open_ts["AG"] = now_ts
            acc = self._stall_acc["AG"]
            arr = self._stall_series.setdefault("AG", [])
            arr.append((acc, p))
            cut = acc - _STALL_WINDOW_SEC - _STALL_KEEP_MARGIN_SEC
            while arr and arr[0][0] < cut:
                arr.pop(0)
            # 累计成交量采样：倒退（换源/重置）则清表重记；占位/常量由纯逻辑按连续不变识别
            cumvol = safe_float(info.get("volume", 0), 0.0)
            if cumvol > 0:
                if self._stall_vol and cumvol < self._stall_vol[-1][1]:
                    self._stall_vol = []
                self._stall_vol.append((acc, cumvol))
                while self._stall_vol and self._stall_vol[0][0] < cut:
                    self._stall_vol.pop(0)
            # 成交量自检：开市满30分钟量连续不变/占位而价格在动，字段位置可疑，每天报一次到 error.log
            if (acc >= 1800 and self._vol_suspect_day != tkey
                    and len(arr) >= 2 and arr[-1][1] != arr[0][1]):
                vol_stuck = (not self._stall_vol or _stall_vol_placeholder(self._stall_vol))
                if vol_stuck:
                    self._vol_suspect_day = tkey
                    log_error(Exception("stall volume field suspect: cumvol stuck/placeholder"),
                              "stall_volume_check")
        except Exception:
            pass

    @staticmethod
    def _stall_fmt(p):
        return "%.0f" % p

    def _stall_key_levels(self):
        """关键位：昨结、当日高、当日低、最近整数关口（沪银每100元一档）。"""
        try:
            price = safe_float(self.silver_data.get("price"), 0.0)
            if price <= 0:
                return []
            change = safe_float(str(self.silver_data.get("change", "")).replace("+", ""), 0.0)
            levels = []
            prev = price - change
            if prev > 0:
                levels.append((prev, "昨结"))
            hi = safe_float(self.silver_data.get("high"), 0.0)
            lo = safe_float(self.silver_data.get("low"), 0.0)
            if hi > 0:
                levels.append((hi, "当日高"))
            if lo > 0:
                levels.append((lo, "当日低"))
            gl = _stall_round_level(price)
            if gl is not None:
                levels.append((gl, "整数关口%d" % gl))
            return levels
        except Exception:
            return []

    def _stall_ext_trend(self):
        """外盘方向：伦敦金涨跌幅符号，死区0.05%；数据未就绪返回0。"""
        try:
            if not getattr(self, "xau_live", False):
                return 0
            pct = safe_float(str(self.xau_data.get("change_pct", "")).replace("%", "").replace("+", ""), 0.0)
            if pct > 0.05:
                return 1
            if pct < -0.05:
                return -1
            return 0
        except Exception:
            return 0

    def _stall_grade_suffix(self, arr, st, direction):
        """信号分级后缀：只评质量，不改变方向、不抑制弹窗。返回 (后缀, 分级dict)。"""
        try:
            g = _stall_grade(arr, st, direction, vol_series=list(self._stall_vol),
                             key_levels=self._stall_key_levels(),
                             ext_trend=self._stall_ext_trend(),
                             short_a_score=self._stall_cfg["short_a_score"])
            now_dt = now_cn().replace(tzinfo=None)
            session = _stall_session_label(now_dt)
            # 宏观预警：配置分钟数内重磅数据→打乱理由并降一档；无日历数据注明
            try:
                events = get_dynamic_macro_events()
            except Exception:
                events = []
            macro = _stall_macro_alert(events, now_dt,
                                       within_min=self._stall_cfg["macro_window_min"])
            if macro["reason"]:
                g["reasons"].append(macro["reason"])
            if macro["hit"]:
                g["grade"] = _stall_downgrade(g["grade"])
            # 顺势/逆势：现价相对昨结判当日趋势；逆势降一档，顺势不升档
            cur_px = safe_float(self.silver_data.get("price"), 0.0)
            chg = safe_float(str(self.silver_data.get("change", "")).replace("+", ""), 0.0)
            prev_settle = cur_px - chg
            tr = _stall_trend(cur_px, prev_settle, direction)
            if tr["reason"]:
                g["reasons"].append(tr["reason"])
            g["trend"] = tr["trend"]
            g["grade"] = _stall_trend_adjust(g["grade"], tr["trend"])
            # 伦敦银背离：外盘同2h内仍顺势走(未停滞) -> 降一级；外盘休市/定格时跳过背离，不拿停滞价判断
            try:
                _xts = self.xag_data.get("_fetched_at") if hasattr(self, "xag_data") else None
                _xag_age = (time.time() - float(_xts)) if _xts else None
                _closed = _stall_xag_market_closed(self._xag_series, _xag_age)
                if _closed["closed"]:
                    _xd = {"diverge": False, "note": None}
                    g["xag_closed"] = True
                    g["reasons"].append("外盘休市，背离未判")
                else:
                    _xst = _stall_status(self._xag_series, time.time(),
                                          window=self._stall_cfg["window_sec"])
                    _xd = _stall_xag_diverge(direction, _xst)
                    g["xag_closed"] = False
            except Exception:
                _xd = {"diverge": False, "note": None}
                g["xag_closed"] = False
            g["xag_diverge"] = bool(_xd["diverge"])
            if _xd["diverge"]:
                g["grade"] = _stall_downgrade(g["grade"])
                g["reasons"].append((_xd["note"] or "伦敦银未停滞") + "，信号降一级")
            # 持仓关联：同向/反向标注；读不到不报错
            try:
                pos = fetch_positions()
            except Exception:
                pos = None
            note = _stall_position_note(direction, pos)
            if note:
                g["reasons"].append(note)
            # 数据源标注：东财兜底提示延迟
            src = str(self.silver_data.get("source") or "")
            src_note = _stall_source_note(src)
            if src_note:
                g["reasons"].append(src_note)
            g["session"] = session
            g["source"] = src or "未知"
            g["reasons_display"] = _stall_trim_reasons(g["reasons"])
            disp = g.get("reasons_display") or []
            return "｜信号等级 %s（%s）｜%s" % (g["grade"], "、".join(disp), session), g
        except Exception:
            return "", {}

    def _stall_dir_note(self, direction):
        """弹窗展示该方向历史1h胜率/均值；样本不足或复盘未就绪返回空串。"""
        try:
            summary = self._stall_review or {}
            bucket = (summary.get("by_dir") or {}).get(direction) or {}
            n1 = bucket.get("n1") or 0
            wr = bucket.get("winrate1")
            avg = bucket.get("avg1")
            if n1 < _STALL_DIR_MIN_SAMPLE or wr is None or avg is None:
                return ""
            label = "做空" if direction == "short" else "做多"
            return "｜历史同类%s信号胜率%.0f%%，平均%+.2f%%（1小时）" % (
                label, wr * 100.0, avg)
        except Exception:
            return ""

    def _stall_log_record(self, direction, grade, score, reasons, price, high, low,
                          session="", source="", trend="", xag_diverge=False,
                          xag_closed=False):
        """触发记录追加到 stall_log.json（最近500条），供事后复盘等级含金量。"""
        try:
            path = os.path.join(CONFIG_DIR, "stall_log.json")
            records = []
            if os.path.exists(path):
                try:
                    with open(path, encoding="utf-8") as f:
                        records = json.load(f)
                except Exception:
                    records = []
            rec = {"ts": time.time(), "trade_key": self._stall_trade_key.get("AG", ""),
                   "acc": self._stall_acc.get("AG", 0.0),
                   "direction": direction, "grade": grade, "score": score,
                   "reasons": list(reasons or []), "price": price,
                   "high": high, "low": low, "session": session, "source": source,
                   "trend": trend,
                   # 特征快照：为将来模型/复盘留样本（触发当时盘面）
                   "features": {
                       "chg_pct": safe_float(str(self.silver_data.get("change_pct", "")).replace("%", ""), 0.0),
                       "range_pct": ((high - low) / price * 100) if price and high and low else None,
                       "volume": safe_float(self.silver_data.get("volume"), 0.0),
                       "open_interest": safe_float(self.silver_data.get("open_interest"), 0.0),
                       "xau_chg_pct": safe_float(str(self.xau_data.get("change_pct", "")).replace("%", ""), 0.0) if hasattr(self, "xau_data") else None,
                       "xag_diverge": bool(xag_diverge),
                       "xag_closed": bool(xag_closed),
                       "trend_hours": (self._trend_since and (self._stall_acc.get("AG", 0.0) - self._trend_since.get("acc", 0.0)) / 3600.0) if getattr(self, "_trend_since", None) else None,
                   },
                   "outcome_1h": None, "outcome_4h": None, "outcome_tag": None,
                   "review_note": ""}
            records = _stall_log_append(records, rec)
            tmp = path + ".tmp"
            with _cfg_lock:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(records, f, ensure_ascii=False)
                os.replace(tmp, path)
        except Exception as e:
            log_error(e, "stall_log")

    def _stall_log_fill_outcomes(self):
        """每约60秒回填触发后1h/4h收益（按累计交易秒，午休休市不计；跨日不回填）。"""
        try:
            cur = safe_float(self.silver_data.get("price"), 0.0)
            if cur <= 0:
                return
            path = os.path.join(CONFIG_DIR, "stall_log.json")
            if not os.path.exists(path):
                return
            with open(path, encoding="utf-8") as f:
                records = json.load(f)
            if not isinstance(records, list):
                return
            now_acc = self._stall_acc.get("AG", 0.0)
            today_key = self._stall_trade_key.get("AG", "")
            changed = False
            for rec in records:
                if not isinstance(rec, dict):
                    continue
                if str(rec.get("direction", "")).startswith("invalidated"):
                    continue  # 信号失效终态，不再回填收益/打标
                due = _stall_review_due(rec, now_acc, today_key)
                state = due["state"]
                if state == "cross_day":
                    if not rec.get("review_note"):
                        rec["review_note"] = "跨交易日,未回填"
                        changed = True
                    continue
                if state != "ok":
                    continue  # legacy 旧记录无 acc，跳过不回填
                diff = due["diff"] or 0.0
                if rec.get("outcome_1h") is None and diff >= 3600:
                    rec["outcome_1h"] = _stall_outcome(rec, cur); changed = True
                if rec.get("outcome_4h") is None and diff >= 14400:
                    rec["outcome_4h"] = _stall_outcome(rec, cur); changed = True
                # 结局打标：先到先得，兑现/失效一旦结案即锁定，互不翻转
                if rec.get("outcome_tag") not in ("兑现", "失效"):
                    tag = _stall_resolve_tag(rec, cur, now_acc, today_key,
                                             prev_tag=rec.get("outcome_tag"))
                    if tag is not None:
                        rec["outcome_tag"] = tag
                        changed = True
            if changed:
                tmp = path + ".tmp"
                with _cfg_lock:
                    with open(tmp, "w", encoding="utf-8") as f:
                        json.dump(records, f, ensure_ascii=False)
                    os.replace(tmp, path)
            self._stall_review = _stall_review_summary(records)
            self._stall_review_save()
        except Exception:
            pass

    def _stall_load_logs(self):
        """读 stall_log.json 全量触发记录；损坏/缺失返回空 list，不报错。"""
        try:
            path = os.path.join(CONFIG_DIR, "stall_log.json")
            if not os.path.exists(path):
                return []
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _stall_review_save(self):
        """把复盘汇总写成说人话的 stall_review.txt；顶部校准警告，末尾弹窗疲劳统计。"""
        try:
            lines = []
            disc = _stall_grade_discrimination(self._stall_review)
            if disc["warn"]:
                lines.append("⚠ " + disc["note"])
            body = _stall_review_text(self._stall_review)
            if body and body != "暂无复盘样本":
                lines.append(body)
            now_dt = now_cn().replace(tzinfo=None)
            lines.append(_stall_popup_text(self._stall_popup, now_dt))
            text = "\n".join(lines)
            path = os.path.join(CONFIG_DIR, "stall_review.txt")
            tmp = path + ".tmp"
            with _cfg_lock:
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, path)
        except Exception as e:
            log_error(e, "stall_review_save")

    def _stall_weekly_refresh(self):
        """每周一首次启动生成 stall_weekly.txt；非周一不重算，同一周不重复写。"""
        try:
            now_dt = now_cn().replace(tzinfo=None)
            if now_dt.weekday() != 0:
                return
            flag_path = os.path.join(CONFIG_DIR, "stall_weekly.json")
            done = {}
            if os.path.exists(flag_path):
                try:
                    with open(flag_path, encoding="utf-8") as f:
                        done = json.load(f)
                except Exception:
                    done = {}
            rep = _stall_weekly_report(self._stall_load_logs(), now_dt)
            if done.get("week_start") == rep["week_start"]:
                return
            text = _stall_weekly_text(rep)
            path = os.path.join(CONFIG_DIR, "stall_weekly.txt")
            tmp = path + ".tmp"
            with _cfg_lock:
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, path)
            with open(flag_path, "w", encoding="utf-8") as f:
                json.dump({"week_start": rep["week_start"]}, f, ensure_ascii=False)
        except Exception as e:
            log_error(e, "stall_weekly_save")

    def _check_stall_alerts(self, now):
        try:
            if not self._quote_market_open("沪银"):
                return
            self._stall_log_tick += 1
            if self._stall_log_tick >= 60:
                self._stall_log_tick = 0
                self._stall_log_fill_outcomes()
            cur0 = safe_float(self.silver_data.get("price"), 0.0)
            # 平仓提醒：顺势信号后1小时提醒看一眼，1.5小时提醒最迟平（交易秒计）
            acc_now = self._stall_acc.get("AG", 0.0)
            for ex in list(self._stall_exits):
                if ex.get("trade_key") != self._stall_trade_key.get("AG"):
                    self._stall_exits.remove(ex); continue
                # 失效优先：反向突破触发时区间另一边，立刻弹一次，不等1h平仓提醒
                _box = {"high": ex.get("high"), "low": ex.get("low")}
                if _stall_invalidated(ex["direction"], _box, cur0):
                    self._stall_log_record("invalidated_" + ex["direction"], "", None, [],
                                           cur0, ex.get("high"), ex.get("low"),
                                           session=_stall_session_label(now_cn().replace(tzinfo=None)),
                                           source=str(self.silver_data.get("source") or "未知"))
                    self._stall_exits.remove(ex)
                    return
                held = acc_now - ex["acc"]
                stage = 2 if held >= 5400 else (1 if held >= 3600 else 0)
                if stage > ex["stage"]:
                    ex["stage"] = stage
                    chg_pct = (cur0 / ex["price"] - 1) * 100 if cur0 > 0 and ex["price"] > 0 else 0.0
                    if ex["direction"] == "short":
                        chg_pct = -chg_pct
                    if stage == 2:
                        self._stall_exits.remove(ex)
                    return
            # 双停滞箱体突破：破沿超缓冲弹一次，然后清箱体
            if self._stall_box and cur0 > 0:
                if self._stall_box.get("trade_key") != self._stall_trade_key.get("AG"):
                    self._stall_box = None
                else:
                    brk = _stall_breakout(self._stall_box, cur0)
                    if brk:
                        box, self._stall_box = self._stall_box, None
                        self._stall_log_record("breakout_" + brk, "", None, [],
                                               cur0, box["high"], box["low"],
                                               session=_stall_session_label(now_cn().replace(tzinfo=None)),
                                               source=str(self.silver_data.get("source") or "未知"))
                        return
            arr = list(self._stall_series.get("AG", []))
            acc = self._stall_acc.get("AG", 0.0)
            cur = safe_float(self.silver_data.get("price", 0), 0.0)
            st = _stall_status(arr, acc, current_price=cur,
                               window=self._stall_cfg["window_sec"])
            if not st["enough"]:
                return
            alerted = self._stall_alerted.setdefault("AG", set())
            cur_session = _stall_session_label(now_cn().replace(tzinfo=None))
            cur_source = str(self.silver_data.get("source") or "未知")
            # 突破极值：重置对应方向重复计数（上破高点→short；下破低点→long）
            if st["high_price"] is not None and cur > st["high_price"]:
                alerted.discard("high")
                rb = _stall_repeat_check(self._stall_repeat, "short", acc, breakout=True)
                self._stall_repeat = rb["state"]
            if st["low_price"] is not None and cur < st["low_price"]:
                alerted.discard("low")
                rb = _stall_repeat_check(self._stall_repeat, "long", acc, breakout=True)
                self._stall_repeat = rb["state"]
            # 只做顺势：现价相对昨结判当日趋势，逆势/震荡不弹（不消耗重复提醒名额，
            # 趋势翻转后仍可弹）；双停滞无方向，同样不弹
            chg = safe_float(str(self.silver_data.get("change", "")).replace("+", ""), 0.0)
            bias = _stall_trend(cur, cur - chg, "long")["bias"]
            # 趋势已持续超配置时长(交易小时)：追高/追空风险大，不弹顺势信号
            tk = self._stall_trade_key.get("AG")
            ta = _stall_trend_age(self._trend_since, bias, acc, tk,
                                  max_hours=self._stall_cfg["trend_max_hours"])
            self._trend_since = ta["since"]
            # 强顺势：当日涨跌幅不足阈值(配置)趋势太弱，信号是噪音，不弹
            chg_pct = abs(chg) / (cur - chg) * 100 if cur - chg > 0 else 0.0
            strong = chg_pct >= self._stall_cfg["min_change_pct"]
            allow_long = bias == "up" and not ta["stale"] and strong
            allow_short = bias == "down" and not ta["stale"] and strong
            # 重复提醒状态机：首次放行；再停滞满2h可再弹一次(持续停滞)；之后不再重复
            if st["high_stale"] and allow_short:
                rc_s = _stall_repeat_check(self._stall_repeat, "short", acc)
                self._stall_repeat = rc_s["state"]
            else:
                rc_s = {"allow": False, "repeated": False}
            if st["low_stale"] and allow_long:
                rc_l = _stall_repeat_check(self._stall_repeat, "long", acc)
                self._stall_repeat = rc_l["state"]
            else:
                rc_l = {"allow": False, "repeated": False}
            fire_high = st["high_stale"] and rc_s["allow"]
            fire_low = st["low_stale"] and rc_l["allow"]
            if not fire_high and not fire_low:
                return
            px = self._stall_fmt(cur)
            label = "沪银(" + str(self.ag_contract) + ")"
            if fire_high and fire_low:
                alerted.add("high")
                alerted.add("low")
                lp = self._stall_fmt(st["low_price"])
                hp = self._stall_fmt(st["high_price"])
                box = ("，位于箱体 %.0f%% 处" % st["box_pct"]) if st["box_pct"] is not None else ""
                msg = "%s 2小时未创新高也未创新低，区间 %s~%s，现价 %s%s" % (
                    label, lp, hp, px, box)
                self._stall_box = {"high": st["high_price"], "low": st["low_price"],
                                   "trade_key": self._stall_trade_key.get("AG", "")}
                self._stall_log_record("dual", "", None, [], cur,
                                       st["high_price"], st["low_price"],
                                       session=cur_session, source=cur_source)
            elif fire_low:
                alerted.add("low")
                lp = self._stall_fmt(st["low_price"])
                pct = ("%.2f%%" % st["low_pct"]) if st["low_pct"] is not None else "--"
                tag = st["low_tag"] or "反弹后停滞"
                msg = "%s %s，现价 %s，区间低点 %s（%s，已反弹 %s）" % (
                    label, "2小时未创新低", px, lp, tag, pct)
                suffix, g = self._stall_grade_suffix(arr, st, "long")
                msg += suffix
                exit_dir = "long"
                self._stall_log_record("long", g.get("grade", ""), g.get("score"),
                                       g.get("reasons"), cur, st["high_price"], st["low_price"],
                                       session=g.get("session", cur_session),
                                       source=g.get("source", cur_source),
                                       trend=g.get("trend", ""),
                                       xag_diverge=g.get("xag_diverge", False),
                                       xag_closed=g.get("xag_closed", False))
            else:
                alerted.add("high")
                hp = self._stall_fmt(st["high_price"])
                pct = ("%.2f%%" % st["high_pct"]) if st["high_pct"] is not None else "--"
                tag = st["high_tag"] or "回撤后停滞"
                msg = "%s %s，现价 %s，区间高点 %s（%s，已回撤 %s）" % (
                    label, "2小时未创新高", px, hp, tag, pct)
                suffix, g = self._stall_grade_suffix(arr, st, "short")
                msg += suffix + self._stall_dir_note("short")
                exit_dir = "short"
                self._stall_log_record("short", g.get("grade", ""), g.get("score"),
                                       g.get("reasons"), cur, st["high_price"], st["low_price"],
                                       session=g.get("session", cur_session),
                                       source=g.get("source", cur_source),
                                       trend=g.get("trend", ""),
                                       xag_diverge=g.get("xag_diverge", False),
                                       xag_closed=g.get("xag_closed", False))
            # 收盘前警告：距本时段收盘不足1小时，利润窗口不够，隔段跳空风险自担
            try:
                _t = now_cn().replace(tzinfo=None)
                _mins = _t.hour * 60 + _t.minute
                _closes = [615, 690, 900, 150 + 1440]  # 10:15/11:30/15:00/次日02:30
                _cur = _mins if _mins >= 180 else _mins + 1440
                _left = min(c - _cur for c in _closes if c > _cur)
                if _left < 60:
                    msg += "｜⚠距收盘仅%d分钟，利润窗口不够，隔段有跳空风险" % _left
            except Exception:
                pass
            if 'exit_dir' in dir():
                self._stall_exits.append({"acc": acc, "direction": exit_dir, "price": cur,
                                           "high": st["high_price"], "low": st["low_price"],
                                           "trade_key": self._stall_trade_key.get("AG", ""), "stage": 0})
        except Exception:
            pass

    def _stall_save(self):
        """持久化停滞序列/已提醒方向/累计交易秒到 APPDATA\\rili\\stall_series.json（原子写）。"""
        try:
            payload = {}
            payload["AG"] = _stall_serialize(
                self._stall_series.get("AG", []),
                self._stall_alerted.get("AG", set()),
                self._stall_acc.get("AG", 0.0),
                self._stall_trade_key.get("AG", ""),
                vol=self._stall_vol, box=self._stall_box)
            path = os.path.join(CONFIG_DIR, "stall_series.json")
            tmp = path + ".tmp"
            with _cfg_lock:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False)
                os.replace(tmp, path)
        except Exception as e:
            log_error(e, "stall_save")

    def _stall_load(self):
        """启动恢复停滞序列；校验交易日一致才恢复，跨日/损坏丢弃。旧文件里残留的其他品种忽略。"""
        try:
            path = os.path.join(CONFIG_DIR, "stall_series.json")
            if not os.path.exists(path):
                return
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
            if not isinstance(payload, dict):
                return
            today = _ag_trade_key(now_cn())
            restored = _stall_restore(payload.get("AG"), today)
            if restored is None:
                return
            self._stall_series["AG"] = restored["series"]
            self._stall_alerted["AG"] = set(restored["alerted"])
            self._stall_acc["AG"] = restored["acc"]
            self._stall_trade_key["AG"] = restored["trade_key"]
            self._stall_vol = restored.get("vol") or []
            self._stall_box = restored.get("box")
            self._stall_last_open_ts["AG"] = None
        except Exception:
            pass

    def _stall_popup_load(self):
        """读 stall_popup.json 的每日弹窗计数；损坏/缺失返回空 dict，不报错。"""
        try:
            path = os.path.join(CONFIG_DIR, "stall_popup.json")
            if not os.path.exists(path):
                return {}
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {str(k): int(v) for k, v in data.items()}
        except Exception:
            pass
        return {}

    def _stall_popup_save(self):
        """原子写每日弹窗计数 stall_popup.json。"""
        try:
            path = os.path.join(CONFIG_DIR, "stall_popup.json")
            tmp = path + ".tmp"
            with _cfg_lock:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._stall_popup, f, ensure_ascii=False)
                os.replace(tmp, path)
        except Exception as e:
            log_error(e, "stall_popup_save")

    def _stall_popup_bump(self):
        """一次停滞信号弹窗计数 +1 并落盘；返回当前累计 dict。"""
        self._stall_popup = _stall_popup_bump(self._stall_popup, time.time())
        self._stall_popup_save()
        return self._stall_popup

    def _td_fmt(self, x):
        return "%.1f" % safe_float(x, 0.0)

    def _show_trend_bar(self, closes):
        closes = list(closes or [])
        if not closes:
            return
        self.trend_bar.setText("▼ 120分钟连跌3根，下行中　" +
                               " / ".join(self._td_fmt(x) for x in closes[-3:]))
        self.trend_bar.setVisible(True)

    def _hide_trend_bar(self):
        self.trend_bar.setVisible(False)

    def _bar_closed(self, bar_time):
        """120分钟根是否已收盘：f51 按开盘时间解析，+120min 仍未到视为盘中根；解析失败保守视为已收盘。"""
        try:
            if not bar_time:
                return True
            dt = datetime.datetime.strptime(str(bar_time), "%Y-%m-%d %H:%M")
            return now_cn().replace(tzinfo=None) >= dt + datetime.timedelta(minutes=120)
        except Exception:
            return True

    def on_trend_down_fetched(self, data):
        """120分钟翻转：连续3根同色后第一根反向才弹；3阳后阴做空(绿)、3阴后阳做多(红)；不足3连/同向不弹，同根不重复。"""
        try:
            bars = [b for b in (data.get("bars") or []) if self._bar_closed(b[0])]
            if len(bars) < 3:
                return
            seq = [(b[1], b[2]) for b in bars]
            res = _reversal_feed(self._rev_state, seq, bars[-1][0])
            self._rev_state = res["state"]
            if not res["fire"]:
                return
            direction = res["direction"]
            cur_b = bars[-1]
            price = safe_float(cur_b[2], 0.0)
            self._stall_log_record(
                direction, "", None, ["120分钟阴阳翻转"], price,
                safe_float(cur_b[1], 0.0), price,
                session=_stall_session_label(now_cn().replace(tzinfo=None)),
                source=str(self.silver_data.get("source") or "东财"))
            play_remind_sound()
            ReversalDialog(direction, self).exec_()
        except Exception:
            pass

    def on_silver_data_updated(self, info):
        self.silver_data.update(info)
        self._stall_push(info)
        self.ag_live = True
        contract = info.get("contract", "")
        if contract and len(contract) >= 4:
            self.ag_contract = contract
        self.update_silver_board_ui()
        self.update_compact_pnl()
        self.update_fund_board()
        self.update_summary_board()
        # 仅首次行情到位后重排一次收紧窗口；之后数字刷新不改变卡片结构，不再反复 relayout，避免宽度先撑开再缩回的抖动
        if getattr(self, "_first_data_relayout", True):
            self._first_data_relayout = False
            QTimer.singleShot(0, self._macro_relayout)

    def on_xau_data_updated(self, info):
        self.xau_data.update(info)
        self.xau_live = True
        self.update_silver_board_ui()

    def on_iau_data_updated(self, info):
        self.iau_data.update(info)
        self.update_silver_board_ui()

    def on_slv_data_updated(self, info):
        self.slv_data.update(info)
        self.update_silver_board_ui()

    def on_btc_data_updated(self, info):
        self.btc_data.update(info)
        try:
            p_now = safe_float(self.btc_data.get("price", 0.0), 0.0)
            if p_now > 100:
                _record_btc_real_point(time.time(), p_now)
        except Exception:
            pass
        self.update_silver_board_ui()
        if hasattr(self, "active_chart_dlg") and self.active_chart_dlg is not None:
            try:
                if self.active_chart_dlg.isVisible() and getattr(self.active_chart_dlg, "symbol_key", "") == "BTC":
                    self.active_chart_dlg.sync_live_quote(self.btc_data)
                    _cut_5h = time.time() - 5 * 3600
                    with _btc_hist_lock:
                        _real_5h = [x for x in _BTC_REAL_5H_HISTORY if x[0] >= _cut_5h]
                    if len(_real_5h) >= 2 and len(getattr(self.active_chart_dlg.canvas, "prices", [])) < 2:
                        _t_list = [datetime.datetime.fromtimestamp(x[0]).strftime("%H:%M") for x in _real_5h[-300:]]
                        _p_list = [x[2] for x in _real_5h[-300:]]
                        _a_list = [sum(_p_list[:i+1]) / (i+1) for i in range(len(_p_list))]
                        _c_val = safe_float(self.btc_data.get("change", 0.0), 0.0)
                        _p_last = _p_list[-1]
                        _pre_v = (_p_last - _c_val) if (_p_last > 0 and abs(_c_val) < _p_last * 0.25) else _p_list[0]
                        self.active_chart_dlg.on_data_ready({"times": _t_list, "prices": _p_list, "avgs": _a_list, "pre_close": _pre_v})
            except Exception:
                pass

    def _xag_feed(self):
        """伦敦银价格采样进近2h墙钟序列，供背离判定；量级跳变(换源/脏价)清表重记。"""
        try:
            p = safe_float(self.xag_data.get("price", 0), 0.0)
            if p <= 0:
                return
            now_ts = time.time()
            arr = self._xag_series
            if arr and p < arr[-1][1] * 0.5:
                arr = []
            arr.append((now_ts, p))
            cut = now_ts - _STALL_WINDOW_SEC - _STALL_KEEP_MARGIN_SEC
            while arr and arr[0][0] < cut:
                arr.pop(0)
            self._xag_series = arr
        except Exception:
            pass

    def on_xag_data_updated(self, info):
        self.xag_data.update(info)
        self.xag_live = True
        self._xag_feed()
        self.update_silver_board_ui()

    def on_gold_data_updated(self, info):
        self.gold_data.update(info)
        self.au_live = True
        contract = info.get("contract", "")
        if contract and len(contract) >= 4:
            self.au_contract = contract
        self.update_silver_board_ui()

    # ---- 行情新鲜度：真成功打戳(_fetched_at)，失败重发旧价不刷新 ----
    _QUOTE_ATTRS = (("沪银", "silver_data"), ("沪金", "gold_data"),
                    ("伦敦金", "xau_data"), ("伦敦银", "xag_data"),
                    ("IAU", "iau_data"), ("SLV", "slv_data"), ("BTC", "btc_data"))

    def _quote_market_open(self, label):
        try:
            if label in ("沪银", "沪金"):
                return bool(self.get_market_countdown(now_cn(), "AG")[0])
            if label == "BTC":
                return True
            return now_cn().weekday() < 5
        except Exception:
            return True

    def _quote_freshness(self, label, data):
        """返回 (status, dot_color, label_cn, age_sec|None, source, hh:mm:ss)。"""
        data = data or {}
        ts = data.get("_fetched_at")
        age = (time.time() - float(ts)) if ts else None
        status = _freshness_status(age, market_open=self._quote_market_open(label))
        when = ""
        if ts:
            try:
                when = datetime.datetime.fromtimestamp(float(ts)).strftime("%H:%M:%S")
            except Exception:
                when = ""
        return (status, _FRESHNESS_DOT.get(status, "#6b7280"),
                _FRESHNESS_LABEL.get(status, ""), age,
                str(data.get("source") or "未知源"), when)

    def _freshness_tooltip(self):
        lines = ["点击任意品种查看真实分时走势图", "行情新鲜度（绿=实时 黄=延迟 灰=过期/休市定格）："]
        for label, attr in self._QUOTE_ATTRS:
            st, _dot, lab, age, src, when = self._quote_freshness(label, getattr(self, attr, {}))
            age_txt = ("%.0f秒前" % age) if age is not None else "从未成功"
            lines.append("%s：%s｜%s｜%s %s" % (label, lab, src, when or "--:--:--", age_txt))
        return "\n".join(lines)

    @staticmethod
    def _pct_color(v, flat_color):
        d = _pct_direction(v)
        return AR_UP if d == "up" else (AR_DOWN if d == "down" else flat_color)

    def update_silver_board_ui(self):
        d_ag = self.silver_data
        d_xag = getattr(self, 'xag_data', {"price": "51.460", "high": "51.850", "low": "51.120", "change": "-0.190", "change_pct": "-0.37%"})

        # 伦敦金/银相对上一收盘时点基准的涨跌（仅休市窗口）
        try:
            _dt = now_cn()
            _hhmm = _dt.strftime("%H:%M")
            _day = _dt.strftime("%Y-%m-%d")
            _prev = (_dt - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        except Exception:
            _hhmm = _day = _prev = ""

        def _ref_calc(refs, d_obj):
            res = {"valid": False, "base": 0.0, "cur": 0.0, "diff": 0.0, "rpct": 0.0,
                   "slot": "", "base_s": "--", "dec": 2, "color": AR_MUTED, "note": "", "note_color": AR_MUTED}
            try:
                _slot = self._ref_slot_now(_hhmm)
                _xref = (refs or {}).get(_slot) if _slot else None
                _prev = (now_cn() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                if _xref and _xref.get("price") and self._ref_date_fresh(_slot, _xref, _day, _prev, _hhmm):
                    _cur = safe_float(d_obj.get("price", 0), 0.0)
                    _base = float(_xref["price"])
                    if _cur > 0 and _base > 0:
                        _rpct = (_cur - _base) / _base * 100.0
                        _pstr = str(d_obj.get("price", "") or "")
                        _dec = len(_pstr.split(".")[1]) if "." in _pstr else 2
                        _base_s = f"{_base:.{_dec}f}"
                        _color = self._pct_color(_rpct, AR_MUTED)
                        _rsign = "+" if _rpct >= 0 else ""
                        res.update(valid=True, base=_base, cur=_cur, diff=_cur - _base, rpct=_rpct,
                                   slot=_slot, base_s=_base_s, dec=_dec, color=_color,
                                   note=f"较{_slot}({_base_s}) {_rsign}{_rpct:.2f}%", note_color=_color)
            except Exception:
                pass
            return res

        ag_ref = _ref_calc(getattr(self, "ag_refs", {}), d_ag)
        xag_ref = _ref_calc(getattr(self, "xag_refs", {}), d_xag)

        _bg = (self.current_bg_color or "").lower()
        _bd = "#dce1e9" if _bg == "#f3f5f8" else ("#33363c" if _bg == "#16181c" else "#1f232b")
        _t = getattr(self, "_th_text", AR_TEXT)
        _m = getattr(self, "_th_muted", AR_MUTED)

        def _dec_of(d_obj):
            p = str(d_obj.get("price", "") or "")
            return len(p.split(".")[1]) if "." in p else 2

        def _main_row(sym_key, label_txt, d_obj, ref, has_top_border=True):
            b_style = "border-top: 1px solid %s;" % _bd if has_top_border else ""
            price_txt = str(d_obj.get("price", "--"))
            _fresh_label = "沪银" if sym_key == "AG" else "伦敦银"
            _fst, _fdot, _flab, _fage, _fsrc, _fwhen = self._quote_freshness(_fresh_label, d_obj)
            _stale = _fst in ("stale", "unknown")
            _price_c = _m if (_stale or _fst == "closed") else _t
            _dot_html = '<span style="color:%s;">●</span> ' % _fdot
            pct_txt, pct_color, slot_txt = "--", _m, ""
            if ref and ref.get("valid"):
                _p = ref["rpct"]
                pct_txt = ("+" if _p >= 0 else "") + f"{_p:.2f}%"
                pct_color = ref["color"]
                slot_txt = f"较{ref.get('slot', '')}({ref.get('base_s', '--')})"
            else:
                cp = str(d_obj.get("change_pct", "--"))
                if cp and cp != "--":
                    pct_txt = cp
                    # 颜色与显示的百分比同口径，避免涨跌额与百分比符号错位
                    _cpv = safe_float(cp.replace("%", ""), 0.0)
                    pct_color = self._pct_color(_cpv, _m)
                    slot_txt = "较昨收"
            if _stale:
                pct_color = _m
            a_w = f'style="color: {_t}; text-decoration: none;" href="quote:{sym_key}"'
            a_p = f'style="color: {_price_c}; text-decoration: none;" href="quote:{sym_key}"'
            a_c = f'style="color: {pct_color}; text-decoration: none;" href="quote:{sym_key}"'
            slot_html = (f'<br><span style="font-size:9px; font-weight: normal; color: {_m};">{slot_txt}</span>' if slot_txt else "")
            return (
                '<tr>'
                f'<td width="30%" valign="middle" style="font-size: 12px; font-weight: bold; color: {_t}; padding: 6px 4px 6px 6px; white-space: nowrap; {b_style}">{_dot_html}<a {a_w}>{label_txt}</a></td>'
                f'<td width="30%" align="right" valign="middle" style="font-size: 13px; font-weight: bold; color: {_price_c}; padding: 6px 6px 6px 4px; white-space: nowrap; {b_style}"><a {a_p}>{price_txt}</a></td>'
                f'<td width="40%" align="right" valign="middle" style="font-size: 12px; font-weight: bold; color: {pct_color}; padding: 6px 6px 6px 4px; white-space: nowrap; {b_style}"><a {a_c}>{pct_txt}</a>{slot_html}</td>'
                '</tr>'
            )

        _lbl_w, _slot_w = "17%", "16.6%"

        def _lbl_cell(txt, has_top_border=True, sub=""):
            b_style = "border-top: 1px solid %s;" % _bd if has_top_border else ""
            sub_html = (f'<br><span style="font-size:9px; font-weight: normal; color: {_m};">{sub}</span>'
                        if sub else "")
            return (f'<td width="{_lbl_w}" valign="middle" style="font-size: 10px; font-weight: bold; color: {_m}; '
                    f'padding: 6px 0 6px 2px; white-space: nowrap; {b_style}">{txt}{sub_html}</td>')

        def _snap_cells(refs, dec, has_top_border=True, prev_vals=None, closed=False):
            b_style = "border-top: 1px solid %s;" % _bd if has_top_border else ""
            prev_vals = prev_vals or {}
            cells = []
            # 先解析各槽位原始有效快照价（缺失记 None，不做前向填充），供环比基准使用
            raw = []
            for s in self.SNAP_SLOTS:
                p = None
                cur = (refs or {}).get(s)
                try:
                    if cur and cur.get("price"):
                        if closed:
                            # 休市日只要今天真采到的；沿用写入的旧值不能冒充今天开盘价，交给「昨」占位
                            if str(cur.get("date") or "")[:10] == _day:
                                p = float(cur["price"])
                        elif self._ref_date_fresh(s, cur, _day, _prev, _hhmm):
                            p = float(cur["price"])
                except Exception:
                    p = None
                raw.append(p)
            for i, s in enumerate(self.SNAP_SLOTS):
                # 当日已采到该时点价就用当天的；没采到先用上一交易日同时点价占位（灰色带「昨」角标），到点自动替换
                price = _logic_snap_cell_value(s, _hhmm, raw[i])
                grey_prev = False
                if price is None and prev_vals.get(s):
                    price, grey_prev = prev_vals[s], True
                badge = ""
                if price is None:
                    txt, cl = "--", _m
                elif grey_prev:
                    txt, cl = f"{price:.{dec}f}", _m
                    badge = '<span style="font-size:8px; font-weight:normal; color: #9ca3af;">昨</span>'
                else:
                    txt = f"{price:.{dec}f}"
                    # 相邻时点环比：02:30 对上一交易日 21:00，其余依次对上一时点；涨红跌绿，平/无基准原色
                    base = raw[(i - 1) % len(self.SNAP_SLOTS)]
                    if base and base > 0:
                        if price > base:
                            cl = AR_UP
                        elif price < base:
                            cl = AR_DOWN
                        else:
                            cl = _t
                    else:
                        cl = _t
                cells.append(
                    f'<td width="{_slot_w}" align="center" valign="middle" style="font-size: 12px; font-weight: bold; color: {cl}; padding: 6px 1px; white-space: nowrap; {b_style}"><a>{"--" if txt == "--" else txt}</a>{badge}</td>'
                )
            return "".join(cells)

        def _snap_row(refs, d_obj, label, has_top_border=True, prev_vals=None, sub="", closed=False):
            dec = _dec_of(d_obj)
            return (f'<tr>{_lbl_cell(label, has_top_border, sub if prev_vals else "")}'
                    f'{_snap_cells(refs, dec, has_top_border, prev_vals, closed)}</tr>')

        def _ref_cells(vals, dec, has_top_border=True, prev_vals=None):
            """休市参考格：到点的格用当天值（环比涨红跌绿），未到点先用上一交易日同时点价灰色占位。"""
            b_style = "border-top: 1px solid %s;" % _bd if has_top_border else ""
            prev_vals = prev_vals or {}
            cells, prev = [], None
            for s in self.SNAP_SLOTS:
                v = (vals or {}).get(s)
                hit = v is not None and _logic_slot_passed(s, _hhmm)
                badge = ""
                if hit:
                    txt = f"{v:.{dec}f}"
                    if prev:
                        cl = AR_UP if v > prev else (AR_DOWN if v < prev else _t)
                    else:
                        cl = _t
                elif prev_vals.get(s):
                    txt, cl = f"{prev_vals[s]:.{dec}f}", _m
                    badge = '<span style="font-size:8px; font-weight:normal; color: #9ca3af;">昨</span>'
                else:
                    txt, cl = "--", _m
                cells.append(
                    f'<td width="{_slot_w}" align="center" valign="middle" style="font-size: 12px; font-weight: bold; color: {cl}; padding: 6px 1px; white-space: nowrap; {b_style}"><a>{txt}</a>{badge}</td>'
                )
                if hit:
                    prev = v
            return "".join(cells)

        def _ref_row(vals, label, dec, has_top_border, prev_vals=None, sub=""):
            return (f'<tr>{_lbl_cell(label, has_top_border, sub if prev_vals else "")}'
                    f'{_ref_cells(vals, dec, has_top_border, prev_vals)}</tr>')

        _slot_heads = (
            f'<td width="{_lbl_w}" style="font-size: 10px; font-weight: bold; color: {_m}; padding: 3px 0 5px 2px; '
            f'border-bottom: 1px solid {_bd};">时点</td>'
        ) + "".join(
            f'<td width="{_slot_w}" align="center" style="font-size: 10px; font-weight: bold; color: {_m}; padding: 3px 1px 5px 1px; border-bottom: 1px solid {_bd};">{s}</td>'
            for s in self.SNAP_SLOTS
        )
        main_header = (
            '<tr>'
            f'<td width="30%" style="font-size: 10px; font-weight: bold; color: {_m}; padding: 3px 6px 5px 6px; border-bottom: 1px solid {_bd};">标的装甲列</td>'
            f'<td width="30%" align="right" style="font-size: 10px; font-weight: bold; color: {_m}; padding: 3px 6px 5px 4px; border-bottom: 1px solid {_bd};">最新价</td>'
            f'<td width="40%" align="right" style="font-size: 10px; font-weight: bold; color: {_m}; padding: 3px 6px 5px 4px; border-bottom: 1px solid {_bd};">涨跌幅</td></tr>'
        )
        main_rows = (
            main_header +
            _main_row("AG", f"沪银 ({self.ag_contract})", d_ag, ag_ref, False) +
            _main_row("XAG", "伦敦银现 (AGUSDO)", d_xag, xag_ref, True) +
            '<tr><td height="6" colspan="3"></td></tr>'
        )

        snap_header = f'<tr>{_slot_heads}</tr>'
        # 休市日：未到点/未采到的格先用上一交易日同时点价灰色占位，到点再换当天值，别留一整天短横线
        try:
            _in_closed = _logic_closed_ref_needed(_dt.weekday(), self._is_market_holiday(_dt.date(), "AG"))
        except Exception:
            _in_closed = False
        _prev_sub, _ag_prev, _xag_prev = "", {}, {}
        if _in_closed:
            try:
                _pd = _logic_prev_trading_day(_dt.date(), lambda d: self._is_market_holiday(d, "AG"))
                _prev_sub = "%s 时点价" % _pd.strftime("%m-%d") if _pd else "上一交易日时点价"
                _yday = (_dt - datetime.timedelta(days=1)).date()
                _ag_prev = _logic_prev_slot_values(getattr(self, "ag_refs", {}), _pd, _yday)
                _xag_prev = _logic_prev_slot_values(getattr(self, "xag_refs", {}), _pd, _yday)
            except Exception:
                _prev_sub, _ag_prev, _xag_prev = "", {}, {}
        snap_rows = (
            snap_header +
            _snap_row(getattr(self, "ag_refs", {}), d_ag, "沪银", False, _ag_prev, _prev_sub, _in_closed) +
            _snap_row(getattr(self, "xag_refs", {}), d_xag, "伦敦银", True, _xag_prev, _prev_sub, _in_closed)
        )

        # 休市/周末补两行：金（24h 代币价）、银（金 ÷ 金银比推算），每个时点一格，与上面快照格对齐
        _ref_rows = ""
        closed_ref_html = ""
        try:
            _cr = getattr(self, "_closed_ref", None) or {}
            if _cr and _logic_closed_ref_needed(_dt.weekday(),
                                                self._is_market_holiday(_dt.date(), "AG")):
                (_gold_vals, _ag_vals, _ratio, _asof,
                 _prev_gold, _prev_ag, _prev_day) = self._ref_slot_now_values()
                _g_prev = {s: v for s, v in (_prev_gold or {}).items() if s in self.SNAP_SLOTS}
                _a_prev = {s: v for s, v in (_prev_ag or {}).items() if s in self.SNAP_SLOTS}
                _ref_sub = ("%s 时点价" % _prev_day[5:]) if _prev_day else ""
                _ref_rows = (_ref_row(_gold_vals, "金", 2, True, _g_prev, _ref_sub) +
                             _ref_row(_ag_vals, "银", 3, False, _a_prev, _ref_sub))
                _sub = _logic_closed_ref_sub_line(_ratio, _asof, str(_cr.get("when") or ""))
                closed_ref_html = (
                    f'<tr><td colspan="6" align="center" style="font-size: 9px; color: {_m}; '
                    f'padding: 1px 3px 5px 3px;">{_sub} · 单位 元/克</td></tr>'
                )
                # 汇率、来源这些细节不占版面，放鼠标悬停提示里
                self._closed_ref_tip = _logic_closed_ref_line(
                    "国际金", _cr.get("usd"), _cr.get("fx"),
                    source=str(_cr.get("src") or ""), when=str(_cr.get("when") or ""))
                if _ag_vals:
                    self._closed_ref_tip += "\n" + _logic_closed_ref_gram_line(
                        "白银（推算）", list(_ag_vals.values())[-1],
                        detail="金银比 %.1f · %s 收盘" % (_ratio, _asof or "最近交易日"),
                        note="非成交价")
        except Exception:
            _ref_rows, closed_ref_html = "", ""

        _tbl = ('width="100%%" cellspacing="0" cellpadding="0" style="font-family: Consolas, \'Microsoft YaHei\', sans-serif; background-color: transparent; border-collapse: collapse; line-height: 1.25;"')
        # 五时点快照格始终展示（含周末/节假日休市定格价），不再按周末折叠
        html_text = (
            f'<table {_tbl}>{main_rows}</table>'
            f'<table {_tbl}>{snap_rows}{_ref_rows}{closed_ref_html}</table>'
        )
        self.silver_board.setText(html_text)
        try:
            _tip = self._freshness_tooltip()
            _cr_tip = getattr(self, "_closed_ref_tip", "")
            if _cr_tip:
                _tip = _tip + "\n" + _cr_tip + "\n（代币参考价·非盘价，不写快照、不进基准）"
            self.silver_board.setToolTip(_tip)
        except Exception:
            pass

    def on_symbol_clicked(self, link):
        if not link.startswith("quote:"):
            return
        sym_key = link.split(":", 1)[1].strip().upper()
        mapping = {
            "AG": ("沪银", self.ag_contract, self.silver_data),
            "AU": ("沪金主力", self.au_contract, self.gold_data),
            "XAU": ("伦敦金 (XAUUSD)", "XAUUSD", self.xau_data),
            "XAG": ("伦敦银现 (AGUSDO)", "AGUSDO", self.xag_data),
            "IAU": ("IAU (LBMA黄金价格ETF)", "IAU", self.iau_data),
            "SLV": ("SLV (LBMA白银现货ETF)", "SLV", self.slv_data),
            "BTC": ("比特币 (BTCUSD)", "BTCUSD", self.btc_data),
        }
        if sym_key not in mapping:
            return
        disp_name, c_code, q_data = mapping[sym_key]
        if hasattr(self, "active_chart_dlg") and self.active_chart_dlg is not None:
            try:
                self.active_chart_dlg.close()
            except Exception:
                pass
        self.active_chart_dlg = IntradayChartDialog(sym_key, disp_name, c_code, q_data, self)
        geo = self.geometry()
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        popup_w = self.active_chart_dlg.width()
        if geo.x() - popup_w - 8 >= screen.left():
            px = geo.x() - popup_w - 8
        else:
            px = min(screen.right() - popup_w, geo.right() + 8)
        py = max(screen.top(), min(screen.bottom() - self.active_chart_dlg.height(), geo.y() + 120))
        self.active_chart_dlg.move(px, py)
        self.active_chart_dlg.show()

    def init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)

        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor("#38bdf8")))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(4, 4, 24, 24)
        painter.end()
        self.tray_icon.setIcon(QIcon(pixmap))

        tray_menu = QMenu()
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self.showNormal)
        tray_menu.addAction(show_action)

        ledger_action = QAction("交易台账", self)
        ledger_action.triggered.connect(self.open_ledger)
        tray_menu.addAction(ledger_action)

        settings_action = QAction("高级设置", self)
        settings_action.triggered.connect(self.open_settings)
        tray_menu.addAction(settings_action)

        tray_menu.addSeparator()
        quit_action = QAction("退出程序", self)
        quit_action.triggered.connect(self.real_quit)
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.setToolTip("桌面市场日历时钟 (运行中)")
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

    def _marquee_should_run(self):
        # 可见、未最小化、且非周末/节假日休市时才跑跑马灯动画
        try:
            if not self.isVisible() or self.isMinimized():
                return False
            _now = now_cn()
            if _now.weekday() >= 5 or self._is_market_holiday(_now.date(), "AG"):
                return False
            return True
        except Exception:
            return True

    def _sync_marquee_timer(self):
        try:
            if self._marquee_should_run():
                if not self.marquee_timer.isActive():
                    self.marquee_timer.start(180)
            elif self.marquee_timer.isActive():
                self.marquee_timer.stop()
        except Exception:
            pass

    def hideEvent(self, event):
        # 隐藏到托盘后暂停跑马灯动画与置顶检测定时器，避免不可见时空转
        try:
            self.marquee_timer.stop()
        except Exception:
            pass
        try:
            t = getattr(self, "_ontop_policy_timer", None)
            if t is not None and t.isActive():
                t.stop()
        except Exception:
            pass
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_marquee_timer()
        try:
            t = getattr(self, "_ontop_policy_timer", None)
            if t is not None and not t.isActive():
                t.start(1000)
            self._refresh_ontop_policy()
        except Exception:
            pass

    def changeEvent(self, event):
        super().changeEvent(event)
        try:
            from PyQt5.QtCore import QEvent
            if event.type() == QEvent.WindowStateChange:
                self._sync_marquee_timer()
        except Exception:
            pass

    def closeEvent(self, event: QCloseEvent):
        if self.is_forced_exit:
            self.save_settings()
            event.accept()
        else:
            event.ignore()
            self.hide()

    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self.showNormal()
                self.raise_()
                self.activateWindow()

    def real_quit(self):
        self.is_forced_exit = True
        self.save_settings()
        self._stall_save()
        try:
            self._memo_ui_timer.stop()
        except Exception:
            pass
        for _tname in ("timer", "marquee_timer", "_ontop_policy_timer"):
            try:
                getattr(self, _tname).stop()
            except Exception:
                pass
        try:
            self._pos_stop_evt.set()
        except Exception:
            pass
        try:
            dlg = getattr(self, "active_chart_dlg", None)
            if dlg is not None:
                evt = getattr(dlg, "_btc_stop_evt", None)
                if evt is not None:
                    evt.set()
                dlg.close()
                self.active_chart_dlg = None
        except Exception:
            pass
        # 等待持仓轮询线程退出（阻塞网络请求最长留 T_GCP 超时窗口），再回收
        if getattr(self, "_pos_thread", None) is not None:
            try:
                self._pos_thread.join(timeout=T_GCP + 2)
            except Exception:
                pass
        # 回收常驻持仓轮询线程池（不等待在途任务，跟随进程退出）
        try:
            self._pos_executor.shutdown(wait=False)
        except Exception:
            pass
        # 等待短命兜底/落存线程收尾，避免写台账中途被进程回收
        with getattr(self, "_aux_lock", threading.Lock()):
            aux_snapshot = list(self._aux_threads.values())
        for t in aux_snapshot:
            try:
                t.join(timeout=3)
            except Exception:
                pass

        for worker, thread in self._qthread_pairs:
            if worker:
                try:
                    worker.stop()
                except Exception:
                    pass
            if thread:
                try:
                    thread.quit()
                    if not thread.wait(800):
                        thread.terminate()
                        thread.wait(200)
                except Exception:
                    pass
        self._qthread_pairs.clear()

        try:
            self.tray_icon.hide()
        except Exception:
            pass
        QApplication.quit()

    
    def update_marquee_border(self):
        if getattr(self, "is_docked", False):
            return
        _mbg = (self.current_bg_color or "").lower()
        if _mbg == "#0b0b0d":
            if getattr(self, "_black_marquee", False):
                return
            self._black_marquee = True
            self.time_holiday_card.setStyleSheet(
                "QWidget { background-color:#161618; border-radius:8px; border:1px solid rgba(255,255,255,0.08); }"
            )
            return
        if _mbg == "#f3f5f8":
            self._black_marquee = False
            self.time_holiday_card.setStyleSheet(
                "QWidget { background-color:#ffffff; border-radius:8px; border:1px solid #dce1e9; }"
            )
            return
        if _mbg == "#16181c":
            self._black_marquee = False
            self.time_holiday_card.setStyleSheet(
                "QWidget { background-color:#23262b; border-radius:8px; border:1px solid #33363c; }"
            )
            return
        self._black_marquee = False
        self.marquee_step = (self.marquee_step + 1) % 360
        colors = ["#38bdf8", "#22c55e", "#fbbf24", "#f43f5e", "#c084fc", "#38bdf8"]
        c1 = colors[(self.marquee_step // 60) % len(colors)]
        c2 = colors[((self.marquee_step // 60) + 1) % len(colors)]
        if (c1, c2) == getattr(self, "_marquee_colors", None):
            return
        self._marquee_colors = (c1, c2)
        self.time_holiday_card.setStyleSheet(
            "QWidget {"
            "    background-color: #111927;"
            "    border-radius: 8px;"
            f"    border: 1.5px solid {c1};"
            f"    border-top: 2px solid {c2};"
            "}"
        )

    def _switch_theme(self, index):
        names = list(COLOR_THEMES.keys())
        if not (0 <= index < len(names)):
            return
        th = COLOR_THEMES[names[index]]
        with _cfg_lock:
            data = _load_cfg()
            data["theme_index"] = index
            _save_cfg(data)
        self.apply_theme(th["bg_color"], th["time_color"], th["card_bg"], th["accent"])

    def _open_skin_menu(self):
        menu = QMenu(self)
        a_light = QAction("同花顺浅色", self)
        a_dark = QAction("同花顺深色", self)
        a_light.triggered.connect(lambda: self._switch_theme(6))
        a_dark.triggered.connect(lambda: self._switch_theme(7))
        menu.addAction(a_light)
        menu.addAction(a_dark)
        menu.exec_(self.skin_btn.mapToGlobal(QPoint(0, self.skin_btn.height())))

    def apply_theme(self, bg_color, time_color, card_bg, accent):
        self.current_bg_color = bg_color
        self.current_time_color = time_color
        self.current_card_bg = card_bg
        self.current_accent = accent

        is_mecha = (bg_color.lower() == "#090d16")
        is_neon = (bg_color.lower() == "#0d1117")
        is_black = (bg_color.lower() == "#0b0b0d")
        is_tx_dark = (bg_color.lower() == "#16181c")
        is_light = (bg_color.lower() == "#f3f5f8")
        if is_black:
            self.container.setStyleSheet(
                "QWidget#MainContainer {"
                "    background-color: #0b0b0d;"
                "    border-radius: 10px;"
                "    border: 1px solid rgba(255,255,255,0.08);"
                "}"
            )
            black_card = "QWidget { background-color: #161618; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); }"
            self.time_holiday_card.setStyleSheet(black_card)
            self.silver_board.setStyleSheet("QLabel { background-color: #161618; border-radius: 8px; padding: 4px 4px; border: 1px solid rgba(255,255,255,0.08); }")
            self.status_card.setStyleSheet(black_card)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background-color: #161618; border-radius: 8px; padding: 4px 6px; border: 1px solid rgba(255,255,255,0.08); }")
            btn_black = "QPushButton { background:#1c1c1f; border:1px solid rgba(255,255,255,0.10); border-radius:5px; font-size:12px; font-weight:bold; color:#e5e5e7; } QPushButton:hover { background:rgba(229,72,77,0.12); border-color:rgba(229,72,77,0.45); color:#e5484d; }"
            for _bn in ("lock_btn", "dock_btn", "ledger_btn", "settings_btn", "close_btn", "cal_btn", "skin_btn"):
                if hasattr(self, _bn):
                    getattr(self, _bn).setStyleSheet(btn_black)
            if hasattr(self, "macro_toggle_btn"):
                self.macro_toggle_btn.setStyleSheet("QLabel { background: transparent; color: #9aa0a6; font-size: 10px; font-weight: bold; padding: 1px; } QLabel:hover { color: #e5484d; }")
            if hasattr(self, "visor_glow"):
                self.visor_glow.setBlurRadius(6)
                self.visor_glow.setOffset(0, 0)
                self.visor_glow.setColor(QColor(0, 0, 0, 60))
        elif is_neon:
            self.container.setStyleSheet(
                "QWidget#MainContainer {"
                "    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #161b22, stop:0.5 #0d1117, stop:1 #010409);"
                "    border-radius: 8px;"
                "    border: 1px solid rgba(56, 189, 248, 0.65);"
                "    border-top: 2px solid rgba(56, 189, 248, 0.95);"
                "    border-bottom: 2px solid rgba(244, 63, 94, 0.85);"
                "}"
            )
            neon_card_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #21262d, stop:1 #161b22)"
            self.time_holiday_card.setStyleSheet("QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(56, 189, 248, 0.55); border-top: 1px solid rgba(56, 189, 248, 0.90); }" % neon_card_bg)
            self.silver_board.setStyleSheet("QLabel { background: %s; border-radius: 6px; padding: 4px; border: 1px solid rgba(52, 211, 153, 0.45); border-left: 2px solid rgba(56, 189, 248, 0.85); }" % neon_card_bg)
            self.status_card.setStyleSheet("QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(56, 189, 248, 0.45); border-left: 2px solid rgba(244, 63, 94, 0.85); }" % neon_card_bg)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background: %s; border-radius: 6px; padding: 4px 6px; border: 1px solid rgba(56, 189, 248, 0.45); border-bottom: 1px solid rgba(192, 132, 252, 0.75); }" % neon_card_bg)
            if hasattr(self, "visor_glow"):
                self.visor_glow.setColor(QColor(56, 189, 248, 180))
        elif is_mecha:
            armor_grad = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1c273a, stop:0.18 #111927, stop:1 #0b101b)"
            self.time_holiday_card.setStyleSheet(
                "QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(251, 191, 36, 0.45); border-top: 1px solid rgba(251, 191, 36, 0.80); }" % armor_grad
            )
            self.silver_board.setStyleSheet(
                "QLabel { background: %s; border-radius: 6px; padding: 4px 4px; border: 1px solid rgba(148, 163, 184, 0.32); border-left: 2px solid rgba(56, 189, 248, 0.65); }" % armor_grad
            )
            self.status_card.setStyleSheet(
                "QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(148, 163, 184, 0.32); border-left: 2px solid rgba(239, 68, 68, 0.75); }" % armor_grad
            )
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet(
                    "QLabel { background: %s; border-radius: 6px; padding: 4px 6px; border: 1px solid rgba(148, 163, 184, 0.32); border-bottom: 1px solid rgba(56, 189, 248, 0.55); }" % armor_grad
                )
            if hasattr(self, "visor_glow"):
                self.visor_glow.setColor(QColor(251, 191, 36, 155))
        elif is_tx_dark:
            self.container.setStyleSheet(
                "QWidget#MainContainer {"
                "    background-color: #16181c;"
                "    border-radius: 10px;"
                "    border: 1px solid #3a3d43;"
                "}"
            )
            dark_card = "QWidget { background-color: #23262b; border-radius: 8px; border: 1px solid #33363c; }"
            self.time_holiday_card.setStyleSheet(dark_card)
            self.silver_board.setStyleSheet("QLabel { background-color: #23262b; border-radius: 8px; padding: 4px 4px; border: 1px solid #33363c; }")
            self.status_card.setStyleSheet(dark_card)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background-color: #23262b; border-radius: 8px; padding: 4px 6px; border: 1px solid #33363c; }")
            btn_tx = "QPushButton { background:#2f3540; border:1px solid #3d424b; border-radius:5px; font-size:12px; font-weight:bold; color:#e5e7eb; } QPushButton:hover { background:rgba(229,72,77,0.14); border-color:rgba(229,72,77,0.45); color:#e5484d; }"
            for _bn in ("lock_btn", "dock_btn", "ledger_btn", "settings_btn", "close_btn", "cal_btn", "skin_btn"):
                if hasattr(self, _bn):
                    getattr(self, _bn).setStyleSheet(btn_tx)
            if hasattr(self, "macro_toggle_btn"):
                self.macro_toggle_btn.setStyleSheet("QLabel { background: transparent; color: #9aa1ab; font-size: 10px; font-weight: bold; padding: 1px; } QLabel:hover { color: #38bdf8; }")
            if hasattr(self, "visor_glow"):
                self.visor_glow.setBlurRadius(6)
                self.visor_glow.setOffset(0, 0)
                self.visor_glow.setColor(QColor(0, 0, 0, 70))
        elif is_light:
            self.container.setStyleSheet(
                "QWidget#MainContainer {"
                "    background-color: #f3f5f8;"
                "    border-radius: 10px;"
                "    border: 1px solid #d5dbe4;"
                "}"
            )
            light_card = "QWidget { background-color: #ffffff; border-radius: 8px; border: 1px solid #dce1e9; }"
            self.time_holiday_card.setStyleSheet(light_card)
            self.silver_board.setStyleSheet("QLabel { background-color: #ffffff; border-radius: 8px; padding: 4px 4px; border: 1px solid #dce1e9; }")
            self.status_card.setStyleSheet(light_card)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background-color: #ffffff; border-radius: 8px; padding: 4px 6px; border: 1px solid #dce1e9; }")
            btn_light = "QPushButton { background:#dbe7f5; border:1px solid #c3d6ee; border-radius:5px; font-size:12px; font-weight:bold; color:#1e4fa3; } QPushButton:hover { background:#1e4fa3; border-color:#1e4fa3; color:#ffffff; }"
            for _bn in ("lock_btn", "dock_btn", "ledger_btn", "settings_btn", "close_btn", "cal_btn", "skin_btn"):
                if hasattr(self, _bn):
                    getattr(self, _bn).setStyleSheet(btn_light)
            if hasattr(self, "macro_toggle_btn"):
                self.macro_toggle_btn.setStyleSheet("QLabel { background: transparent; color: #6b7280; font-size: 10px; font-weight: bold; padding: 1px; } QLabel:hover { color: #1e4fa3; }")
            if hasattr(self, "visor_glow"):
                self.visor_glow.setBlurRadius(4)
                self.visor_glow.setOffset(0, 0)
                self.visor_glow.setColor(QColor(255, 255, 255, 90))
        else:
            self.container.setStyleSheet(
                "QWidget#MainContainer {"
                "    background-color: %s;"
                "    border-radius: 12px;"
                "    border: 1px solid rgba(56, 189, 248, 0.55);"
                "}" % bg_color
            )
            self.time_holiday_card.setStyleSheet("QWidget { background-color: %s; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg)
            self.silver_board.setStyleSheet("QLabel { background-color: %s; border-radius: 8px; padding: 4px 4px; border: 1px solid rgba(52, 211, 153, 0.35); }" % card_bg)
            self.status_card.setStyleSheet("QWidget { background-color: %s; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background-color: %s; border-radius: 8px; padding: 4px 6px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg)
            if hasattr(self, "visor_glow"):
                c = QColor(time_color)
                c.setAlpha(120)
                self.visor_glow.setColor(c)

        # 12 月新增卡片：随主题底色兜底
        if is_black:
            fund_sheet = "QWidget { background-color: #161618; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); }"
            sum_sheet = "QWidget#summaryCard { background-color: #161618; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); }"
        elif is_tx_dark:
            fund_sheet = "QWidget { background-color: #23262b; border-radius: 8px; border: 1px solid #33363c; }"
            sum_sheet = "QWidget#summaryCard { background-color: #23262b; border-radius: 8px; border: 1px solid #33363c; }"
        elif is_light:
            fund_sheet = "QWidget { background-color: #ffffff; border-radius: 8px; border: 1px solid #dce1e9; }"
            sum_sheet = "QWidget#summaryCard { background-color: #ffffff; border-radius: 8px; border: 1px solid #dce1e9; }"
        else:
            fund_sheet = "QWidget { background-color: %s; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg
            sum_sheet = "QWidget#summaryCard { background-color: %s; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg
        if hasattr(self, "fund_card"):
            self.fund_card.setStyleSheet(fund_sheet)
        if hasattr(self, "summary_card"):
            self.summary_card.setStyleSheet(sum_sheet)

        if is_light:
            self._th_text = "#1f2937"
            self._th_muted = "#6b7280"
            self._th_accent = "#1e4fa3"
        elif is_tx_dark:
            self._th_text = "#e5e7eb"
            self._th_muted = "#9aa1ab"
            self._th_accent = "#38bdf8"
        else:
            self._th_text = AR_TEXT
            self._th_muted = AR_MUTED
            self._th_accent = AR_ACCENT

        # 主题字段就绪后，按当前主题重绘已有备忘行，避免首屏残留旧色/浅色文字
        if hasattr(self, "memo_rows"):
            for _mr in self.memo_rows:
                if _mr.get("text"):
                    self._memo_render(_mr)

        for _sl in ("stock_status_label", "silver_status_label"):
            if hasattr(self, _sl):
                getattr(self, _sl).setStyleSheet(
                    "color: %s; font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; border: none; background: transparent;" % self._th_text
                )

        if hasattr(self, "memo_add_btn"):
            if is_light:
                self.memo_add_btn.setStyleSheet(
                    "QPushButton { background:#e8f0fb; border:1px solid #c3d6ee; border-radius:7px; color:#1e4fa3; font-size:12px; font-weight:bold; padding:0px 6px; }"
                    "QPushButton:hover { background:#dbe7f5; border:1px solid #1e4fa3; color:#1e4fa3; }"
                    "QPushButton:pressed { background:#1e4fa3; color:#ffffff; }"
                )
            elif is_tx_dark:
                self.memo_add_btn.setStyleSheet(
                    "QPushButton { background:#23262b; border:1px solid #33363c; border-radius:7px; color:#e5e7eb; font-size:12px; font-weight:bold; padding:0px 6px; }"
                    "QPushButton:hover { background:#2f3540; border:1px solid #38bdf8; color:#e5e7eb; }"
                    "QPushButton:pressed { background:#38bdf8; color:#0b0b0d; }"
                )
            else:
                self.memo_add_btn.setStyleSheet(MEMO_ADD_QSS)

        self.update_clock()

    def _apply_top_transparent(self, on):
        """折叠窄条时把容器、时钟卡和按钮行置透明；展开时恢复原主题样式。"""
        if on:
            try:
                self.container.setStyleSheet(
                    "QWidget#MainContainer { background: transparent; border: none; border-radius: 8px; }"
                )
                self.time_holiday_card.setStyleSheet("background: transparent; border: none;")
                # 透明背景下用深色小投影衬托文字，替代原黄色发光，提升可读性
                self.visor_glow.setColor(QColor(0, 0, 0, 210))
                self.visor_glow.setBlurRadius(5)
                self.visor_glow.setOffset(0, 0)
                btn_colors = {
                    self.lock_btn: "#e2e8f0",
                    self.dock_btn: "#e2e8f0",
                    self.ledger_btn: "#38bdf8",
                    self.settings_btn: "#94a3b8",
                    self.close_btn: "#94a3b8",
                    self.skin_btn: "#38bdf8",
                }
                for b, color in btn_colors.items():
                    b.setStyleSheet(
                        "QPushButton { background: transparent; border: none; color: %s; }"
                        "QPushButton:hover { background-color: rgba(255,255,255,0.12); border-radius: 4px; }" % color
                    )
            except Exception:
                pass
        else:
            self.apply_theme(self.current_bg_color, self.current_time_color,
                             self.current_card_bg, self.current_accent)

    def _get_top_center_x(self, width):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        return screen.left() + max(0, (screen.width() - width) // 2)

    def _container_real_height(self):
        """布局激活后按可见子部件固有高度求和，规避富文本 QLabel sizeHint 虚高或部件被拉伸造成的底部留白。"""
        try:
            lay = self.container.layout()
            if not lay:
                return 0
            total, vis = 0, 0
            for i in range(lay.count()):
                it = lay.itemAt(i)
                w = it.widget()
                if w is not None and w.isVisible():
                    hh = max(w.height(), w.sizeHint().height())
                    total += max(0, hh)
                    vis += 1
            sp = lay.spacing()
            total += sp * max(0, vis - 1)
            m = lay.contentsMargins()
            total += m.top() + m.bottom()
            return total
        except Exception:
            return 0

    def _get_expanded_size(self):
        # 1. 解除高度方向的上下限锁定，宽度始终锁死 366，避免布局按虚高 sizeHint 临时把窗口撑宽
        self.setMinimumSize(0, 0)
        self.setMaximumSize(366, 16777215)
        if hasattr(self, 'container') and self.container is not None:
            self.container.setMinimumSize(0, 0)
            self.container.setMaximumSize(366, 16777215)
            if self.container.layout():
                self.container.layout().setContentsMargins(10, 8, 10, 10)
                self.container.layout().setSpacing(7)
                self.container.layout().invalidate()
                self.container.layout().activate()
        if self.layout():
            self.layout().invalidate()
            self.layout().activate()
        QApplication.processEvents()

        # 2. 基于当前所有可见子面板真实内容动态计算展开宽度与高度（兼容屏幕可用高度上限与安全边距）
        target_w = 366
        hint_h = self.sizeHint().height()
        if hasattr(self, 'container') and self.container is not None and self.layout():
            m = self.layout().contentsMargins()
            c_real_h = self._container_real_height()
            if c_real_h > 0:
                hint_h = c_real_h + m.top() + m.bottom()
            else:
                c_hint_h = self.container.sizeHint().height()
                hint_h = max(hint_h, c_hint_h + m.top() + m.bottom())
        if hint_h <= 120:
            hint_h = 740
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        max_avail_h = max(240, screen.height() - 24)
        target_h = min(hint_h, max_avail_h)
        return target_w, target_h

    def _set_dock_widgets_visible(self, visible):
        dock_cards = ('status_card', 'silver_board', 'fund_card', 'macro_card', 'macro_board')
        if not visible:
            # 收起顺序：先隐藏子面板 -> 再收紧容器与主窗口尺寸限制 -> 最后刷新布局
            for w_name in dock_cards:
                w = getattr(self, w_name, None)
                if w is not None:
                    w.setVisible(False)
            if hasattr(self, 'macro_toggle_btn') and self.macro_toggle_btn is not None:
                self.macro_toggle_btn.setVisible(False)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 150)
                if self.container.layout():
                    self.container.layout().setContentsMargins(10, 4, 10, 4)
                    self.container.layout().setSpacing(0)
                    self.container.layout().invalidate()
                    self.container.layout().activate()
            if self.layout():
                self.layout().invalidate()
                self.layout().activate()
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 150)
        else:
            # 展开顺序：先彻底释放主窗口与容器的 min/max 限制并恢复边距 -> 再逐个显示子面板 -> 最后刷新布局
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 16777215)
                if self.container.layout():
                    self.container.layout().setContentsMargins(10, 8, 10, 10)
                    self.container.layout().setSpacing(7)
            for w_name in dock_cards:
                w = getattr(self, w_name, None)
                if w is not None:
                    w.setVisible(True)
            if hasattr(self, 'container') and self.container is not None and self.container.layout():
                self.container.layout().invalidate()
                self.container.layout().activate()
            if self.layout():
                self.layout().invalidate()
                self.layout().activate()

    def _apply_dock_geometry(self, x, y, w, h):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        # 兼容 Windows DPI/DWM 边框与底部任务栏可用高度，避免 setGeometry 因高度超出可用区域或 min/max 约束冲突而触发警告
        max_avail_h = max(240, screen.height() - 24)
        w = max(366, int(w))
        h = int(h)
        if self.is_docked and h <= 180:
            h = max(36, min(h, 150))
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 16777215)
            x = max(screen.left(), min(int(x), screen.right() - w + 1))
            y = screen.top()
            self.setGeometry(x, y, w, h)
            self.setMaximumWidth(w)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMaximumWidth(w)
        else:
            h = max(200, min(h, max_avail_h))
            self.setMinimumSize(0, 0)
            self.setMaximumSize(w, 16777215)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(w, 16777215)
            x = max(screen.left(), min(int(x), screen.right() - w + 1))
            y = max(screen.top(), min(int(y), screen.top() + max(0, screen.height() - h)))
            self.setGeometry(x, y, w, h)
            self.setMaximumWidth(w)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMaximumWidth(w)

    def _expand_dock_now(self):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        top_y = screen.top()
        self._set_dock_widgets_visible(True)
        full_w, full_h = self._get_expanded_size()
        expand_x = self._get_top_center_x(full_w)
        self._apply_dock_geometry(expand_x, top_y, full_w, full_h)
        self._apply_top_transparent(False)

    def _collapse_dock_now(self):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        top_y = screen.top()
        docked_h = 150
        docked_w = 366
        self._set_dock_widgets_visible(False)
        docked_x = self._get_top_center_x(docked_w)
        self._apply_dock_geometry(docked_x, top_y, docked_w, docked_h)
        self._apply_top_transparent(True)

    def toggle_dock(self):
        if not self.is_docked:
            self.normal_geometry = self.geometry()
            self.is_docked = True
            self.dock_btn.setText("▼")
            self._collapse_dock_now()
        else:
            self.is_docked = False
            self.dock_btn.setText("▲")
            self._expand_dock_now()
        self.save_settings()
        self.update_clock()

    def enterEvent(self, event):
        # 停靠收起状态下，鼠标移入保持收起，仅通过点击向下按钮展开
        super().enterEvent(event)

    def leaveEvent(self, event):
        # 鼠标移出不再自动改变展开/收起状态，完全由按钮点击控制
        super().leaveEvent(event)

    def toggle_lock(self):
        self.is_locked = not self.is_locked
        if self.is_locked:
            self.lock_btn.setText("[锁]")
        else:
            self.lock_btn.setText("[开]")
        self.save_settings()

    def open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec_()

    def show_calendar(self):
        dialog = MarketCalendarDialog(self)
        dialog.exec_()

    def open_ledger(self):
        try:
            dlg = TradeLedgerDialog(self)
            self.ledger_dlg = dlg
            dlg.exec_()
        except Exception as e:
            log_error(e, "open_ledger")
        finally:
            # 模态关闭后释放引用，避免指向已销毁的 QDialog
            self.ledger_dlg = None

    def _is_market_holiday(self, date, mtype):
        return _logic_is_market_holiday(HOLIDAY_SCHEDULE, date, mtype)

    def _night_rollover_valid(self, day):
        """周六凌晨(≤02:30)是否还在延续前一日夜盘：要求前一自然日是 AG 交易日。

        周五本身休市（如元旦）时节前最后一晚的夜盘已取消，不能显示"交易中"。"""
        return _logic_night_rollover_valid(
            day, lambda d: self._is_market_holiday(d, "AG"))

    def _next_open_after_holiday(self, now, mtype):
        """向后找下一非周末、非节假日交易日，返回 (is_open, label, countdown)。"""
        open_min = 0 if mtype == "AG" else 30
        d = now.date()
        for _ in range(15):
            if d.weekday() < 5 and not self._is_market_holiday(d, mtype):
                next_open = datetime.datetime.combine(d, datetime.time(9, open_min))
                diff = next_open - now
                s = int(max(diff.total_seconds(), 0))
                dd = s // 86400
                hh = (s % 86400) // 3600
                mm = (s % 3600) // 60
                label = "贵金属期货：节假日休市" if mtype == "AG" else "股市：节假日休市"
                return False, label, f"距下一交易日开盘 {dd}天 {hh:02d}时{mm:02d}分"
            d += datetime.timedelta(days=1)
        return False, "已休市", ""

    def get_market_countdown(self, now, market_type="AG"):
        now = now.replace(tzinfo=None)  # combine 出的开盘时间为 naive，差值比较保持同型
        t = now.time()
        weekday = now.weekday()
        
        if market_type == "AG":
            if weekday == 5 and t <= datetime.time(2, 30) and self._night_rollover_valid(now.date()):
                close_dt = datetime.datetime.combine(now.date(), datetime.time(2, 30))
                diff = close_dt - now
                if diff.total_seconds() > 0:
                    s = int(diff.total_seconds())
                    return True, "贵金属期货：交易中 (Live)", f"距收盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            
            if weekday == 5 or weekday == 6:
                days_ahead = 2 if weekday == 5 else 1
                next_open = datetime.datetime.combine(now.date() + datetime.timedelta(days=days_ahead), datetime.time(9, 0))
                diff = next_open - now
                s = int(diff.total_seconds())
                d = s // 86400
                h = (s % 86400) // 3600
                m = (s % 3600) // 60
                tomorrow_tip = "明天周日休市 · " if weekday == 5 else ""
                return False, "贵金属期货：周末休市", f"{tomorrow_tip}距下周一开盘 {d}天 {h:02d}时{m:02d}分"

            if self._is_market_holiday(now.date(), "AG"):
                return self._next_open_after_holiday(now, "AG")

            s_m_open = datetime.datetime.combine(now.date(), datetime.time(9, 0))
            s_m_rest_start = datetime.datetime.combine(now.date(), datetime.time(10, 15))
            s_m_rest_end = datetime.datetime.combine(now.date(), datetime.time(10, 30))
            s_m_close = datetime.datetime.combine(now.date(), datetime.time(11, 30))
            s_a_open = datetime.datetime.combine(now.date(), datetime.time(13, 30))
            s_a_close = datetime.datetime.combine(now.date(), datetime.time(15, 0))
            s_n_open = datetime.datetime.combine(now.date(), datetime.time(21, 0))
            s_n_close = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time(2, 30))
            
            if t <= datetime.time(2, 30):
                close_dt = datetime.datetime.combine(now.date(), datetime.time(2, 30))
                diff = close_dt - now
                s = int(diff.total_seconds())
                return True, "贵金属期货：交易中 (Live)", f"距收盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(2, 30) < t < datetime.time(9, 0):
                diff = s_m_open - now
                s = int(diff.total_seconds())
                return False, "贵金属期货：早盘休市", f"距开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(9, 0) <= t < datetime.time(10, 15):
                diff = s_m_rest_start - now
                s = int(diff.total_seconds())
                return True, "贵金属期货：交易中 (Live)", f"距小节休息 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(10, 15) <= t < datetime.time(10, 30):
                diff = s_m_rest_end - now
                s = int(diff.total_seconds())
                return False, "贵金属期货：小节休息", f"距开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(10, 30) <= t <= datetime.time(11, 30):
                diff = s_m_close - now
                s = int(diff.total_seconds())
                return True, "贵金属期货：交易中 (Live)", f"距休市 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(11, 30) < t < datetime.time(13, 30):
                diff = s_a_open - now
                s = int(diff.total_seconds())
                return False, "贵金属期货：午间休市", f"距开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(13, 30) <= t <= datetime.time(15, 0):
                diff = s_a_close - now
                s = int(diff.total_seconds())
                return True, "贵金属期货：交易中 (Live)", f"距收盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(15, 0) < t < datetime.time(21, 0):
                # 周五晚 21:00 仍有夜盘（至次日02:30），不得按周末休市跳到周一
                diff = s_n_open - now
                s = int(diff.total_seconds())
                return False, "贵金属期货：日间休市", f"距夜盘开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(21, 0) <= t <= datetime.time(23, 59, 59):
                diff = s_n_close - now
                s = int(diff.total_seconds())
                return True, "贵金属期货：交易中 (Live)", f"距收盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
                
        elif market_type == "A":
            if weekday >= 5:
                days_ahead = 2 if weekday == 5 else 1
                next_open = datetime.datetime.combine(now.date() + datetime.timedelta(days=days_ahead), datetime.time(9, 30))
                diff = next_open - now
                s = int(diff.total_seconds())
                d = s // 86400
                h = (s % 86400) // 3600
                m = (s % 3600) // 60
                tomorrow_tip = "明天周日休市 · " if weekday == 5 else ""
                return False, "股市：周末休市", f"{tomorrow_tip}距下周一开盘 {d}天 {h:02d}时{m:02d}分"

            if self._is_market_holiday(now.date(), "A"):
                return self._next_open_after_holiday(now, "A")

            s_m_open = datetime.datetime.combine(now.date(), datetime.time(9, 30))
            s_m_close = datetime.datetime.combine(now.date(), datetime.time(11, 30))
            s_a_open = datetime.datetime.combine(now.date(), datetime.time(13, 0))
            s_a_close = datetime.datetime.combine(now.date(), datetime.time(15, 0))
            
            if t < datetime.time(9, 30):
                diff = s_m_open - now
                s = int(diff.total_seconds())
                return False, "股市：未开盘", f"距开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(9, 30) <= t <= datetime.time(11, 30):
                diff = s_m_close - now
                s = int(diff.total_seconds())
                return True, "股市：交易中 (Live)", f"距午休 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(11, 30) < t < datetime.time(13, 0):
                diff = s_a_open - now
                s = int(diff.total_seconds())
                return False, "股市：午间休市", f"距开盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            elif datetime.time(13, 0) <= t <= datetime.time(15, 0):
                diff = s_a_close - now
                s = int(diff.total_seconds())
                return True, "股市：交易中 (Live)", f"距收盘 {s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
            else:
                if weekday == 4:
                    next_open = datetime.datetime.combine(now.date() + datetime.timedelta(days=3), datetime.time(9, 30))
                    diff = next_open - now
                    s = int(diff.total_seconds())
                    d = s // 86400
                    h = (s % 86400) // 3600
                    m = (s % 3600) // 60
                    return False, "股市：已收盘", f"明天周六休市 · 距下周一开盘 {d}天 {h:02d}时{m:02d}分"
                else:
                    next_open = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time(9, 30))
                    diff = next_open - now
                    s = int(diff.total_seconds())
                    h = s // 3600
                    m = (s % 3600) // 60
                    return False, "股市：已收盘", f"距开盘 {h:02d}时{m:02d}分"
                
        return False, "已休市", ""

    def _update_screen_guard(self, now):
        """交易中显示器常亮（从不关屏）；休市起宽限 15 分钟，之后恢复 15 分钟自动关屏。"""
        try:
            RESTORE_SECONDS = 900  # 休市后恢复的关屏超时（15 分钟）
            GRACE_SECONDS = 15 * 60
            is_open, _, _ = self.get_market_countdown(now, "AG")
            if is_open:
                target = 0
                self._screen_guard_off_dt = None
            else:
                if self._screen_guard_off_dt is None:
                    self._screen_guard_off_dt = now
                grace = (now - self._screen_guard_off_dt).total_seconds()
                target = 0 if grace < GRACE_SECONDS else RESTORE_SECONDS
            if self._screen_guard_mode != target:
                # powercfg /change 超时单位是分钟；0 表示常亮，900 秒换算为 15 分钟
                # 丢到独立短线程执行，避免极端情况下卡住主线程
                self._screen_guard_mode = target
                pcfg_min = 0 if target == 0 else target // 60

                def _apply_pwr():
                    try:
                        subprocess.run(["powercfg", "/change", "monitor-timeout-ac", str(pcfg_min)],
                                       capture_output=True, timeout=10,
                                       creationflags=0x08000000)  # CREATE_NO_WINDOW，后台静默不弹控制台
                    except Exception:
                        pass
                threading.Thread(target=_apply_pwr, daemon=True).start()
        except Exception:
            pass

    def update_clock(self):
        now = now_cn()
        self._update_screen_guard(now)
        self.check_local_reminder(now)
        self._check_stall_alerts(time.time())
        self._stall_save_tick += 1
        if self._stall_save_tick >= 60:
            self._stall_save_tick = 0
            self._stall_save()
        if not getattr(self, "_refs_loaded", False):
            return
        self.update_xag_refs(now)
        self.update_xau_refs(now)
        self.update_ag_refs(now)
        self.update_au_refs(now)
        self.update_btc_refs(now)
        ag_sym = self._position_ag_contract(self.silver_data)
        if ag_sym:
            self._collect_snapshots(self.ag_refs, "ag_refs", "futures", ag_sym, self.silver_data, now)
        self._collect_snapshots(self.xag_refs, "xag_refs", "global", "XAG", self.xag_data, now)
        self._maybe_sync_refs_cloud(now)
        week_days = ['星期一','星期二','星期三','星期四','星期五','星期六','星期日']
        
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%Y年%m月%d日") + " " + week_days[now.weekday()]
        self.update_next_holiday(now)
        # 收起（停靠）态：顶部卡底部显示伦敦银现现价+较基准；展开态：保持原节假日提示
        if getattr(self, "is_docked", False):
            # 较上一收盘时点基准的涨跌（与行情卡片同口径）
            _xag_ref_html = ""
            try:
                _hhmm = now.strftime("%H:%M")
                _slot = self._ref_slot_now(_hhmm)
                _xref = (self.xag_refs or {}).get(_slot) if _slot else None
                _cur = safe_float(self.xag_data.get("price", 0), 0.0)
                _day = now.strftime("%Y-%m-%d")
                _prev = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                if _xref and _xref.get("price") and _cur > 0 and self._ref_date_fresh(_slot, _xref, _day, _prev, _hhmm):
                    _base = float(_xref["price"])
                    if _base > 0:
                        _rpct = (_cur - _base) / _base * 100.0
                        _rsign = "+" if _rpct >= 0 else ""
                        _rcolor = self._pct_color(_rpct, AR_MUTED)
                        _pstr = str(self.xag_data.get("price", "") or "")
                        _dec = len(_pstr.split(".")[1]) if "." in _pstr else 2
                        _base_s = f"{_base:.{_dec}f}"
                        _xag_ref_html = f' <span style="color:{_rcolor}; font-size:13px; font-weight:normal;">较{_slot}({_base_s}) {_rsign}{_rpct:.2f}%</span>'
            except Exception:
                _xag_ref_html = ""
        _bg = (self.current_bg_color or "").lower()
        _black = _bg == "#0b0b0d"
        _light = _bg == "#f3f5f8"
        _tx = _bg == "#16181c"
        _mono = _black or _light or _tx
        _clock_mono = _black
        _t = getattr(self, "_th_text", AR_TEXT)
        _m = getattr(self, "_th_muted", AR_MUTED)
        _dock = getattr(self, "is_docked", False)
        _date_c = "#ffffff" if _dock else _t
        if _dock:
            ag_footer_html = f'<span style="color:{_date_c}; font-size:26px; font-weight:bold;">{str(self.xag_data.get("price", "--"))}</span>{_xag_ref_html}'
        else:
            ag_footer_html = f'<span style="color:{_t};">{getattr(self, "cached_holiday_text", "距离下一节假日：元旦")}</span>'

        self.hud_pulse_on = not getattr(self, 'hud_pulse_on', True)
        _dot_c = _m if _mono else "#38bdf8"
        pulse_dot = f'<span style="color: {_dot_c};">●</span>' if self.hud_pulse_on else '<span style="color: #3f4753;">●</span>'
        amber_dot = f'<span style="color: {_m};">◆</span>' if self.hud_pulse_on else '<span style="color: #3f4753;">◆</span>'

        if _clock_mono:
            colored_time = "".join(f'<span style="color: {_t};">{ch}</span>' for ch in time_str)
        elif _light:
            colors_rainbow = ["#e11d48", "#d97706", "#16a34a", "#0284c7", "#0284c7", "#9333ea", "#e11d48", "#d97706"]
            colored_time = "".join(f'<span style="color: {colors_rainbow[(i + now.second) % len(colors_rainbow)]};">{ch}</span>' for i, ch in enumerate(time_str))
        else:
            colors_rainbow = ["#f43f5e", "#fbbf24", "#22c55e", "#38bdf8", "#38bdf8", "#c084fc", "#f43f5e", "#fbbf24"]
            colored_time = "".join(f'<span style="color: {colors_rainbow[(i + now.second) % len(colors_rainbow)]};">{ch}</span>' for i, ch in enumerate(time_str))

        html = _CLOCK_HTML_TPL % (_m, amber_dot, pulse_dot, _t, colored_time, _date_c, date_str, _date_c, ag_footer_html)

        self.time_holiday_board.setText(html)
        self.update_macro_countdown(now)

        is_a_open, a_status, a_countdown = self.get_market_countdown(now, market_type="A")
        is_ag_open, ag_status, ag_countdown = self.get_market_countdown(now, market_type="AG")

        a_led = pulse_dot if is_a_open else '<span style="color: #3f4753;">●</span>'
        ag_led = pulse_dot if is_ag_open else '<span style="color: #3f4753;">●</span>'
        ag_cd_str = f" ({ag_countdown})" if ag_countdown else ""
        a_cd_str = f" ({a_countdown})" if a_countdown else ""
        self._sync_marquee_timer()
        # 休市期间后台补参考金价（内部按 60 秒节流 + 单线程），盘内自动跳过
        self._maybe_refresh_closed_ref(now)
        self._maybe_refresh_ratio(now)
        self._maybe_fill_ref_slots(now)
        # 新鲜度状态点随时间变黄/变灰：每 5 秒重渲染行情板（行情回调之外的时间驱动刷新）
        if now.second % 5 == 0 and self.isVisible():
            self.update_silver_board_ui()
        self.stock_status_label.setText(f"{a_led} <span style='color: {_t};'>{a_status}</span> <span style='color: {_m}; font-size: 11px;'>{a_cd_str}</span>")
        _ag_st_c = _t if _mono else "#38bdf8"
        self.silver_status_label.setText(f"{ag_led} <span style='color: {_ag_st_c};'>{ag_status}</span> <span style='color: {_m}; font-size: 11px;'>{ag_cd_str}</span>")

    def on_macro_results_updated(self, payload):
        if isinstance(payload, dict) and "results" in payload:
            self.macro_results.update(payload.get("results") or {})
            self.macro_judgments.update(payload.get("judgments") or {})
        else:
            self.macro_results.update(payload)
        self.update_macro_countdown(now_cn())

    def update_macro_countdown(self, now):
        now = now.replace(tzinfo=None)  # 事件时间为 naive，差值比较保持同型
        MACRO_GRACE_SEC = 24 * 3600  # 已公布事件挂 24 小时内保留公布状态，超 24h 切下期倒计时
        upcoming = []
        macro_list = get_dynamic_macro_events()
        for ev in macro_list:
            diff = ev["time"] - now
            rolled = False
            if diff.total_seconds() <= 0 and -diff.total_seconds() > MACRO_GRACE_SEC:
                nxt = ev.get("next_time")
                if nxt:
                    diff = nxt - now
                    rolled = True
            ev_disp = dict(ev)
            ev_disp["_rolled"] = rolled
            upcoming.append((ev_disp, diff))

        # 排序：公布后 12 小时内的已公布事件置顶（收起态优先看刚出的结果）；
        # 未公布事件居中按临近程度排；超过 12 小时的旧已公布事件让位、排末尾，不移除。
        RECENT_SEC = 12 * 3600
        def _rank(item):
            ev, diff = item
            sec = diff.total_seconds()
            if sec <= 0:
                ago = -sec
                return (0 if ago <= RECENT_SEC else 2, ago)
            return (1, sec)
        upcoming.sort(key=_rank)
        upcoming = upcoming[:7]

        def _fmt_cd(sec_val):
            days = sec_val // 86400
            hours = (sec_val % 86400) // 3600
            mins = (sec_val % 3600) // 60
            secs = sec_val % 60
            if days > 0:
                return "%d天 %02d时%02d分" % (days, hours, mins)
            elif hours > 0:
                return "%02d时%02d分%02d秒" % (hours, mins, secs)
            else:
                return "<span style='color: #ef4444;'>%02d分%02d秒</span>" % (mins, secs)

        def _fmt_ago(sec_val):
            sec_val = max(0, int(sec_val))
            days = sec_val // 86400
            hours = (sec_val % 86400) // 3600
            mins = (sec_val % 3600) // 60
            secs = sec_val % 60
            if days > 0:
                return "%d天%d时前" % (days, hours)
            elif hours > 0:
                return "%d时%02d分前" % (hours, mins)
            elif mins > 0:
                return "%d分%02d秒前" % (mins, secs)
            else:
                return "%d秒前" % secs

        if upcoming:
            expanded = getattr(self, "macro_expanded", False)
            visible = upcoming if expanded else upcoming[:1]
            _bg = (self.current_bg_color or "").lower()
            _black = _bg == "#0b0b0d"; _light = _bg == "#f3f5f8"; _tx = _bg == "#16181c"
            _mono = _black or _light or _tx
            _t = getattr(self, "_th_text", AR_TEXT); _m = getattr(self, "_th_muted", AR_MUTED)
            _a = getattr(self, "_th_accent", AR_ACCENT)
            _bd = "#dce1e9" if _light else ("#33363c" if _tx else "#1f232b")
            _res_c = _t if _mono else "#38bdf8"
            _mtitle_c = _a if _mono else "#38bdf8"
            rows_html = ""
            for idx, (ev, diff) in enumerate(visible):
                ev_name = ev["name"]
                b_top = "border-top: 1px dashed rgba(255,255,255,0.12);" if idx > 0 else ""
                short_name = _MACRO_SHORT.get(ev_name, ev_name)
                a_link = f'<a href="macro:{ev_name}" style="color: {_t}; text-decoration: none;">{short_name}</a>'
                judge = self.macro_judgments.get(ev_name, "")
                left_cell = f"{a_link} {judge}" if judge else a_link

                if diff.total_seconds() <= 0:
                    res_str = self.macro_results.get(ev_name, "已公布: 数据正在同步中")
                    ago_sec = int(-diff.total_seconds())
                    ago_str = f" <span style='color: {_m}; font-size: 10px;'>· {_fmt_ago(ago_sec)}</span>"
                    rows_html += (
                        f'<tr>'
                        f'<td align="left" width="36%" style="white-space: nowrap; font-size: 11px; font-weight: bold; color: {_t}; padding: 1px 2px; {b_top}">{left_cell}</td>'
                        f'<td align="right" width="64%" style="white-space: nowrap; font-size: 11px; font-weight: bold; color: {_res_c}; padding: 1px 2px; {b_top}">{res_str}{ago_str}</td>'
                        f'</tr>'
                    )
                else:
                    sec = int(diff.total_seconds())
                    cd_main = _fmt_cd(sec)
                    next_ev_dt = None if ev.get("_rolled") else ev.get("next_time")
                    if next_ev_dt:
                        next_sec = int((next_ev_dt - now).total_seconds())
                        cd_str = f"{cd_main} <span style='color: {_m}; font-size: 10px;'>(下次: {_fmt_cd(next_sec)})</span>"
                    else:
                        cd_str = cd_main
                    rows_html += (
                        f'<tr>'
                        f'<td align="left" width="36%" style="white-space: nowrap; font-size: 11px; font-weight: bold; color: {_t}; padding: 1px 2px; {b_top}">{a_link}</td>'
                        f'<td align="right" width="64%" style="white-space: nowrap; font-size: 11px; font-weight: bold; color: {_m}; padding: 1px 2px; {b_top}">{cd_str}</td>'
                        f'</tr>'
                    )
                    
            html = (
                '<table width="100%%" cellspacing="0" cellpadding="0" style="font-family: Consolas, \'Microsoft YaHei\', sans-serif; border-collapse: collapse; line-height: 1.15;">'
                f'<tr><td colspan="2" align="center" style="font-size: 11px; font-weight: bold; color: {_mtitle_c}; padding: 0 0 1px 0; border-bottom: 1px solid {_bd};">🌐 全球宏观经济重磅事件 (点击查看详情)</td></tr>'
                f'{rows_html}'
                '</table>'
            )
            self.macro_board.setText(html)
            # 按 HTML 真实排版量高（QLabel sizeHint 按基础字体行高高估），避免固定行数估算导致内容被裁
            doc = QTextDocument()
            doc.setDefaultFont(self.macro_board.font())
            doc.setHtml(html)
            doc.setTextWidth(336)
            board_h = int(doc.size().height()) + 2
            doc.deleteLater()
            self.macro_board.setFixedHeight(max(30, board_h))
            if len(upcoming) > 1:
                self.macro_toggle_btn.setVisible(True)
                self.macro_toggle_btn.setText("收起 ▴" if expanded else "更多 ▾（其余 %d 条）" % (len(upcoming) - 1))
            else:
                self.macro_toggle_btn.setVisible(False)
        else:
            self.macro_board.setText("<span style='color: %s; font-size: 11px;'>暂无近期重磅宏观事件</span>" % getattr(self, "_th_muted", AR_MUTED))
            self.macro_board.setFixedHeight(30)
            if hasattr(self, "macro_toggle_btn"):
                self.macro_toggle_btn.setVisible(False)

    def update_next_holiday(self, now):
        today = now.date()
        # 节假日按天缓存：同一天内不重复遍历日期表，跨天自动重算
        if self._holiday_cached_date == today and self.cached_holiday_text:
            return
        self._holiday_cached_date = today
        # 统一数据源：下一节假日与休市判断同走 HOLIDAY_SCHEDULE，不再维护第二份列表
        nxt = _logic_next_holiday(HOLIDAY_SCHEDULE, today)
        if nxt is None:
            self.cached_holiday_text = "节假日表已过期，请更新"
        else:
            h_date, h_name = nxt
            days_left = (h_date - today).days
            if days_left == 0:
                self.cached_holiday_text = f"🎉 今天是 {h_name}！"
            else:
                self.cached_holiday_text = f"距离下一节假日「{h_name}」还有 {days_left} 天"
        # 节假日表临近过期提醒：表内最晚日期距今天不足 90 天时提示更新
        try:
            _warn = _holiday_expiry_warning(HOLIDAY_SCHEDULE, today)
            if _warn and _warn not in self.cached_holiday_text:
                self.cached_holiday_text += "｜" + _warn
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.is_locked:
                event.ignore()
                return
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.is_locked:
            event.ignore()
            return
        if event.buttons() == Qt.LeftButton and not self.drag_position.isNull():
            self.move(event.globalPos() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        if not self.is_locked and not self.drag_position.isNull():
            self.save_settings()
        self.drag_position = QPoint()
        event.accept()


def _install_qt_geometry_warning_filter():
    try:
        from PyQt5.QtCore import qInstallMessageHandler
        prev_handler = None

        def _handler(mode, context, message):
            if message and "QWindowsWindow::setGeometry: Unable to set geometry" in message:
                return
            if prev_handler is not None:
                prev_handler(mode, context, message)
            else:
                try:
                    if sys.__stderr__ is not None:
                        sys.__stderr__.write(message + "\n")
                except Exception:
                    pass

        prev_handler = qInstallMessageHandler(_handler)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass
    _install_qt_geometry_warning_filter()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = ClockWindow()
    window.showNormal()
    window.raise_()
    window.activateWindow()
    QTimer.singleShot(200, lambda: (window.showNormal(), window.raise_(), window.activateWindow()))
    sys.exit(app.exec_())
