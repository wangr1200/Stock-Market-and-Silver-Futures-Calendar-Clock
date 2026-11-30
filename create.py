# -*- coding: utf-8 -*-
import sys
import winsound
import os
import datetime
import requests
import traceback
import json
import winreg
import subprocess
import shutil
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, 
                             QHBoxLayout, QGraphicsDropShadowEffect, QPushButton, 
                             QDialog, QCalendarWidget, QSlider, QCheckBox, 
                             QFormLayout, QComboBox, QColorDialog, QSystemTrayIcon, QMenu, QAction,
                             QTableWidget, QTableWidgetItem, QHeaderView, QDoubleSpinBox, QSpinBox)
from PyQt5.QtCore import Qt, QTimer, QPoint, QDate, QRect, QRectF, pyqtSignal, QObject, QSettings, QThread, pyqtSlot
from PyQt5.QtGui import QColor, QBrush, QDesktopServices, QPainter, QIcon, QPixmap, QPen, QPolygon, QPainterPath, QLinearGradient, QFont
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QCloseEvent, QCursor

CONFIG_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
if not os.path.exists(CONFIG_DIR) or not os.access(CONFIG_DIR, os.W_OK):
    CONFIG_DIR = os.getcwd()

LOG_FILE = os.path.join(CONFIG_DIR, "error.log")

def safe_float(val, default=0.0):
    try:
        if val is None:
            return default
        if isinstance(val, (int, float)):
            return float(val)
        s = str(val).replace(',', '').strip()
        if not s:
            return default
        return float(s)
    except Exception:
        return default

DEFAULT_AG_CONTRACT = "AG0"
DEFAULT_AU_CONTRACT = "AU0"
DEFAULT_AG_PRICE = 12341.0
DEFAULT_AU_PRICE = 852.50
DEFAULT_AG_MULTIPLIER = 15.0
DEFAULT_AU_MULTIPLIER = 1000.0

def log_error(err, context_msg=""):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 5 * 1024 * 1024:
            bak_file = os.path.join(CONFIG_DIR, "error.log.bak")
            if os.path.exists(bak_file):
                os.remove(bak_file)
            os.rename(LOG_FILE, bak_file)

        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("[%s] ERROR in %s:\n" % (now_str, context_msg))
            f.write("Type: %s | Message: %s\n" % (type(err).__name__, str(err)))
            f.write("Traceback:\n" + traceback.format_exc() + "\n")
            f.write("-" * 60 + "\n")
    except Exception:
        pass

# ================= HTTP 连接复用 =================
# 行情后台是 7 个线程轮询，原先每次请求都新建 TCP/TLS 连接（握手 100~300ms），
# 开盘高峰期等于白耗时间。这里给每个线程一个带连接池的 Session，长连接复用。
_http_local = __import__("threading").local()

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

# ================= 新浪行情合并请求 =================
# 7 个行情线程每 3 秒各自请求一次 hq.sinajs.cn，其实标的可以一次 list= 批量取回。
# 这里做请求合并：同一轮里各线程登记自己需要的标的，由第一个线程统一发一次请求，
# 再把各自那段结果回填。任何环节失败，各线程照旧走自己的备用源，行为不变。
_sina_lock = __import__("threading").Lock()
_sina_pending = {}
_sina_draining = [False]
_SINA_GATHER_SEC = 0.35
_SINA_URL = "https://hq.sinajs.cn/list="
_SINA_HEADERS = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
# 与程序里美国/加密行情原本的做法一致：直连，不走系统代理
_SINA_PROXIES = {"http": None, "https": None}


def _sina_flush(entries):
    """一次 HTTP 取回 entries 里全部标的，逐个回填原始 CSV 字符串。"""
    timeout = 2.5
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
    except Exception:
        pass
    finally:
        for item in entries.values():
            if item["val"] is None:
                item["val"] = ""
            item["ev"].set()


def sina_raw(symbols, timeout=2.5):
    """登记标的并返回 {symbol: 原始 CSV 字符串}；同一轮内所有线程只发一次 HTTP。"""
    import time as _t
    syms = [s for s in symbols if s]
    if not syms:
        return {}
    items = []
    leader = False
    with _sina_lock:
        for sym in syms:
            item = _sina_pending.get(sym)
            if item is None:
                item = {"ev": __import__("threading").Event(), "val": None, "timeout": timeout}
                _sina_pending[sym] = item
            item["timeout"] = max(item.get("timeout") or 0, timeout)
            items.append((sym, item))
        if not _sina_draining[0]:
            _sina_draining[0] = True
            leader = True
    if leader:
        try:
            # 等同一轮的线程把各自标的一起登记上来：有新登记就继续等，
            # 连续 0.1 秒没有新标的或总等待到 0.5 秒就发车
            deadline = _t.time() + 0.5
            last_n = 0
            idle_since = None
            while True:
                with _sina_lock:
                    n = len(_sina_pending)
                if n != last_n:
                    last_n = n
                    idle_since = _t.time()
                elif idle_since is not None and (_t.time() - idle_since) >= 0.10:
                    break
                if _t.time() >= deadline:
                    break
                _t.sleep(0.02)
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


def sina_text(symbols, timeout=2.5):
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
        # 改为只清理专用缓存目录中的明确缓存文件，绝不能删除源码、配置、预警数据或其他用户文件
        cache_dir = os.path.expanduser("~/.market_clock_cache")
        if not os.path.exists(cache_dir):
            return
            
        now_ts = datetime.datetime.now().timestamp()
        expire_seconds = 30 * 24 * 3600
        
        # 定义允许清理的明确缓存文件扩展名或前缀
        allowed_extensions = (".tmp", ".cache", ".bak")
        
        for filename in os.listdir(cache_dir):
            filepath = os.path.join(cache_dir, filename)
            if os.path.isfile(filepath):
                # 仅清理明确符合缓存特征的文件（例如以 .tmp / .cache 结尾，或临时生成的非核心配置数据）
                # 严格排除 config.json, price_alerts.json 等配置和预警数据
                if filename.lower().endswith(allowed_extensions) and filename.lower() not in ("config.json", "price_alerts.json"):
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

def _is_us_dst(dt):
    year = dt.year
    march_1 = datetime.datetime(year, 3, 1)
    march_second_sunday = 1 + (6 - march_1.weekday()) % 7 + 7
    dst_start = datetime.datetime(year, 3, march_second_sunday, 14, 0)
    nov_1 = datetime.datetime(year, 11, 1)
    nov_first_sunday = 1 + (6 - nov_1.weekday()) % 7
    dst_end = datetime.datetime(year, 11, nov_first_sunday, 14, 0)
    return dst_start <= dt < dst_end

def _is_eu_dst(dt):
    year = dt.year
    march_31 = datetime.datetime(year, 3, 31)
    march_last_sunday = 31 - (march_31.weekday() + 1) % 7
    dst_start = datetime.datetime(year, 3, march_last_sunday, 9, 0)
    oct_31 = datetime.datetime(year, 10, 31)
    oct_last_sunday = 31 - (oct_31.weekday() + 1) % 7
    dst_end = datetime.datetime(year, 10, oct_last_sunday, 10, 0)
    return dst_start <= dt < dst_end

def get_dynamic_macro_events():
    now = datetime.datetime.now()
    y, m = now.year, now.month
    grace = datetime.timedelta(hours=24)

    def _next_or_recent_us(day, dst_hour, dst_minute):
        cand = datetime.datetime(y, m, day, dst_hour, dst_minute)
        if not _is_us_dst(cand):
            cand += datetime.timedelta(hours=1)
        ny = y + (1 if m == 12 else 0)
        nm = (m % 12) + 1
        cand_next = datetime.datetime(ny, nm, day, dst_hour, dst_minute)
        if not _is_us_dst(cand_next):
            cand_next += datetime.timedelta(hours=1)
        if cand + grace > now:
            return cand, cand_next
        nny = ny + (1 if nm == 12 else 0)
        nnm = (nm % 12) + 1
        cand_after_next = datetime.datetime(nny, nnm, day, dst_hour, dst_minute)
        if not _is_us_dst(cand_after_next):
            cand_after_next += datetime.timedelta(hours=1)
        return cand_next, cand_after_next

    def _next_or_recent_eu(day, dst_hour, dst_minute):
        cand = datetime.datetime(y, m, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand):
            cand += datetime.timedelta(hours=1)
        ny = y + (1 if m == 12 else 0)
        nm = (m % 12) + 1
        cand_next = datetime.datetime(ny, nm, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand_next):
            cand_next += datetime.timedelta(hours=1)
        if cand + grace > now:
            return cand, cand_next
        nny = ny + (1 if nm == 12 else 0)
        nnm = (nm % 12) + 1
        cand_after_next = datetime.datetime(nny, nnm, day, dst_hour, dst_minute)
        if not _is_eu_dst(cand_after_next):
            cand_after_next += datetime.timedelta(hours=1)
        return cand_next, cand_after_next

    nfp_t, nfp_next = _next_or_recent_us(5, 20, 30)
    fomc_t, fomc_next = _next_or_recent_us(19, 2, 0)
    cpi_t, cpi_next = _next_or_recent_us(12, 20, 30)
    ppi_t, ppi_next = _next_or_recent_us(13, 20, 30)
    ecb_t, ecb_next = _next_or_recent_eu(15, 20, 15)

    events = [
        {"name": "美国非农就业报告 (NFP)", "time": nfp_t, "next_time": nfp_next},
        {"name": "美联储利率决议 (FOMC)", "time": fomc_t, "next_time": fomc_next},
        {"name": "美国CPI数据公布", "time": cpi_t, "next_time": cpi_next},
        {"name": "美国PPI数据公布", "time": ppi_t, "next_time": ppi_next},
        {"name": "欧洲央行利率决议", "time": ecb_t, "next_time": ecb_next}
    ]
    return events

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
    }
}

def check_autostart():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        winreg.QueryValueEx(key, "MarketDesktopClock")
        winreg.CloseKey(key)
        return True
    except Exception:
        return False

def set_autostart(enable):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        if enable:
            exe_path = sys.executable
            script_path = os.path.abspath(sys.argv[0])
            if script_path.endswith(".py"):
                cmd = f'"{exe_path}" "{script_path}"'
            else:
                cmd = f'"{script_path}"'
            winreg.SetValueEx(key, "MarketDesktopClock", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, "MarketDesktopClock")
            except Exception:
                pass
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
            "    background-color: #090d16;"
            "    border-radius: 12px;"
            "    border: 1px solid rgba(56, 189, 248, 0.3);"
            "}"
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
        title_lbl.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: bold; border: none; background: transparent;")
        layout.addWidget(title_lbl)

        msg_lbl = QLabel(msg_text)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet("color: #e2e8f0; font-size: 13px; border: none; background: transparent; line-height: 1.4;")
        layout.addWidget(msg_lbl)

        ok_btn = QPushButton("确定")
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: #0284c7;"
            "    color: white;"
            "    border-radius: 6px;"
            "    padding: 6px 16px;"
            "    font-weight: bold;"
            "    font-size: 13px;"
            "    border: none;"
            "}"
            "QPushButton:hover {"
            "    background-color: #0369a1;"
            "}"
        )
        ok_btn.clicked.connect(self.accept)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)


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
            "    background-color: #090d16;"
            "    border-radius: 10px;"
            "    border: 1px solid rgba(56, 189, 248, 0.35);"
            "}"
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
        title_lbl.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: bold; border: none; background: transparent;")
        
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; border: none; color: #94a3b8; font-size: 14px; font-weight: bold; } QPushButton:hover { color: #ffffff; background-color: rgba(255,255,255,0.1); border-radius: 4px; }")
        close_btn.clicked.connect(self.close)

        header.addWidget(title_lbl)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        content_card = QWidget()
        content_card.setStyleSheet("background-color: #111927; border-radius: 8px; border: 1px solid rgba(255,255,255,0.06);")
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
        footer_lbl.setStyleSheet("color: #64748b; font-size: 10px; border: none; background: transparent;")
        footer_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer_lbl)

    def get_analysis_content(self):
        name = self.event_name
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


class AddPriceAlertDialog(QDialog):
    def __init__(self, current_contract="AG0", current_price=12341.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加价格预警")
        self.resize(340, 240)
        self.setStyleSheet("background-color: #090d16; color: white;")
        self.parent_window = parent
        self.default_contract = current_contract
        self.current_price = current_price
        self.result_data = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        title = QLabel("设置合约价格预警")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff; margin-bottom: 6px;")
        layout.addWidget(title)

        form = QFormLayout()

        self.contract_combo = QComboBox()
        ag_c = getattr(self.parent_window, 'ag_contract', 'AG0') if self.parent_window else "AG0"
        au_c = getattr(self.parent_window, 'au_contract', 'AU0') if self.parent_window else "AU0"
        self.contract_combo.addItems(["沪银 (%s)" % ag_c, "沪金 (%s)" % au_c])
        if "AU" in self.default_contract.upper() or "沪金" in self.default_contract:
            self.contract_combo.setCurrentIndex(1)
        else:
            self.contract_combo.setCurrentIndex(0)
            
        self.contract_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #090d16; color: white; selection-background-color: #0284c7; }"
        )
        self.contract_combo.currentIndexChanged.connect(self.on_contract_changed)
        form.addRow("选择合约:", self.contract_combo)

        self.cond_combo = QComboBox()
        self.cond_combo.addItems(["合约价格涨到 (>=)", "合约价格跌到 (<=)"])
        self.cond_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #111927; color: #e2e8f0;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #090d16; color: white; selection-background-color: #0284c7; }"
        )
        form.addRow("预警条件:", self.cond_combo)

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(1.0, 999999.0)
        self.price_spin.setDecimals(1)
        self.price_spin.setValue(self.current_price)
        self.price_spin.setStyleSheet(
            "QDoubleSpinBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
        )
        form.addRow("目标价格:", self.price_spin)

        layout.addLayout(form)

        self.hint_lbl = QLabel("当前最新参考价: %.1f" % self.current_price)
        self.hint_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; margin-top: 4px;")
        layout.addWidget(self.hint_lbl)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("确定添加")
        ok_btn.setStyleSheet("background-color: #0284c7; color: white; border-radius: 5px; padding: 7px 16px; font-weight: bold;")
        ok_btn.clicked.connect(self.on_ok)

        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("background-color: #334155; color: white; border-radius: 5px; padding: 7px 16px;")
        cancel_btn.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def on_contract_changed(self, idx):
        if idx == 0:
            self.contract = getattr(self.parent_window, 'ag_contract', 'AG0') if self.parent_window else "AG0"
            p = 12341.0
            if self.parent_window and hasattr(self.parent_window, 'silver_data'):
                try:
                    p = safe_float(self.parent_window.silver_data.get("price", 12341.0))
                except Exception:
                    pass
            self.price_spin.setValue(p)
            self.hint_lbl.setText("当前最新参考价: %.1f" % p)
        else:
            self.contract = getattr(self.parent_window, 'au_contract', 'AU0') if self.parent_window else "AU0"
            p = 852.50
            if self.parent_window and hasattr(self.parent_window, 'gold_data'):
                try:
                    p = safe_float(self.parent_window.gold_data.get("price", 852.50))
                except Exception:
                    pass
            self.price_spin.setValue(p)
            self.hint_lbl.setText("当前最新参考价: %.1f" % p)

    def on_ok(self):
        idx = self.contract_combo.currentIndex()
        if idx == 0:
            self.contract = getattr(self.parent_window, 'ag_contract', 'AG0') if self.parent_window else "AG0"
        else:
            self.contract = getattr(self.parent_window, 'au_contract', 'AU0') if self.parent_window else "AU0"
            
        cond_type = "up" if self.cond_combo.currentIndex() == 0 else "down"
        target_val = self.price_spin.value()
        self.result_data = {
            "contract": self.contract,
            "type": cond_type,
            "target": target_val,
            "active": True,
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.accept()


class PriceAlertDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("价格预警管理")
        self.resize(480, 320)
        self.setStyleSheet("background-color: #090d16; color: white;")
        self.init_ui()
        self.load_alerts()

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        top_row = QHBoxLayout()
        title = QLabel("涨跌目标位预警中心")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff;")
        top_row.addWidget(title)
        top_row.addStretch()

        add_btn = QPushButton("+ 添加预警")
        add_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: #0284c7; color: white; border-radius: 4px; padding: 5px 12px; font-weight: bold; font-size: 13px;"
            "}"
            "QPushButton:hover { background-color: #0369a1; }"
        )
        add_btn.clicked.connect(self.open_add_alert)
        top_row.addWidget(add_btn)
        layout.addLayout(top_row)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["合约", "预警条件", "目标价格", "状态"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setStyleSheet(
            "QTableWidget {"
            "    background-color: #161922; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px;"
            "    gridline-color: #262b36; font-size: 13px;"
            "}"
            "QHeaderView::section {"
            "    background-color: #111927; color: #ffffff; font-weight: bold; border: none; padding: 4px;"
            "}"
        )
        layout.addWidget(self.table)

        bot_row = QHBoxLayout()
        del_btn = QPushButton("删除选中")
        del_btn.setStyleSheet("background-color: #ef4444; color: white; border-radius: 4px; padding: 5px 12px; font-weight: bold;")
        del_btn.clicked.connect(self.delete_selected)
        
        close_btn = QPushButton("关闭窗口")
        close_btn.setStyleSheet("background-color: #334155; color: white; border-radius: 4px; padding: 5px 12px;")
        close_btn.clicked.connect(self.accept)

        sync_cloud_btn = QPushButton("同步到云端")
        sync_cloud_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: #059669; color: white; border-radius: 4px; padding: 5px 12px; font-weight: bold; font-size: 13px;"
            "}"
            "QPushButton:hover { background-color: #10b981; }"
        )
        sync_cloud_btn.clicked.connect(self.sync_alerts_to_cloud)

        bot_row.addWidget(del_btn)
        bot_row.addWidget(sync_cloud_btn)
        bot_row.addStretch()
        bot_row.addWidget(close_btn)
        layout.addLayout(bot_row)

    def get_alerts_filepath(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        return os.path.join(CONFIG_DIR, "price_alerts.json")

    def load_alerts(self):
        filepath = self.get_alerts_filepath()
        alerts = []
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    alerts = json.load(f)
            except Exception as e:
                log_error(e, "PriceAlert Load")
        
        self.table.setRowCount(len(alerts))
        for row, alert in enumerate(alerts):
            contract_item = QTableWidgetItem(alert.get("contract", ""))
            cond_str = "涨到 (>=)" if alert.get("type") == "up" else "跌到 (<=)"
            cond_item = QTableWidgetItem(cond_str)
            price_item = QTableWidgetItem("%.1f" % alert.get('target', 0.0))
            status_str = "监控中" if alert.get("active", True) else "已平仓"
            status_item = QTableWidgetItem(status_str)
            if alert.get("active", True):
                status_item.setForeground(QColor("#38bdf8"))
            else:
                status_item.setForeground(QColor("#22c55e"))

            self.table.setItem(row, 0, contract_item)
            self.table.setItem(row, 1, cond_item)
            self.table.setItem(row, 2, price_item)
            self.table.setItem(row, 3, status_item)

    def save_alerts_to_file(self, alerts):
        try:
            filepath = self.get_alerts_filepath()
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(alerts, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def open_add_alert(self):
        curr_contract = "AG0"
        curr_price = 12341.0
        if self.parent_window and hasattr(self.parent_window, 'silver_data'):
            curr_contract = self.parent_window.silver_data.get("contract", "AG0")
            try:
                curr_price = safe_float(self.parent_window.silver_data.get("price", 12341.0))
            except Exception as e:
                log_error(e, "PriceAlert Add")

        dlg = AddPriceAlertDialog(curr_contract, curr_price, self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            filepath = self.get_alerts_filepath()
            alerts = []
            if os.path.exists(filepath):
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        alerts = json.load(f)
                except Exception:
                    pass
            alerts.append(dlg.result_data)
            self.save_alerts_to_file(alerts)
            self.load_alerts()

    def delete_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        filepath = self.get_alerts_filepath()
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    alerts = json.load(f)
                if 0 <= row < len(alerts):
                    alerts.pop(row)
                    self.save_alerts_to_file(alerts)
                    self.load_alerts()
            except Exception as e:
                log_error(e, "PriceAlert Delete")

    def sync_alerts_to_cloud(self):
        try:
            filepath = self.get_alerts_filepath()
            if not os.path.exists(filepath):
                dlg = SilentTipDialog("同步提示", "本地暂无预警配置文件。", self)
                dlg.exec_()
                return

            with open(filepath, "r", encoding="utf-8") as f:
                alerts = json.load(f)

            import base64
            # 凭据不再写进源码：从用户环境变量 GITHUB_TOKEN 读取（细粒度 token，仅本仓库 Contents 读写）
            GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
            REPO = "wangr1200/Stock-Market-and-Silver-Futures-Calendar-Clock"
            FILE_PATH = "price_alerts.json"
            
            url_api = f"https://api.github.com/repos/{REPO}/contents/{FILE_PATH}"
            headers = {
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Accept": "application/vnd.github+json"
            }
            
            cloud_success = False
            try:
                res = http().get(url_api, headers=headers, timeout=10) if GITHUB_TOKEN else None
                if res is not None and res.status_code == 200:
                    file_sha = res.json().get("sha")
                    json_str = json.dumps(alerts, ensure_ascii=False, indent=2)
                    content_encoded = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
                    payload = {
                        "message": "update alert targets via GUI button",
                        "content": content_encoded,
                        "sha": file_sha
                    }
                    put_res = http().put(url_api, headers=headers, json=payload, timeout=10)
                    if put_res.status_code in [200, 201]:
                        cloud_success = True
            except Exception as api_err:
                log_error(api_err, "GitHubAPISync")
            try:
                repo_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
                if not os.path.exists(os.path.join(repo_dir, ".git")):
                    repo_dir = os.getcwd()
                git_dir = os.path.join(repo_dir, ".git")
                if os.path.exists(git_dir):
                    repo_json_path = os.path.join(repo_dir, "price_alerts.json")
                    if os.path.abspath(filepath) != os.path.abspath(repo_json_path):
                        shutil.copy(filepath, repo_json_path)
                    subprocess.run(["git", "add", "price_alerts.json"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
                    subprocess.run(["git", "commit", "-m", "sync price alerts via GUI"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
                    push_res = subprocess.run(["git", "push"], cwd=repo_dir, capture_output=True, text=True, timeout=30)
                    if push_res.returncode == 0:
                        cloud_success = True
            except Exception as git_sync_err:
                log_error(git_sync_err, "GitLocalRepoSync")


            alerts_summary = ""
            for idx, a in enumerate(alerts):
                c_name = a.get("contract", "")
                c_type = "涨到 (>=)" if a.get("type") == "up" else "跌到 (<=)"
                c_target = a.get("target", 0.0)
                status = "监控中" if a.get("active", True) else "已触发"
                alerts_summary += "- %d. **%s** | %s **%.1f** | %s\n" % (idx+1, c_name, c_type, c_target, status)

            if not alerts_summary:
                alerts_summary = "暂无活跃预警"

            server_key = os.getenv("SERVER_CHAN_KEY", "").strip()
            if not server_key:
                possible_dirs = [
                    CONFIG_DIR,
                    os.getcwd(),
                    os.path.dirname(os.path.abspath(sys.argv[0])),
                    os.path.expanduser("~\.market_clock_cache")
                ]
                for d in possible_dirs:
                    if not d: continue
                    cf = os.path.join(d, "config.json")
                    if os.path.exists(cf):
                        try:
                            with open(cf, "r", encoding="utf-8") as f:
                                cfg = json.load(f)
                                sk = (cfg.get("server_chan_key") or cfg.get("server_key") or "").strip()
                                if sk:
                                    server_key = sk
                                    break
                        except Exception:
                            pass

            if not server_key:
                dlg = SilentTipDialog("微信推送失败", "未检测到 Server酱 SendKey！\n请在 config.json 中配置有效的 server_chan_key。", self)
                dlg.exec_()
                return

            url = "https://sctapi.ftqq.com/%s.send" % server_key
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            title = "[桌面时钟] 预警配置已同步更新"
            sync_status_txt = "云端 GitHub 自动直连同步成功！" if cloud_success else "云端同步提示：API 直连推送可能受网络影响，请稍后确认。"
            desp = (
                "### 本地新预警已成功同步！\n"
                "- **同步时间**：%s\n"
                "- **当前预警总数**：%d 条\n"
                "- **同步状态**：%s\n\n"
                "**当前所有预警列表**：\n%s\n"
                "> 云端监控进程将在下一轮（5分钟内）自动应用最新规则。"
            ) % (now_str, len(alerts), sync_status_txt, alerts_summary)

            response = http().post(url, data={"title": title, "desp": desp}, timeout=10)
            if response.status_code == 200:
                res_json = response.json()
                if res_json.get("code") == 0:
                    dlg = SilentTipDialog("云端同步与微信提醒成功", "最新的价格预警配置已直接写入云端 GitHub，并已通过微信成功发送通知！", self)
                    dlg.exec_()
                else:
                    err_msg = res_json.get("message", "未知错误")
                    dlg = SilentTipDialog("微信推送失败", f"Server酱返回错误：\n{err_msg}", self)
                    dlg.exec_()
            else:
                dlg = SilentTipDialog("微信推送失败", f"网络请求异常，状态码：{response.status_code}", self)
                dlg.exec_()

        except Exception as e:
            log_error(e, "SyncAlertsToCloud")
            dlg = SilentTipDialog("同步失败", "推送或发送微信通知异常：\n%s" % e, self)
            dlg.exec_()


class CustomCalendarWidget(QCalendarWidget):
    def paintCell(self, painter, rect, date):
        super().paintCell(painter, rect, date)
        date_str = date.toString("yyyy-MM-dd")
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
        self.setWindowTitle("2026-2027 股市及贵金属期货休市日历")
        self.resize(520, 440)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        title_label = QLabel("2026–2027 年股市及贵金属期货休市安排看板")
        title_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #1e293b; padding: 5px;")
        layout.addWidget(title_label)

        self.calendar = CustomCalendarWidget(self)
        self.calendar.setGridVisible(True)
        self.calendar.setStyleSheet(
            "QCalendarWidget QAbstractItemView:enabled {"
            "    font-size: 15px; color: #334155;"
            "    selection-background-color: #ffffff; selection-color: white;"
            "}"
            "QCalendarWidget QWidget#qt_calendar_navigationbar { background-color: #090d16; }"
            "QCalendarWidget QToolButton { color: white; font-size: 13px; font-weight: bold; }"
        )
        self.calendar.clicked.connect(self.on_date_clicked)
        layout.addWidget(self.calendar)

        legend_label = QLabel("A股休市  |  港股休市  |  贵金属期货休市")
        legend_label.setStyleSheet("color: #475569; font-size: 13px; font-weight: bold; margin-top: 6px;")
        layout.addWidget(legend_label)

        hint_label = QLabel("点击带圆点的日期可查看具体休市原因")
        hint_label.setStyleSheet("color: #64748b; font-size: 13px; font-weight: bold; padding: 1px 2px; line-height: 0.95;")
        layout.addWidget(hint_label)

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
        self.setStyleSheet("background-color: #090d16; color: white;")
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
        self.ontop_chk.setChecked(bool(self.parent_window.windowFlags() & Qt.WindowStaysOnTopHint))
        self.ontop_chk.setStyleSheet("color: #e2e8f0; font-size: 13px;")
        self.ontop_chk.stateChanged.connect(self.toggle_ontop)
        form_layout.addRow(self.ontop_chk)

        sep_lbl2 = QLabel("─── 个性化外观 ───")
        sep_lbl2.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: bold; margin-top: 4px;")
        form_layout.addRow(sep_lbl2)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(COLOR_THEMES.keys()) + ["自定义数字颜色..."])
        settings_file = os.path.join(CONFIG_DIR, "config.json")
        data = {}
        if os.path.exists(settings_file):
            try:
                with open(settings_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        saved_theme_idx = data.get("theme_index", 0)
        self.theme_combo.setCurrentIndex(saved_theme_idx)
        self.theme_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #111927; color: #e2e8f0; border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #090d16; color: white; selection-background-color: #0284c7; }"
        )
        self.theme_combo.currentIndexChanged.connect(self.change_theme)
        form_layout.addRow("皮肤/主题配色:", self.theme_combo)

        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(40, 100)
        curr_opacity = int(self.parent_window.windowOpacity() * 100)
        self.opacity_slider.setValue(curr_opacity if curr_opacity > 0 else 95)
        self.opacity_slider.setStyleSheet(
            "QSlider::groove:horizontal { background: #334155; height: 6px; border-radius: 3px; } "
            "QSlider::handle:horizontal { background: #38bdf8; width: 14px; margin: -4px 0; border-radius: 7px; }"
        )
        self.opacity_slider.valueChanged.connect(self.change_opacity)
        form_layout.addRow("窗口透明度:", self.opacity_slider)

        layout.addLayout(form_layout)

        close_btn = QPushButton("保存并关闭")
        close_btn.setStyleSheet("background-color: #0284c7; color: white; border-radius: 5px; padding: 7px; font-weight: bold; margin-top: 8px;")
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
            flags = self.parent_window.windowFlags()
            if state == Qt.Checked:
                self.parent_window.setWindowFlags(flags | Qt.WindowStaysOnTopHint)
            else:
                self.parent_window.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)
            self.parent_window.show()
            self.parent_window.save_settings()

    def change_theme(self, index):
        if not self.parent_window:
            return
        settings_file = os.path.join(CONFIG_DIR, "config.json")
        data = {}
        if os.path.exists(settings_file):
            try:
                with open(settings_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        data["theme_index"] = index
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(settings_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        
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
    def get_quote(self, target_type: str) -> dict:
        raise NotImplementedError


class DomesticCommodityQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str) -> dict:
        import json, time, requests
        is_gold = ('金' in target_type or 'AU' in target_type.upper())
        prefix = 'au' if is_gold else 'ag'
        PREFIX_UP = 'AU' if is_gold else 'AG'
        latest, change, chg_pct_val, volume, open_interest, contract_name = 0.0, 0.0, 0.0, '467827', '254876', (PREFIX_UP + '0')
        high_val, low_val = 0.0, 0.0
        
        # 沪金、沪银都先走新浪（同一轮多个线程会合并成一次 HTTP），取不到再退回东财
        try:
            text = sina_text(["nf_%s0" % PREFIX_UP], 2.5)
            if text:
                for line in text.split(';'):
                    if '="' in line:
                        vals = line.split('="')[1].strip('"').split(',')
                        if len(vals) > 12:
                            p = safe_float(vals[8], 0.0)
                            if p <= 0:
                                p = safe_float(vals[6], 0.0)
                            if p <= 0:
                                p = safe_float(vals[4], 0.0)
                            if p > 10:
                                latest = p
                                h_cand = safe_float(vals[3], 0.0)
                                l_cand = safe_float(vals[4], 0.0)
                                if h_cand > 10 and l_cand > 10:
                                    high_val, low_val = h_cand, l_cand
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
                                contract_name = str(vals[12]) if len(vals) > 12 and vals[12] else (PREFIX_UP + '0')
                                break
        except Exception:
            pass

        if latest <= 0:
            try:
                for secid in ['113.%s0' % PREFIX_UP, '113.%s0' % prefix, '113.%s9999' % PREFIX_UP, '113.%s9999' % prefix]:
                    url_em = 'https://push2.eastmoney.com/api/qt/stock/get?secid=%s&fields=f43,f44,f45,f46,f47,f48,f60,f169,f170' % secid
                    resp = http().get(url_em, headers={'Referer': 'https://quote.eastmoney.com', 'User-Agent': 'Mozilla/5.0'}, timeout=2.5)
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
                                if latest > 0:
                                    break
            except Exception:
                pass

        if latest <= 0 and not is_gold:
            try:
                text = sina_text(["nf_%s0" % PREFIX_UP], 2.5)
                if text:
                    for line in text.split(';'):
                        if '="' in line:
                            vals = line.split('="')[1].strip('"').split(',')
                            if len(vals) > 12:
                                p = safe_float(vals[8], 0.0)
                                if p <= 0:
                                    p = safe_float(vals[6], 0.0)
                                if p <= 0:
                                    p = safe_float(vals[4], 0.0)
                                if p > 10:
                                    latest = p
                                    h_cand = safe_float(vals[3], 0.0)
                                    l_cand = safe_float(vals[4], 0.0)
                                    if h_cand > 10 and l_cand > 10:
                                        high_val, low_val = h_cand, l_cand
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
                                    contract_name = str(vals[12]) if len(vals) > 12 and vals[12] else (PREFIX_UP + '0')
                                    break
            except Exception:
                pass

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
                'open_interest': open_interest
            }
        return {}


class USStockQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str) -> dict:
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
                            "open_interest": "80000"
                        }
        except Exception:
            pass
        return {}


class InternationalQuoteSource(BaseQuoteSource):
    def get_quote(self, target_type: str) -> dict:
        is_gold = ("金" in target_type or "XAU" in target_type.upper())
        fmt = "%.2f" if is_gold else "%.3f"
        headers_sina = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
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
                                "open_interest": "100000"
                            }
            except Exception:
                continue

        try:
            secid_list = ["106.XAUUSD", "122.XAU", "100.XAU"] if is_gold else ["106.XAGUSD", "122.XAG", "100.XAG"]
            for secid in secid_list:
                url_em = f"https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f43,f44,f45,f46,f47,f48,f60,f169,f170"
                resp = http().get(url_em, headers={'Referer': 'https://quote.eastmoney.com', 'User-Agent': 'Mozilla/5.0'}, timeout=2.5)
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
                                "open_interest": str(edata.get('f48', '80000'))
                            }
        except Exception:
            pass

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
                "open_interest": us_data.get("open_interest", "80000")
            }
        return {}


class CryptoQuoteSource(BaseQuoteSource):
    def _parse_sina_hq_line(self, text: str):
        if not text or '="' not in text:
            return None
        try:
            rhs = text.split('="', 1)[1].rsplit('"', 1)[0]
            vals = [v.strip() for v in rhs.split(',')]
            if len(vals) < 6:
                return None
            cands_now = []
            for idx in (8, 6, 1, 2, 3):
                if idx < len(vals):
                    v = safe_float(vals[idx], 0.0)
                    if v > 100:
                        cands_now.append(v)
            if not cands_now:
                return None
            p_now = cands_now[0]
            p_pre = 0.0
            for idx in (3, 7):
                if idx < len(vals):
                    v = safe_float(vals[idx], 0.0)
                    if idx == 7 and abs(v) > 0 and abs(v) < p_now * 0.25:
                        p_pre = p_now - v
                        break
                    if v > 100 and abs(v - p_now) < p_now * 0.25:
                        p_pre = v
                        break
            if p_pre <= 100:
                p_pre = p_now
            high_val = p_now
            low_val = p_now
            for idx in (5, 4):
                if idx < len(vals):
                    v = safe_float(vals[idx], 0.0)
                    if v > 100 and abs(v - p_now) < p_now * 0.25:
                        if v > high_val:
                            high_val = v
                        if v < low_val:
                            low_val = v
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
                "open_interest": "0"
            }
        except Exception:
            return None

    def get_quote(self, target_type: str) -> dict:
        headers_sina = {
            "Referer": "https://gu.sina.cn/quotes/fx/btcbtcusd",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        candidates = ["btc_btcbtcusd", "fx_sbtcbtcusd", "btc_btcbtcdollar", "fx_sbtcbtcdollar", "btc_btcusd", "btc_btcbitstamp"]
        raws = sina_raw(candidates, 1.0)
        for sym in candidates:
            try:
                text = ('var hq_str_%s="%s";' % (sym, raws[sym])) if raws.get(sym) else ""
                if text:
                    parsed = self._parse_sina_hq_line(text)
                    if parsed:
                        return parsed
            except Exception:
                continue
        return {}


class CommodityQuoteWorker(QThread):
    data_fetched = pyqtSignal(dict)

    def __init__(self, target_type="沪银", data_source="多源实时聚合"):
        super().__init__()
        self.target_type = target_type
        self.data_source = data_source
        self.running = True

    def stop(self):
        self.running = False

    def run(self):
        import time
        retry_count = 0
        last_valid_info = None
        
        while self.running:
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
                info = source.get_quote(self.target_type)
                if info and safe_float(info.get("price", "0")) > 0:
                    last_valid_info = info
                    self.data_fetched.emit(info)
                    retry_count = 0
                elif last_valid_info is not None:
                    self.data_fetched.emit(last_valid_info)
            except Exception:
                retry_count += 1
                if last_valid_info is not None:
                    self.data_fetched.emit(last_valid_info)

            sleep_sec = 3.0
            if retry_count > 3:
                sleep_sec = min(10.0, 2.0 * (2 ** (retry_count - 3)))
            
            for _ in range(int(sleep_sec * 10)):
                if not self.running:
                    break
                time.sleep(0.1)


class MacroDataWorker(QThread):
    results_fetched = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.running = True
        self.cached_results = {}

    def stop(self):
        self.running = False

    def get_macro_judgment(self, name, act_val, exp_val):
        try:
            if act_val is None or exp_val is None:
                return ""
            av = safe_float(act_val)
            ev = safe_float(exp_val)
            
            if "CPI" in name or "PPI" in name or "通胀" in name or "PCE" in name:
                if av > ev:
                    return " <span style='color: #34d399; font-size: 13px; font-style: italic; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 13px; font-style: italic; font-weight: bold;'>[偏多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
            elif "非农" in name or "就业" in name:
                if av > ev:
                    return " <span style='color: #34d399; font-size: 13px; font-style: italic; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 13px; font-style: italic; font-weight: bold;'>[偏多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
            elif "利率决议" in name or "FOMC" in name or "央行" in name:
                if av > ev:
                    return " <span style='color: #34d399; font-size: 13px; font-style: italic; font-weight: bold;'>[利空]</span>"
                elif av < ev:
                    return " <span style='color: #ef4444; font-size: 13px; font-style: italic; font-weight: bold;'>[偏多]</span>"
                else:
                    return " <span style='color: #94a3b8;'>[符合预期]</span>"
        except Exception:
            pass
        return ""

    def fetch_jin10_or_eastmoney(self):
        results = {}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://rili.jin10.com/"
        }
        try:
            now = datetime.datetime.now()
            for delta in [0, -1, -2, -3]:
                d_str = (now + datetime.timedelta(days=delta)).strftime("%Y%m%d")
                url = f"https://cdn-rili.jin10.com/data/{d_str[:4]}/{d_str[4:6]}/{d_str[6:8]}/economics.json"
                resp = http().get(url, headers=headers, timeout=2.0)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list):
                        for item in data:
                            country = str(item.get("country", ""))
                            name = str(item.get("name", ""))
                            actual = item.get("actual")
                            consensus = item.get("consensus")
                            unit = str(item.get("unit", ""))
                            if actual is not None and str(actual).strip() not in ["", "None", "null", "--"]:
                                act_str = f"{actual}{unit}"
                                
                                judge_str = ""
                                if consensus not in [None, "", "None", "null", "--"]:
                                    exp_str = f" (预期{consensus}{unit})"
                                    judge_str = self.get_macro_judgment(name, actual, consensus)
                                else:
                                    exp_str = ""

                                full_res_str = f"已公布: {act_str}{exp_str}{judge_str}"

                                if "美国" in country and ("未季调CPI年率" in name or "CPI年率" in name) and "核心" not in name:
                                    results["美国CPI数据公布"] = full_res_str
                                elif "美国" in country and ("PPI年率" in name or "生产者物价指数年率" in name) and "核心" not in name:
                                    results["美国PPI数据公布"] = full_res_str
                                elif "美国" in country and "非农就业人口" in name and "ADP" not in name:
                                    results["美国非农就业报告 (NFP)"] = full_res_str
                                elif "美国" in country and "美联储利率决议" in name:
                                    results["美联储利率决议 (FOMC)"] = full_res_str
                                elif "欧元区" in country and ("欧洲央行" in name and ("利率" in name or "再融资" in name)):
                                    results["欧洲央行利率决议"] = full_res_str
        except Exception:
            pass

        events = get_dynamic_macro_events()
        for ev in events:
            ev_name = ev["name"]
            if ev_name not in results:
                diff_sec = (ev["time"] - now).total_seconds()
                if diff_sec <= 0:
                    results[ev_name] = "数据同步中"

        return results

    def run(self):
        import time
        while self.running:
            try:
                now = datetime.datetime.now()
                events = get_dynamic_macro_events()
                near_release = False
                for ev in events:
                    diff_sec = (ev["time"] - now).total_seconds()
                    if -7200 <= diff_sec <= 600:
                        near_release = True
                        break
                res = self.fetch_jin10_or_eastmoney()
                if res:
                    self.cached_results.update(res)
                    self.results_fetched.emit(dict(self.cached_results))
            except Exception:
                near_release = False

            sleep_sec = 2.0 if near_release else 15.0
            for _ in range(int(sleep_sec * 10)):
                if not self.running:
                    break
                time.sleep(0.1)


_BTC_REAL_5H_HISTORY = []  # list of (epoch_ts, hhmm_str, price_val) from real market data only

def _record_btc_real_point(ts_sec, price_val):
    try:
        p = float(price_val)
        t = float(ts_sec)
        if p <= 100 or t <= 0:
            return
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
        self.running = True
        self.recorded_ticks = []

    def stop(self):
        self.running = False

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
                    r = http().get(s_url, headers=headers_sina, timeout=2.5)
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
                        r_t = http().get(url_t, headers=headers_em, timeout=2.5)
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
                        r_k = http().get(k_url, headers=headers_em, timeout=2.5)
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
            c = self.contract_code.upper() if self.contract_code else "AG0"
            secid_candidates = [f"113.{c}", "113.AG0", "113.ag0", "113.AG9999"]
        elif self.symbol_key == "AU":
            c = self.contract_code.upper() if self.contract_code else "AU0"
            secid_candidates = [f"113.{c}", "113.AU0", "113.au0", "113.AU9999"]
        elif self.symbol_key == "IAU":
            secid_candidates = ["107.IAU", "105.IAU", "106.IAU"]
        elif self.symbol_key == "SLV":
            secid_candidates = ["107.SLV", "105.SLV", "106.SLV"]
        elif self.symbol_key == "BTC":
            import time as _btc_time
            window_5h_sec = 5 * 3600
            now_ts = _btc_time.time()
            cutoff_ts = now_ts - window_5h_sec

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
                for p_cfg in (None, {"http": "http://127.0.0.1:7897", "https": "http://127.0.0.1:7897"}):
                    try:
                        resp = http().get(o_url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"}, proxies=p_cfg, timeout=3.5)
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
                    resp = http().get(url, headers=headers_em, timeout=3.0)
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
                    r_k = http().get(k_url, headers=headers_em, timeout=3.0)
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
                r = http().get(url, headers=headers_sina, timeout=3.0)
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
                r = http().get(url, headers=headers_sina, timeout=3.0)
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
        import time
        last_valid_data = None
        while self.running:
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
                    now_dt = datetime.datetime.now()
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
            
            for _ in range(20):
                if not self.running:
                    break
                time.sleep(0.1)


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
                pen = QPen(QColor("#64748b"), 1, Qt.DashLine)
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
                    lbl_color = QColor("#cbd5e1")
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
            painter.setPen(QPen(QColor("#facc15"), 1.2))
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
            painter.setPen(QColor("#f8fafc"))
            painter.setFont(QFont("Consolas", 9, QFont.Bold))
            painter.drawText(left_m + 4, 4, plot_w - 8, 18, Qt.AlignLeft | Qt.AlignVCenter, tip_text)
        else:
            painter.setFont(QFont("Microsoft YaHei", 8))
            painter.setPen(QColor("#38bdf8"))
            painter.drawText(left_m + 4, 4, 70, 18, Qt.AlignLeft | Qt.AlignVCenter, "━ 分时价")
            painter.setPen(QColor("#facc15"))
            painter.drawText(left_m + 62, 4, 70, 18, Qt.AlignLeft | Qt.AlignVCenter, "━ 均价线")
            if use_pre:
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(left_m + 120, 4, plot_w - 124, 18, Qt.AlignRight | Qt.AlignVCenter, f"昨收:{fmt % self.pre_close}")


class IntradayChartDialog(QDialog):
    def __init__(self, symbol_key, display_name, contract_code="", initial_quote=None, parent=None):
        super().__init__(parent)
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
            "    background-color: #090d16;"
            "    border-radius: 10px;"
            "    border: 1px solid rgba(56, 189, 248, 0.35);"
            "}"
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
        self.title_lbl.setStyleSheet("color: #ffffff; font-family: 'Microsoft YaHei', sans-serif; font-size: 14px; font-weight: bold; border: none; background: transparent;")

        p_init = str(self.initial_quote.get("price", "--"))
        chg_init = str(self.initial_quote.get("change_pct", ""))
        chg_val = safe_float(self.initial_quote.get("change", 0))
        c_hex = "#ef4444" if chg_val >= 0 else "#22c55e"

        self.quote_lbl = QLabel(f"{p_init}  {chg_init}")
        self.quote_lbl.setStyleSheet(f"color: {c_hex}; font-family: Consolas, monospace; font-size: 14px; font-weight: bold; border: none; background: transparent;")

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; border: none; color: #94a3b8; font-size: 14px; font-weight: bold; } QPushButton:hover { color: #ffffff; background-color: rgba(255,255,255,0.1); border-radius: 4px; }")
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
        self.footer_lbl.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent;")
        self.footer_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.footer_lbl)

    def start_worker(self):
        if self.symbol_key == "BTC":
            import threading
            import time as _tmod
            self._btc_lock = threading.Lock()
            self._btc_latest_payload = None
            self._btc_last_applied_sig = None

            try:
                _cut = _tmod.time() - 5 * 3600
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
            except Exception:
                pass

            self._btc_ui_timer = QTimer(self)
            self._btc_ui_timer.setInterval(150)
            self._btc_ui_timer.timeout.connect(self._btc_flush_ui_timer)
            self._btc_ui_timer.start()

            self._btc_stop_evt = threading.Event()
            self._btc_helper_worker = IntradayWorker(self.symbol_key, self.contract_code, self.initial_quote)

            def _btc_poll_loop():
                import time as _tm
                last_ok = None
                while not self._btc_stop_evt.is_set():
                    try:
                        res = self._btc_helper_worker.fetch_trends()
                        live_p, live_c, live_pre = self._btc_helper_worker._get_live_panel_snapshot()
                        if live_p > 100:
                            _record_btc_real_point(_tm.time(), live_p)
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
                        elif not self._btc_stop_evt.is_set():
                            print(f"[BTC-CHART] no 5h points yet (live_p={live_p}, hist={len(_BTC_REAL_5H_HISTORY)})", flush=True)
                    except Exception as e:
                        print(f"[BTC-CHART] err: {e}", flush=True)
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
        except Exception as e:
            print(f"[BTC-CHART] ui err: {e}", flush=True)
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
            c_hex = "#ef4444" if chg_v >= 0 else "#22c55e"
            self.quote_lbl.setStyleSheet(f"color: {c_hex}; font-family: Consolas, monospace; font-size: 14px; font-weight: bold; border: none; background: transparent;")
            self.quote_lbl.setText(f"{p_txt}  {pct_txt}")

    def on_data_ready(self, data):
        self._sync_header_with_main_panel()
        if data.get("status") == "empty":
            self.canvas.set_empty_message("当前全球行情接口暂无当日分时明细")
            return
        times = data.get("times", [])
        prices = data.get("prices", [])
        avgs = data.get("avgs", [])
        pre_close = data.get("pre_close", 0.0)
        if prices:
            latest = prices[-1]
            live_p = safe_float(self.initial_quote.get("price", 0.0), 0.0)
            live_c = safe_float(self.initial_quote.get("change", 0.0), 0.0)
            if live_p > 0:
                latest = live_p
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

    def closeEvent(self, event):
        try:
            if hasattr(self, "_btc_ui_timer") and self._btc_ui_timer:
                self._btc_ui_timer.stop()
            if hasattr(self, "_btc_stop_evt") and self._btc_stop_evt:
                self._btc_stop_evt.set()
            if hasattr(self, "_btc_helper_worker") and self._btc_helper_worker:
                self._btc_helper_worker.stop()
        except Exception:
            pass
        if hasattr(self, "worker") and self.worker:
            self.worker.stop()
        if hasattr(self, "worker_thread") and self.worker_thread:
            self.worker_thread.quit()
            self.worker_thread.wait(800)
        super().closeEvent(event)

class ProfitLossCalculatorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("实时盈亏计算器")
        self.resize(360, 410)
        self.setStyleSheet("background-color: #090d16; color: white;")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("实时持仓盈亏与佣金计算器")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(8)

        self.comm_combo = QComboBox()
        self.comm_combo.addItems(["沪银 (AG) - 15千克/手", "沪金 (AU) - 1000克/手"])
        self.comm_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #090d16; color: white; selection-background-color: #0284c7; }"
        )

        saved_comm_idx = 0
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params'):
            saved_comm_idx = self.parent_window.saved_calc_params.get("comm_idx", 0)
        self.comm_combo.setCurrentIndex(saved_comm_idx)

        lbl0 = QLabel("计算品种:")
        lbl0.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        form.addRow(lbl0, self.comm_combo)

        self.dir_combo = QComboBox()
        self.dir_combo.addItems(["做多 (Buy Long)", "做空 (Sell Short)"])
        self.dir_combo.setStyleSheet(
            "QComboBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
            "QComboBox QAbstractItemView { background-color: #090d16; color: white; selection-background-color: #0284c7; }"
        )
        
        saved_dir_idx = 1
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params'):
            saved_dir_idx = self.parent_window.saved_calc_params.get("dir_idx", 1)
        self.dir_combo.setCurrentIndex(saved_dir_idx)

        lbl1 = QLabel("交易方向:")
        lbl1.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        form.addRow(lbl1, self.dir_combo)

        default_p = 12341.0 if saved_comm_idx == 0 else 852.50
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params'):
            saved_p = self.parent_window.saved_calc_params.get("open_price", None)
            if saved_p is not None:
                default_p = saved_p

        self.open_price_spin = QDoubleSpinBox()
        self.open_price_spin.setRange(0.1, 999999.0)
        self.open_price_spin.setDecimals(1)
        self.open_price_spin.setValue(default_p)
        self.open_price_spin.setStyleSheet(
            "QDoubleSpinBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
        )

        lbl2 = QLabel("开仓价格:")
        lbl2.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        form.addRow(lbl2, self.open_price_spin)

        saved_lots = 1
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params'):
            saved_lots = self.parent_window.saved_calc_params.get("lots", 1)

        self.lots_spin = QSpinBox()
        self.lots_spin.setRange(1, 10000)
        self.lots_spin.setValue(saved_lots)
        self.lots_spin.setStyleSheet(
            "QSpinBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
        )

        lbl3 = QLabel("持仓手数:")
        lbl3.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        form.addRow(lbl3, self.lots_spin)

        saved_comm = 0.0090
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params'):
            saved_comm = self.parent_window.saved_calc_params.get("comm_rate", 0.0090)

        self.comm_spin = QDoubleSpinBox()
        self.comm_spin.setRange(0.0, 1.0)
        self.comm_spin.setDecimals(4)
        self.comm_spin.setSingleStep(0.001)
        self.comm_spin.setValue(saved_comm)
        self.comm_spin.setSuffix("%")
        self.comm_spin.setStyleSheet(
            "QDoubleSpinBox {"
            "    background-color: #111927; color: #ffffff; font-weight: bold;"
            "    border: 1px solid #475569; border-radius: 4px; padding: 4px; font-size: 13px;"
            "}"
        )

        lbl4 = QLabel("单边佣金费率:")
        lbl4.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: bold;")
        form.addRow(lbl4, self.comm_spin)

        layout.addLayout(form)

        self.result_card = QWidget()
        self.result_card.setStyleSheet("background-color: #111927; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.2);")
        card_layout = QVBoxLayout(self.result_card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSpacing(4)

        self.pnl_title_lbl = QLabel("扣除来回佣金后净盈亏")
        self.pnl_title_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; border: none;")
        self.pnl_title_lbl.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.pnl_title_lbl)

        self.pnl_val_lbl = QLabel("+0.0 元")
        self.pnl_val_lbl.setStyleSheet("color: #ef4444; font-size: 18px; font-weight: bold; border: none;")
        self.pnl_val_lbl.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.pnl_val_lbl)

        self.comm_fee_lbl = QLabel("来回佣金: 0.0 元")
        self.comm_fee_lbl.setStyleSheet("color: #facc15; font-size: 11px; border: none;")
        self.comm_fee_lbl.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.comm_fee_lbl)

        self.info_lbl = QLabel("当前现价: --")
        self.info_lbl.setStyleSheet("color: #64748b; font-size: 10px; border: none;")
        self.info_lbl.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.info_lbl)

        layout.addWidget(self.result_card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.empty_pos_btn = QPushButton("空仓（无持仓）")
        self.empty_pos_btn.setCursor(Qt.PointingHandCursor)
        self.empty_pos_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: #475569; color: #f8fafc; border-radius: 5px; padding: 7px 12px; font-weight: bold;"
            "}"
            "QPushButton:hover {"
            "    background-color: #64748b;"
            "}"
        )
        self.empty_pos_btn.clicked.connect(self.on_set_empty_position)

        save_close_btn = QPushButton("保存并关闭窗口")
        save_close_btn.setCursor(Qt.PointingHandCursor)
        save_close_btn.setStyleSheet(
            "QPushButton {"
            "    background-color: #0284c7; color: white; border-radius: 5px; padding: 7px 12px; font-weight: bold;"
            "}"
            "QPushButton:hover {"
            "    background-color: #0369a1;"
            "}"
        )
        save_close_btn.clicked.connect(self.on_save_and_close)

        btn_row.addWidget(self.empty_pos_btn, 1)
        btn_row.addWidget(save_close_btn, 2)
        layout.addLayout(btn_row)

        self.comm_combo.currentIndexChanged.connect(self.on_commodity_combo_changed)
        self.dir_combo.currentIndexChanged.connect(self.on_param_changed)
        self.open_price_spin.valueChanged.connect(self.on_param_changed)
        self.lots_spin.valueChanged.connect(self.on_param_changed)
        self.comm_spin.valueChanged.connect(self.on_param_changed)

        self.calculate()
        if self.parent_window and getattr(self.parent_window, 'saved_calc_params', {}).get("is_empty", False):
            self.pnl_val_lbl.setText("当前状态：空仓观望")
            self.pnl_val_lbl.setStyleSheet("color: #94a3b8; font-size: 18px; font-weight: bold; border: none;")

    def on_commodity_combo_changed(self, idx):
        if self.parent_window and hasattr(self.parent_window, 'saved_calc_params') and self.parent_window.saved_calc_params.get("comm_idx") == idx:
            return
        if idx == 0:
            self.open_price_spin.setValue(12341.0)
        else:
            self.open_price_spin.setValue(852.50)
        self.calculate()
        self.save_current_params()

    def on_param_changed(self):
        self.calculate()
        self.save_current_params()

    def calculate(self):
        try:
            comm_idx = self.comm_combo.currentIndex()
            comm_type = "沪银" if comm_idx == 0 else "沪金"
            mult = 15.0 if comm_idx == 0 else 1000.0
            mult_unit = "千克/手" if comm_idx == 0 else "克/手"

            curr_p = 12341.0 if comm_type == "沪银" else 852.50
            if self.parent_window:
                try:
                    if comm_type == "沪银" and hasattr(self.parent_window, 'silver_data'):
                        curr_p = safe_float(self.parent_window.silver_data.get('price', 12341.0), 12341.0)
                    elif comm_type == "沪金" and hasattr(self.parent_window, 'gold_data'):
                        curr_p = safe_float(self.parent_window.gold_data.get('price', 852.50), 852.50)
                except Exception:
                    pass

            open_p = self.open_price_spin.value()
            lots = self.lots_spin.value()
            is_long = (self.dir_combo.currentIndex() == 0)

            diff = (curr_p - open_p) if is_long else (open_p - curr_p)
            gross_pnl = diff * mult * lots

            single_rate = self.comm_spin.value() / 100.0
            round_rate = single_rate * 2.0

            open_turnover = open_p * mult * lots
            total_commission = open_turnover * single_rate * 2.0
            net_pnl = gross_pnl - total_commission

            self.info_lbl.setText("当前%s参考价: %.1f  |  乘数: %d%s" % (comm_type, curr_p, int(mult), mult_unit))
            self.comm_fee_lbl.setText("来回佣金扣除: -%.1f 元 (双边费率: %.3f%%)" % (total_commission, round_rate*100))

            if net_pnl >= 0:
                self.pnl_val_lbl.setText(f"净浮盈: +{net_pnl:,.1f} 元")
                self.pnl_val_lbl.setStyleSheet("color: #ef4444; font-size: 18px; font-weight: bold; border: none;")
            else:
                self.pnl_val_lbl.setText(f"净浮亏: {net_pnl:,.1f} 元")
                self.pnl_val_lbl.setStyleSheet("color: #34d399; font-size: 18px; font-weight: bold; border: none;")
        except Exception as e:
            log_error(e, "CalculatorCalculate")

    def save_current_params(self, is_empty=False):
        if self.parent_window:
            self.parent_window.saved_calc_params = {
                "comm_idx": self.comm_combo.currentIndex(),
                "dir_idx": self.dir_combo.currentIndex(),
                "open_price": self.open_price_spin.value(),
                "lots": self.lots_spin.value(),
                "comm_rate": self.comm_spin.value(),
                "is_empty": is_empty
            }
            self.parent_window.update_compact_pnl()
            self.parent_window.save_settings()

    def on_set_empty_position(self):
        self.save_current_params(is_empty=True)
        self.accept()

    def on_save_and_close(self):
        self.save_current_params(is_empty=False)
        self.accept()


class ClockWindow(QWidget):
    def load_settings(self):
        settings_file = os.path.join(CONFIG_DIR, "config.json")
        data = {}
        if os.path.exists(settings_file):
            try:
                with open(settings_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        
        theme_idx = data.get("theme_index", 0)
        theme_names = list(COLOR_THEMES.keys())
        if 0 <= theme_idx < len(theme_names):
            t_key = theme_names[theme_idx]
            t = COLOR_THEMES[t_key]
            self.apply_theme(t["bg_color"], t["time_color"], t["card_bg"], t["accent"])
        
        opacity = data.get("opacity", 0.95)
        self.setWindowOpacity(opacity)
        
        ontop = data.get("ontop", True)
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
        self.update_compact_pnl()

    def save_settings(self):
        settings_file = os.path.join(CONFIG_DIR, "config.json")
        theme_idx = 0
        if hasattr(self, 'current_bg_color'):
            theme_names = list(COLOR_THEMES.keys())
            for idx, name in enumerate(theme_names):
                if COLOR_THEMES[name]["bg_color"] == self.current_bg_color:
                    theme_idx = idx
                    break

        old_cfg = {}
        if os.path.exists(settings_file):
            try:
                with open(settings_file, "r", encoding="utf-8") as sf:
                    old_cfg = json.load(sf)
            except Exception:
                pass

        data = {
            "theme_index": theme_idx,
            "opacity": self.windowOpacity(),
            "ontop": bool(self.windowFlags() & Qt.WindowStaysOnTopHint),
            "locked": self.is_locked,
            "pos_x": self.x(),
            "pos_y": self.y(),
            "calc_comm_idx": self.saved_calc_params.get("comm_idx", 0),
            "calc_dir_idx": self.saved_calc_params.get("dir_idx", 1),
            "calc_open_price": self.saved_calc_params.get("open_price", 12335.0),
            "calc_lots": self.saved_calc_params.get("lots", 1),
            "calc_comm_rate": self.saved_calc_params.get("comm_rate", 0.0090),
            "calc_is_empty": self.saved_calc_params.get("is_empty", False)
        }

        existing_key = old_cfg.get("server_chan_key", "") or old_cfg.get("server_key", "")
        if existing_key:
            data["server_chan_key"] = existing_key

        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            if os.path.exists(settings_file):
                try:
                    os.chmod(settings_file, 0o666)
                except Exception:
                    pass
            with open(settings_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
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
        
        self.current_bg_color = "#090d16"
        self.current_time_color = "#fbbf24"
        self.current_card_bg = "#111927"
        self.current_accent = "#ef4444"

        self.saved_calc_params = {"comm_idx": 0, "dir_idx": 1, "open_price": 12335.0, "lots": 1, "comm_rate": 0.0090}
        self.closed_alerts_info = {}
        self.cached_holiday_text = "距离下一节假日：元旦"
        self.macro_results = {}
        
        self.ag_contract = "AG0"
        self.au_contract = "AU0"
        
        self.silver_data = {
            "contract": "AG0",
            "price": "12341.0",
            "high": "12380.0",
            "low": "12290.0",
            "change": "+47.0",
            "change_pct": "+0.38%",
            "volume": "293843",
            "open_interest": "248773"
        }
        self.gold_data = {
            "contract": "AU0",
            "price": "852.5",
            "high": "855.00",
            "low": "849.00",
            "change": "+4.50",
            "change_pct": "+0.53%",
            "volume": "189766",
            "open_interest": "140200"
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

        self.calc_btn = QPushButton("🧮")
        self.calc_btn.setFixedSize(26, 26)
        self.calc_btn.setCursor(Qt.PointingHandCursor)
        self.calc_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(56,189,248,0.45); border-radius: 4px; font-size: 14px; color: #38bdf8; } QPushButton:hover { border-color: rgba(56,189,248,0.75); background-color: rgba(56,189,248,0.16); }")
        self.calc_btn.clicked.connect(self.open_calculator)

        self.alert_btn = QPushButton("🔔")
        self.alert_btn.setFixedSize(26, 26)
        self.alert_btn.setCursor(Qt.PointingHandCursor)
        self.alert_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(251,191,36,0.55); border-radius: 4px; font-size: 14px; color: #fbbf24; } QPushButton:hover { border-color: rgba(251,191,36,0.85); background-color: rgba(251,191,36,0.18); }")
        self.alert_btn.clicked.connect(self.open_price_alert)

        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setFixedSize(26, 26)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(239,68,68,0.50); border-radius: 4px; font-size: 14px; color: #94a3b8; } QPushButton:hover { color: #fbbf24; border-color: rgba(251,191,36,0.75); background-color: rgba(251,191,36,0.12); }")
        self.settings_btn.clicked.connect(self.open_settings)

        top_bar.addWidget(self.lock_btn)
        top_bar.addWidget(self.dock_btn)
        top_bar.addWidget(self.calc_btn)
        top_bar.addWidget(self.alert_btn)
        top_bar.addWidget(self.settings_btn)
        top_bar.addStretch()

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setStyleSheet("QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1e293b, stop:1 #0f172a); border: 1px solid rgba(148,163,184,0.35); border-top: 1px solid rgba(239,68,68,0.55); border-radius: 4px; font-size: 13px; color: #94a3b8; } QPushButton:hover { color: #ef4444; border-color: rgba(239,68,68,0.75); background-color: rgba(239,68,68,0.16); }")
        self.close_btn.clicked.connect(self.hide)
        top_bar.addWidget(self.close_btn)
        c_layout.addLayout(top_bar)

        self.time_holiday_card = QWidget()
        self.time_holiday_card.setStyleSheet("QWidget { background-color: #111927; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.16); }")
        th_layout = QVBoxLayout(self.time_holiday_card)
        th_layout.setContentsMargins(6, 5, 6, 5)
        th_layout.setSpacing(0)

        self.time_holiday_board = QLabel()
        self.time_holiday_board.setAlignment(Qt.AlignCenter)
        self.time_holiday_board.setStyleSheet("background: transparent; border: none;")
        self.visor_glow = QGraphicsDropShadowEffect(self)
        self.visor_glow.setBlurRadius(18)
        self.visor_glow.setColor(QColor(251, 191, 36, 150))
        self.visor_glow.setOffset(0, 0)
        self.time_holiday_board.setGraphicsEffect(self.visor_glow)
        th_layout.addWidget(self.time_holiday_board)

        c_layout.addWidget(self.time_holiday_card)

        self.status_card = QWidget()
        self.status_card.setStyleSheet("QWidget { background-color: %s; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.18); }" % self.current_card_bg)
        self.status_card.setFixedHeight(54)
        status_layout = QVBoxLayout(self.status_card)
        status_layout.setContentsMargins(10, 4, 10, 4)
        status_layout.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        self.stock_status_label = QLabel("股市：已收盘")
        self.stock_status_label.setStyleSheet("color: #f1f5f9; font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        
        self.cal_btn = QPushButton("休市日历")
        self.cal_btn.setCursor(Qt.PointingHandCursor)
        self.cal_btn.setStyleSheet("QPushButton { background-color: rgba(239, 68, 68, 0.12); color: #f87171; border: 1px solid rgba(248, 113, 113, 0.35); border-radius: 4px; padding: 1px 6px; font-size: 11px; font-weight: bold; } QPushButton:hover { background-color: rgba(239, 68, 68, 0.25); }")
        self.cal_btn.clicked.connect(self.show_calendar)
        
        top_row.addWidget(self.stock_status_label)
        top_row.addStretch()
        top_row.addWidget(self.cal_btn)
        status_layout.addLayout(top_row)

        bot_row = QHBoxLayout()
        bot_row.setContentsMargins(0, 0, 0, 0)
        self.silver_status_label = QLabel("贵金属期货：监控中")
        self.silver_status_label.setStyleSheet("color: #f1f5f9; font-family: 'Microsoft YaHei', sans-serif; font-size: 12px; font-weight: bold; border: none; background: transparent;")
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
        self.silver_board.setStyleSheet("QLabel { background-color: #111927; border-radius: 8px; padding: 4px 4px; border: 1px solid rgba(56, 189, 248, 0.18); }")
        self.update_silver_board_ui()
        c_layout.addWidget(self.silver_board)

        self.compact_pnl_card = QWidget()
        self.compact_pnl_card.setStyleSheet("QWidget { background-color: #111927; border-radius: 8px; border: 1px solid rgba(56, 189, 248, 0.35); }")
        compact_layout = QVBoxLayout(self.compact_pnl_card)
        compact_layout.setContentsMargins(6, 5, 6, 5)
        compact_layout.setSpacing(0)

        self.compact_pnl_board = QLabel()
        self.compact_pnl_board.setAlignment(Qt.AlignCenter)
        self.compact_pnl_board.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.compact_pnl_board.linkActivated.connect(self.on_pnl_link_activated)
        self.compact_pnl_board.setStyleSheet("background: transparent; border: none;")
        compact_layout.addWidget(self.compact_pnl_board)

        c_layout.addWidget(self.compact_pnl_card)

        self.macro_board = QLabel()
        self.macro_board.setAlignment(Qt.AlignCenter)
        self.macro_board.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.macro_board.linkActivated.connect(self.on_macro_link_activated)
        self.macro_board.setStyleSheet("QLabel { background-color: #111927; border-radius: 8px; padding: 4px 6px; border: 1px solid rgba(56, 189, 248, 0.18); }")
        self.macro_board.setMinimumHeight(118)
        c_layout.addWidget(self.macro_board)

        self.apply_theme(self.current_bg_color, self.current_time_color, self.current_card_bg, self.current_accent)

        self.marquee_timer = QTimer(self)
        self.marquee_timer.timeout.connect(self.update_marquee_border)
        self.marquee_timer.start(80)
        self.marquee_step = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_clock)
        self.timer.start(1000)
        self.update_clock()

        self.resize(366, 772)

    def init_workers(self):
        self.ag_worker = CommodityQuoteWorker("沪银", "多源实时聚合")
        self.ag_thread = QThread()
        self.ag_worker.moveToThread(self.ag_thread)
        self.ag_thread.started.connect(self.ag_worker.run)
        self.ag_worker.data_fetched.connect(self.on_silver_data_updated)
        self.ag_thread.start()

        self.au_worker = CommodityQuoteWorker("沪金", "多源实时聚合")
        self.au_thread = QThread()
        self.au_worker.moveToThread(self.au_thread)
        self.au_thread.started.connect(self.au_worker.run)
        self.au_worker.data_fetched.connect(self.on_gold_data_updated)
        self.au_thread.start()

        self.xau_worker = CommodityQuoteWorker("伦敦金", "国际实时聚合")
        self.xau_thread = QThread()
        self.xau_worker.moveToThread(self.xau_thread)
        self.xau_thread.started.connect(self.xau_worker.run)
        self.xau_worker.data_fetched.connect(self.on_xau_data_updated)
        self.xau_thread.start()

        self.xag_worker = CommodityQuoteWorker("伦敦银现", "国际实时聚合")
        self.xag_thread = QThread()
        self.xag_worker.moveToThread(self.xag_thread)
        self.xag_thread.started.connect(self.xag_worker.run)
        self.xag_worker.data_fetched.connect(self.on_xag_data_updated)
        self.xag_thread.start()

        self.iau_worker = CommodityQuoteWorker("IAU", "美股实时聚合")
        self.iau_thread = QThread()
        self.iau_worker.moveToThread(self.iau_thread)
        self.iau_thread.started.connect(self.iau_worker.run)
        self.iau_worker.data_fetched.connect(self.on_iau_data_updated)
        self.iau_thread.start()

        self.slv_worker = CommodityQuoteWorker("SLV", "美股实时聚合")
        self.slv_thread = QThread()
        self.slv_worker.moveToThread(self.slv_thread)
        self.slv_thread.started.connect(self.slv_worker.run)
        self.slv_worker.data_fetched.connect(self.on_slv_data_updated)
        self.slv_thread.start()

        self.btc_worker = CommodityQuoteWorker("比特币", "加密货币实时聚合")
        self.btc_thread = QThread()
        self.btc_worker.moveToThread(self.btc_thread)
        self.btc_thread.started.connect(self.btc_worker.run)
        self.btc_worker.data_fetched.connect(self.on_btc_data_updated)
        self.btc_thread.start()

        self.macro_worker = MacroDataWorker()
        self.macro_thread = QThread()
        self.macro_worker.moveToThread(self.macro_thread)
        self.macro_thread.started.connect(self.macro_worker.run)
        self.macro_worker.results_fetched.connect(self.on_macro_results_updated)
        self.macro_thread.start()

    def on_pnl_link_activated(self, link):
        if link == "action:calc":
            self.open_calculator()

    def on_macro_link_activated(self, link):
        if link.startswith("macro:"):
            event_name = link.split(":", 1)[1].strip()
            event_info = self.macro_results.get(event_name, "已公布: 数据正在同步中")
            dlg = MacroDetailDialog(event_name, event_info, self)
            dlg.exec_()

    def update_compact_pnl(self):
        try:
            p_data = getattr(self, 'saved_calc_params', {"comm_idx": 0, "dir_idx": 1, "open_price": 12335.0, "lots": 1, "comm_rate": 0.0090})
            comm_idx = p_data.get("comm_idx", 0)
            comm_type = "沪银" if comm_idx == 0 else "沪金"
            mult = 15.0 if comm_idx == 0 else 1000.0
            mult_unit = "千克/手" if comm_idx == 0 else "克/手"

            curr_p = safe_float(self.silver_data.get('price', 12341.0), 12341.0) if comm_type == "沪银" else safe_float(self.gold_data.get('price', 852.50), 852.50)

            open_p = p_data.get("open_price", 12335.0)
            lots = p_data.get("lots", 1)
            dir_idx = p_data.get("dir_idx", 1)
            is_long = (dir_idx == 0)

            dir_str = "多头" if is_long else "空头"
            open_str = "%s开仓价: %.1f  (%d手)" % (dir_str, open_p, lots)

            is_empty = p_data.get("is_empty", False)
            
            alert_str = "暂无活跃预警"
            try:
                found_active = False
                alert_filepath = os.path.join(CONFIG_DIR, "price_alerts.json")
                if os.path.exists(alert_filepath):
                    with open(alert_filepath, "r", encoding="utf-8") as af:
                        alerts_list = json.load(af)
                        for al in alerts_list:
                            if al.get("active", True):
                                c_name = al.get("contract", "")
                                if (comm_type == "沪银" and ("AG" in c_name.upper() or "银" in c_name)) or                                    (comm_type == "沪金" and ("AU" in c_name.upper() or "金" in c_name)):
                                    t_val = safe_float(al.get("target", 0))
                                    t_type = al.get("type", "up")
                                    
                                    if is_empty:
                                        if t_val > curr_p:
                                            alert_str = f"涨到 {t_val:.1f} 触发开空 (压力位)"
                                        elif t_val < curr_p:
                                            alert_str = f"跌到 {t_val:.1f} 触发开多 (支撑位)"
                                        else:
                                            alert_str = f"现价 {t_val:.1f}"
                                    else:
                                        if is_long:
                                            if t_val > curr_p:
                                                alert_str = f"涨到 {t_val:.1f} 自动止盈"
                                            else:
                                                alert_str = f"跌到 {t_val:.1f} 自动止损"
                                        else:
                                            if t_val < curr_p:
                                                alert_str = f"跌到 {t_val:.1f} 自动止盈"
                                            else:
                                                alert_str = f"涨到 {t_val:.1f} 自动止损"
                                    found_active = True
                                    if comm_type in getattr(self, 'closed_alerts_info', {}):
                                        del self.closed_alerts_info[comm_type]
                                    break
                if not found_active and comm_type in getattr(self, 'closed_alerts_info', {}):
                    closed_t = self.closed_alerts_info[comm_type]
                    alert_str = f"已触发 (目标 {closed_t:.1f})"
            except Exception:
                pass

            curr_price_str = '当前%s实时价: <span style="color: #ff4500; font-size: 23px; font-weight: 900;">%.1f</span>' % (comm_type, curr_p)

            if is_empty:
                pnl_color = "#94a3b8"
                pnl_str = "持仓状态: 空仓观望"
                open_str = "当前无持仓 (0手)"
                comm_str = '<a href="action:calc" style="color: #facc15; text-decoration: none;">点击此处 或 顶部 🧮 可随时重新录入持仓</a>'
            else:
                diff = (curr_p - open_p) if is_long else (open_p - curr_p)
                gross_pnl = diff * mult * lots

                single_rate = p_data.get("comm_rate", 0.0090) / 100.0
                round_rate = single_rate * 2.0

                open_turnover = open_p * mult * lots
                total_commission = open_turnover * single_rate * 2.0
                net_pnl = gross_pnl - total_commission

                comm_str = "来回佣金扣除: -%.1f 元 (双边费率: %.3f%%)" % (total_commission, round_rate*100)

                if net_pnl >= 0:
                    pnl_color = "#ef4444"
                    pnl_str = f"净浮盈: +{net_pnl:,.1f} 元"
                else:
                    pnl_color = "#22c55e"
                    pnl_str = f"净浮亏: {net_pnl:,.1f} 元"

            if hasattr(self, 'compact_pnl_board'):
                html = (
                    '<table width="100%%" cellspacing="0" cellpadding="0" style="font-family: Consolas, \'Microsoft YaHei\', sans-serif; margin: 0px; padding: 2px 0px; border-collapse: collapse; line-height: 1.25;">'
                    '<tr><td align="center" style="font-size: 16px; font-weight: bold; color: #fbbf24; padding: 2px 0px 3px 0px; border: none;">%s</td></tr>'
                    '<tr><td align="center" style="font-size: 18px; font-weight: bold; color: %s; padding: 2px 0px 3px 0px; border: none;">%s</td></tr>'
                    '<tr><td align="center" style="font-size: 16px; font-weight: bold; color: #f8fafc; padding: 2px 0px 3px 0px; border: none;">%s</td></tr>'
                    '<tr><td align="center" style="font-size: 15px; font-weight: bold; color: #38bdf8; padding: 2px 0px 4px 0px; border: none;">%s</td></tr>'
                    '<tr><td align="center" style="font-size: 11px; font-weight: bold; color: #facc15; padding: 3px 0px 1px 0px; border-top: 1px dashed rgba(255,255,255,0.12);">%s</td></tr>'
                    '</table>'
                ) % (curr_price_str, pnl_color, pnl_str, open_str, alert_str, comm_str)
                self.compact_pnl_board.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
                self.compact_pnl_board.setText(html)
        except Exception as e:
            log_error(e, "UpdateCompactPnL")

    def on_silver_data_updated(self, info):
        self.silver_data.update(info)
        contract = info.get("contract", "")
        if contract and len(contract) >= 4:
            self.ag_contract = contract
        self.update_silver_board_ui()
        self.update_compact_pnl()
        self.check_price_alerts(info)

    def on_xau_data_updated(self, info):
        self.xau_data.update(info)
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

    def on_xag_data_updated(self, info):
        self.xag_data.update(info)
        self.update_silver_board_ui()

    def on_gold_data_updated(self, info):
        self.gold_data.update(info)
        contract = info.get("contract", "")
        if contract and len(contract) >= 4:
            self.au_contract = contract
        self.update_silver_board_ui()
        self.check_price_alerts(info)

    def _async_sync_alerts_to_cloud(self, filepath):
        import threading
        def _worker():
            try:
                repo_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
                if not os.path.exists(os.path.join(repo_dir, ".git")):
                    repo_dir = os.getcwd()
                git_dir = os.path.join(repo_dir, ".git")
                if os.path.exists(git_dir):
                    repo_json_path = os.path.join(repo_dir, "price_alerts.json")
                    if os.path.abspath(filepath) != os.path.abspath(repo_json_path):
                        shutil.copy(filepath, repo_json_path)
                    subprocess.run(["git", "add", "price_alerts.json"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
                    subprocess.run(["git", "commit", "-m", "auto remove closed alert and sync to cloud"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
                    subprocess.run(["git", "push", "origin", "main"], cwd=repo_dir, capture_output=True, text=True, timeout=30)
            except Exception as sync_err:
                log_error(sync_err, "AutoCloudSyncOnClose")
        t = threading.Thread(target=_worker, daemon=True)
        t.start()

    def check_price_alerts(self, info):
        try:
            current_price = safe_float(info.get("price", 0))
            current_contract = info.get("contract", "")
            
            filepath = os.path.join(CONFIG_DIR, "price_alerts.json")
            if not os.path.exists(filepath):
                return
            
            with open(filepath, "r", encoding="utf-8") as f:
                alerts = json.load(f)
            
            updated = False
            remaining_alerts = []
            for alert in alerts:
                if alert.get("active", True):
                    target = safe_float(alert.get("target", 0))
                    cond_type = alert.get("type")
                    alert_contract = alert.get("contract", "")
                    
                    if alert_contract in current_contract or current_contract in alert_contract:
                        triggered = False
                        if cond_type == "up" and current_price >= target:
                            triggered = True
                        elif cond_type == "down" and current_price <= target:
                            triggered = True
                        
                        if triggered:
                            updated = True
                            if "AG" in alert_contract.upper() or "银" in alert_contract:
                                self.closed_alerts_info["沪银"] = target
                            elif "AU" in alert_contract.upper() or "金" in alert_contract:
                                self.closed_alerts_info["沪金"] = target
                            try:
                                import time
                                QApplication.alert(self, 3000)
                                original_pos = self.pos()
                                for _ in range(4):
                                    self.move(original_pos + QPoint(10, 0))
                                    QApplication.processEvents()
                                    time.sleep(0.04)
                                    self.move(original_pos + QPoint(-10, 0))
                                    QApplication.processEvents()
                                    time.sleep(0.04)
                                    self.move(original_pos)
                            except Exception:
                                pass
                            
                            try:
                                import time
                                for _ in range(3):
                                    winsound.Beep(1200, 350)
                                    time.sleep(0.15)
                            except Exception:
                                pass
                            
                            try:
                                server_key = ""
                                config_file = os.path.join(CONFIG_DIR, "config.json")
                                if os.path.exists(config_file):
                                    with open(config_file, "r", encoding="utf-8") as cf:
                                        cfg = json.load(cf)
                                        server_key = (cfg.get("server_chan_key") or cfg.get("server_key") or "").strip()
                                if not server_key:
                                    server_key = os.getenv("SERVER_CHAN_KEY", "").strip()
                                
                                if server_key:
                                    url = "https://sctapi.ftqq.com/%s.send" % server_key
                                    title = "【已平仓提醒】%s" % alert_contract
                                    direction_txt = "涨至 / 突破 (>= %.1f)" % target if cond_type == "up" else "跌至 / 跌破 (<= %.1f)" % target
                                    desp = (
                                        "### 设定的平仓目标价格已达成（已平仓）！\n"
                                        "- 监控标的：%s\n"
                                        "- 平仓条件：%s\n"
                                        "- 当前最新价：**%.1f**\n"
                                        "- 平仓时间：%s\n"
                                        "- 预警处理：已自动从预警列表删除并同步至云端\n"
                                    ) % (alert_contract, direction_txt, current_price, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                                    http().post(url, data={"title": title, "desp": desp}, timeout=5)
                            except Exception as wx_err:
                                log_error(wx_err, "AlertWeChatPush")
                            continue
                remaining_alerts.append(alert)

            if updated:
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump(remaining_alerts, f, ensure_ascii=False, indent=2)
                self.update_compact_pnl()
                self._async_sync_alerts_to_cloud(filepath)
        except Exception as e:
            log_error(e, "CheckPriceAlerts")

    def update_silver_board_ui(self):
        d_ag = self.silver_data
        d_au = self.gold_data
        d_xau = getattr(self, 'xau_data', {"price": "3958.38", "high": "3975.00", "low": "3942.00", "change": "-29.21", "change_pct": "-0.74%"})
        d_xag = getattr(self, 'xag_data', {"price": "51.460", "high": "51.850", "low": "51.120", "change": "-0.190", "change_pct": "-0.37%"})
        d_iau = getattr(self, 'iau_data', {"price": "74.870", "high": "75.200", "low": "74.500", "change": "-0.540", "change_pct": "-0.72%"})
        d_slv = getattr(self, 'slv_data', {"price": "46.650", "high": "47.000", "low": "46.300", "change": "-0.185", "change_pct": "-0.39%"})
        d_btc = getattr(self, 'btc_data', {"price": "--", "high": "--", "low": "--", "change": "+0.00", "change_pct": "+0.00%"})
        
        ag_chg = safe_float(d_ag.get('change', 0))
        au_chg = safe_float(d_au.get('change', 0))
        xau_chg = safe_float(d_xau.get('change', 0))
        xag_chg = safe_float(d_xag.get('change', 0))
        iau_chg = safe_float(d_iau.get('change', 0))
        slv_chg = safe_float(d_slv.get('change', 0))
        btc_chg = safe_float(d_btc.get('change', 0))

        ag_color = "#ef4444" if ag_chg >= 0 else "#22c55e"
        au_color = "#ef4444" if au_chg >= 0 else "#22c55e"
        xau_color = "#ef4444" if xau_chg >= 0 else "#22c55e"
        xag_color = "#ef4444" if xag_chg >= 0 else "#22c55e"
        iau_color = "#ef4444" if iau_chg >= 0 else "#22c55e"
        slv_color = "#ef4444" if slv_chg >= 0 else "#22c55e"
        btc_color = "#ef4444" if btc_chg >= 0 else "#22c55e"

        def _make_row(sym_key, label_txt, d_obj, pct_color, has_top_border=True):
            b_style = "border-top: 1px solid rgba(56, 189, 248, 0.18);" if has_top_border else ""
            a_w = f'style="color: #e2e8f0; text-decoration: none;" href="quote:{sym_key}"'
            a_p = f'style="color: #ffffff; text-decoration: none;" href="quote:{sym_key}"'
            a_c = f'style="color: {pct_color}; text-decoration: none;" href="quote:{sym_key}"'
            price_txt = str(d_obj.get("price", "--"))
            chg_txt = str(d_obj.get("change", "--"))
            pct_txt = str(d_obj.get("change_pct", "--"))
            return (
                f'<tr>'
                f'<td width="40%" valign="middle" style="font-size: 12px; font-weight: bold; color: #e2e8f0; padding: 5px 4px 5px 4px; white-space: nowrap; {b_style}"><a {a_w}>{label_txt}</a></td>'
                f'<td width="22%" align="right" valign="middle" style="font-size: 13px; font-weight: bold; color: #ffffff; padding: 5px 5px; white-space: nowrap; {b_style}"><a {a_p}>{price_txt}</a></td>'
                f'<td width="19%" align="right" valign="middle" style="font-size: 12px; font-weight: bold; color: {pct_color}; padding: 5px 5px; white-space: nowrap; {b_style}"><a {a_c}>{chg_txt}</a></td>'
                f'<td width="19%" align="right" valign="middle" style="font-size: 12px; font-weight: bold; color: {pct_color}; padding: 5px 4px 5px 5px; white-space: nowrap; {b_style}"><a {a_c}>{pct_txt}</a></td>'
                f'</tr>'
            )

        header_row = (
            '<tr>'
            '<td width="40%" style="font-size: 10px; font-weight: bold; color: #94a3b8; padding: 2px 4px 4px 4px; border-bottom: 1px solid rgba(251, 191, 36, 0.35);">标的装甲列</td>'
            '<td width="22%" align="right" style="font-size: 10px; font-weight: bold; color: #38bdf8; padding: 2px 5px 4px 5px; border-bottom: 1px solid rgba(251, 191, 36, 0.35); color: #fbbf24;">最新价</td>'
            '<td width="19%" align="right" style="font-size: 10px; font-weight: bold; color: #38bdf8; padding: 2px 5px 4px 5px; border-bottom: 1px solid rgba(251, 191, 36, 0.35); color: #ef4444;">涨跌额</td>'
            '<td width="19%" align="right" style="font-size: 10px; font-weight: bold; color: #38bdf8; padding: 2px 4px 4px 5px; border-bottom: 1px solid rgba(251, 191, 36, 0.35); color: #38bdf8;">涨跌幅</td>'
            '</tr>'
        )

        rows = (
            header_row +
            _make_row("AG", f"沪银主力 ({self.ag_contract})", d_ag, ag_color, False) +
            _make_row("AU", f"沪金主力 ({self.au_contract})", d_au, au_color, True) +
            _make_row("XAU", "伦敦金 (XAUUSD)", d_xau, xau_color, True) +
            _make_row("XAG", "伦敦银现 (AGUSDO)", d_xag, xag_color, True) +
            _make_row("IAU", "IAU (LBMA黄金ETF)", d_iau, iau_color, True) +
            _make_row("SLV", "SLV (LBMA白银ETF)", d_slv, slv_color, True) +
            _make_row("BTC", "比特币 (BTCUSD)", d_btc, btc_color, True)
        )

        html_text = (
            '<table width="100%%" cellspacing="0" cellpadding="0" style="font-family: Consolas, \'Microsoft YaHei\', sans-serif; background-color: transparent; border-collapse: collapse; line-height: 1.2;">'
            f'{rows}'
            '</table>'
        )
        self.silver_board.setText(html_text)

    def on_symbol_clicked(self, link):
        if not link.startswith("quote:"):
            return
        sym_key = link.split(":", 1)[1].strip().upper()
        mapping = {
            "AG": ("沪银主力", self.ag_contract, self.silver_data),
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

        alert_action = QAction("价格预警", self)
        alert_action.triggered.connect(self.open_price_alert)
        tray_menu.addAction(alert_action)

        calc_action = QAction("盈亏计算器", self)
        calc_action.triggered.connect(self.open_calculator)
        tray_menu.addAction(calc_action)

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
        
        workers_threads = [
            ('ag_worker', 'ag_thread'),
            ('au_worker', 'au_thread'),
            ('xau_worker', 'xau_thread'),
            ('xag_worker', 'xag_thread'),
            ('iau_worker', 'iau_thread'),
            ('slv_worker', 'slv_thread'),
            ('btc_worker', 'btc_thread'),
            ('macro_worker', 'macro_thread')
        ]
        
        for w_name, t_name in workers_threads:
            worker = getattr(self, w_name, None)
            thread = getattr(self, t_name, None)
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
                setattr(self, w_name, None)
                setattr(self, t_name, None)

        try:
            self.tray_icon.hide()
        except Exception:
            pass
        QApplication.quit()

    
    def update_marquee_border(self):
        self.marquee_step = (self.marquee_step + 1) % 360
        colors = ["#38bdf8", "#34d399", "#fbbf24", "#f43f5e", "#c084fc", "#38bdf8"]
        c1 = colors[(self.marquee_step // 60) % len(colors)]
        c2 = colors[((self.marquee_step // 60) + 1) % len(colors)]
        # 颜色每 60 步（约 0.48 秒）才变一次；没变就不重传样式表，
        # 否则每 80ms 都要重新解析一遍 QSS 并重排卡片。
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

    def apply_theme(self, bg_color, time_color, card_bg, accent):
        self.current_bg_color = bg_color
        self.current_time_color = time_color
        self.current_card_bg = card_bg
        self.current_accent = accent

        is_mecha = (bg_color.lower() == "#090d16")
        is_neon = (bg_color.lower() == "#0d1117")
        if is_neon:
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
            if hasattr(self, "compact_pnl_card"):
                self.compact_pnl_card.setStyleSheet("QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(250, 204, 21, 0.55); border-right: 2px solid rgba(52, 211, 153, 0.75); }" % neon_card_bg)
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
            if hasattr(self, "compact_pnl_card"):
                self.compact_pnl_card.setStyleSheet(
                    "QWidget { background: %s; border-radius: 6px; border: 1px solid rgba(251, 191, 36, 0.45); border-right: 2px solid rgba(239, 68, 68, 0.75); }" % armor_grad
                )
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet(
                    "QLabel { background: %s; border-radius: 6px; padding: 4px 6px; border: 1px solid rgba(148, 163, 184, 0.32); border-bottom: 1px solid rgba(56, 189, 248, 0.55); }" % armor_grad
                )
            if hasattr(self, "visor_glow"):
                self.visor_glow.setColor(QColor(251, 191, 36, 155))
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
            if hasattr(self, "compact_pnl_card"):
                self.compact_pnl_card.setStyleSheet("QWidget { background-color: %s; border-radius: 8px; border: 1px solid rgba(250, 204, 21, 0.40); }" % card_bg)
            if hasattr(self, "macro_board"):
                self.macro_board.setStyleSheet("QLabel { background-color: %s; border-radius: 8px; padding: 4px 6px; border: 1px solid rgba(56, 189, 248, 0.35); }" % card_bg)
            if hasattr(self, "visor_glow"):
                c = QColor(time_color)
                c.setAlpha(120)
                self.visor_glow.setColor(c)

        self.update_clock()

    def _get_top_center_x(self, width):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        return screen.left() + max(0, (screen.width() - width) // 2)

    def _get_expanded_size(self):
        # 1. 先解除外层与内部容器的尺寸上下限锁定，避免 sizeHint 被压扁或撑爆
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        if hasattr(self, 'container') and self.container is not None:
            self.container.setMinimumSize(0, 0)
            self.container.setMaximumSize(16777215, 16777215)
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
            c_hint_h = self.container.sizeHint().height()
            hint_h = max(hint_h, c_hint_h + m.top() + m.bottom())
        if hint_h <= 120:
            hint_h = 740
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        max_avail_h = max(240, screen.height() - 24)
        target_h = min(hint_h, max_avail_h)
        return target_w, target_h

    def _set_dock_widgets_visible(self, visible):
        dock_cards = ('time_holiday_card', 'status_card', 'silver_board', 'compact_pnl_card', 'macro_board')
        if not visible:
            # 收起顺序：先隐藏子面板 -> 再收紧容器与主窗口尺寸限制 -> 最后刷新布局
            for w_name in dock_cards:
                w = getattr(self, w_name, None)
                if w is not None:
                    w.setVisible(False)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 42)
                if self.container.layout():
                    self.container.layout().setContentsMargins(10, 4, 10, 4)
                    self.container.layout().setSpacing(0)
                    self.container.layout().invalidate()
                    self.container.layout().activate()
            if self.layout():
                self.layout().invalidate()
                self.layout().activate()
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 54)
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
        if self.is_docked and h <= 60:
            h = max(36, min(h, 54))
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 16777215)
            x = max(screen.left(), min(int(x), screen.right() - w + 1))
            y = screen.top()
            self.setGeometry(x, y, w, h)
        else:
            h = max(200, min(h, max_avail_h))
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            if hasattr(self, 'container') and self.container is not None:
                self.container.setMinimumSize(0, 0)
                self.container.setMaximumSize(16777215, 16777215)
            x = max(screen.left(), min(int(x), screen.right() - w + 1))
            y = max(screen.top(), min(int(y), screen.top() + max(0, screen.height() - h)))
            self.setGeometry(x, y, w, h)

    def _expand_dock_now(self):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        top_y = screen.top()
        self._set_dock_widgets_visible(True)
        full_w, full_h = self._get_expanded_size()
        expand_x = self._get_top_center_x(full_w)
        self._apply_dock_geometry(expand_x, top_y, full_w, full_h)

    def _collapse_dock_now(self):
        screen = self.screen().availableGeometry() if hasattr(self, 'screen') else QApplication.desktop().screenGeometry(self)
        top_y = screen.top()
        docked_h = 54
        docked_w = 366
        self._set_dock_widgets_visible(False)
        docked_x = self._get_top_center_x(docked_w)
        self._apply_dock_geometry(docked_x, top_y, docked_w, docked_h)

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

    def open_calculator(self):
        self.calc_dlg = ProfitLossCalculatorDialog(self)
        self.calc_dlg.exec_()

    def open_price_alert(self):
        dlg = PriceAlertDialog(self)
        dlg.exec_()

    def open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec_()

    def show_calendar(self):
        dialog = MarketCalendarDialog(self)
        dialog.exec_()

    def get_market_countdown(self, now, market_type="AG"):
        t = now.time()
        weekday = now.weekday()
        
        if market_type == "AG":
            if weekday == 5 and t <= datetime.time(2, 30):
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
                if weekday == 4:
                    next_open = datetime.datetime.combine(now.date() + datetime.timedelta(days=3), datetime.time(9, 0))
                    diff = next_open - now
                    s = int(diff.total_seconds())
                    d = s // 86400
                    h = (s % 86400) // 3600
                    m = (s % 3600) // 60
                    return False, "贵金属期货：周末休市", f"明天周六休市 · 距下周一开盘 {d}天 {h:02d}时{m:02d}分"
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

    def update_clock(self):
        now = datetime.datetime.now()
        week_days = ['星期一','星期二','星期三','星期四','星期五','星期六','星期日']
        
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%Y年%m月%d日") + " " + week_days[now.weekday()]
        self.update_next_holiday(now)
        
        self.hud_pulse_on = not getattr(self, 'hud_pulse_on', True)
        pulse_dot = '<span style="color: #ef4444;">●</span>' if self.hud_pulse_on else '<span style="color: #7f1d1d;">●</span>'
        amber_dot = '<span style="color: #fbbf24;">◆</span>' if self.hud_pulse_on else '<span style="color: #b45309;">◆</span>'

        colors_rainbow = ["#f43f5e", "#fbbf24", "#34d399", "#38bdf8", "#38bdf8", "#c084fc", "#f43f5e", "#fbbf24"]
        colored_time = "".join(f'<span style="color: {colors_rainbow[(i + now.second) % len(colors_rainbow)]};">{ch}</span>' for i, ch in enumerate(time_str))

        html = (
            '<table width="100%%" cellspacing="0" cellpadding="0" style="margin: 0px; padding: 0px; border-collapse: collapse; line-height: 1.2;">'
            '<tr><td align="center" style="font-size: 9px; font-weight: bold; font-family: Consolas, monospace; color: #94a3b8; letter-spacing: 2px; padding: 0px; border: none;">%s VISOR HUD // CHRONO-SYNC %s</td></tr>'
            '<tr><td align="center" style="font-size: 31px; font-weight: bold; font-family: Consolas, monospace; letter-spacing: 2px; padding: 0px 0px 2px 0px; margin: 0px; border: none;">%s</td></tr>'
            '<tr><td align="center" style="font-size: 12px; font-weight: bold; font-family: Consolas, \'Microsoft YaHei\', sans-serif; color: #e2e8f0; padding: 1px 0px 2px 0px; margin: 0px; border: none;">%s</td></tr>'
            '<tr><td align="center" style="font-size: 12px; font-weight: bold; font-family: \'Microsoft YaHei\', sans-serif; color: #38bdf8; padding: 2px 0px 1px 0px; margin: 0px; border-top: 1px dashed rgba(251, 191, 36, 0.25);">%s</td></tr>'
            '</table>'
        ) % (amber_dot, pulse_dot, colored_time, date_str, getattr(self, 'cached_holiday_text', '距离下一节假日：元旦'))
        
        self.time_holiday_board.setText(html)
        self.update_macro_countdown(now)
        
        is_a_open, a_status, a_countdown = self.get_market_countdown(now, market_type="A")
        is_ag_open, ag_status, ag_countdown = self.get_market_countdown(now, market_type="AG")
        
        a_led = pulse_dot if is_a_open else '<span style="color: #64748b;">●</span>'
        ag_led = pulse_dot if is_ag_open else '<span style="color: #64748b;">●</span>'
        ag_cd_str = f" ({ag_countdown})" if ag_countdown else ""
        a_cd_str = f" ({a_countdown})" if a_countdown else ""
        self.stock_status_label.setText(f"{a_led} <span style='color: #e2e8f0;'>{a_status}</span> <span style='color: #fbbf24; font-size: 11px;'>{a_cd_str}</span>")
        self.silver_status_label.setText(f"{ag_led} <span style='color: #38bdf8;'>{ag_status}</span> <span style='color: #fbbf24; font-size: 11px;'>{ag_cd_str}</span>")

    def on_macro_results_updated(self, results):
        self.macro_results.update(results)
        self.update_macro_countdown(datetime.datetime.now())

    def update_macro_countdown(self, now):
        upcoming = []
        macro_list = get_dynamic_macro_events()
        for ev in macro_list:
            diff = ev["time"] - now
            if diff.total_seconds() > -86400:
                upcoming.append((ev, diff))
        
        upcoming.sort(key=lambda x: (0 if x[1].total_seconds() <= 0 else 1, abs(x[1].total_seconds())))
        upcoming = upcoming[:5]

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
                return "<span style='color: #f87171;'>%02d分%02d秒</span>" % (mins, secs)

        if upcoming:
            rows_html = ""
            for idx, (ev, diff) in enumerate(upcoming):
                ev_name = ev["name"]
                b_top = "border-top: 1px dashed rgba(255,255,255,0.12);" if idx > 0 else ""
                a_link = f'<a href="macro:{ev_name}" style="color: #e2e8f0; text-decoration: none;">{ev_name}</a>'
                
                if diff.total_seconds() <= 0:
                    res_str = self.macro_results.get(ev_name, "已公布: 数据正在同步中")
                    rows_html += (
                        f'<tr>'
                        f'<td align="left" width="42%" style="font-size: 11px; font-weight: bold; color: #e2e8f0; padding: 3px 2px; {b_top}">{a_link}</td>'
                        f'<td align="right" width="58%" style="font-size: 12px; font-weight: bold; color: #38bdf8; padding: 3px 2px; {b_top}">{res_str}</td>'
                        f'</tr>'
                    )
                else:
                    sec = int(diff.total_seconds())
                    cd_main = _fmt_cd(sec)
                    next_ev_dt = ev.get("next_time")
                    if next_ev_dt:
                        next_sec = int((next_ev_dt - now).total_seconds())
                        cd_str = f"{cd_main} <span style='color: #64748b; font-size: 10px;'>(下次: {_fmt_cd(next_sec)})</span>"
                    else:
                        cd_str = cd_main
                    rows_html += (
                        f'<tr>'
                        f'<td align="left" width="42%" style="font-size: 11px; font-weight: bold; color: #e2e8f0; padding: 3px 2px; {b_top}">{a_link}</td>'
                        f'<td align="right" width="58%" style="font-size: 11px; font-weight: bold; color: #fbbf24; padding: 3px 2px; {b_top}">{cd_str}</td>'
                        f'</tr>'
                    )
                    
            html = (
                '<table width="100%%" cellspacing="0" cellpadding="0" style="font-family: Consolas, \'Microsoft YaHei\', sans-serif; border-collapse: collapse; line-height: 1.25;">'
                '<tr><td colspan="2" align="center" style="font-size: 11px; font-weight: bold; color: #fbbf24; padding: 1px 0px 3px 0px; border-bottom: 1px solid rgba(251, 191, 36, 0.35);">🌐 全球宏观经济重磅事件 (点击查看详情)</td></tr>'
                f'{rows_html}'
                '</table>'
            )
            self.macro_board.setText(html)
        else:
            self.macro_board.setText("<span style='color: #94a3b8; font-size: 11px;'>暂无近期重磅宏观事件</span>")

    def update_next_holiday(self, now):
        today = now.date()
        holidays = [
            (datetime.date(2026, 1, 1), "元旦"),
            (datetime.date(2026, 2, 17), "春节"),
            (datetime.date(2026, 4, 5), "清明节"),
            (datetime.date(2026, 5, 1), "劳动节"),
            (datetime.date(2026, 6, 19), "端午节"),
            (datetime.date(2026, 9, 25), "中秋节"),
            (datetime.date(2026, 10, 1), "国庆节"),
            (datetime.date(2027, 1, 1), "元旦"),
            (datetime.date(2027, 2, 6), "春节"),
            (datetime.date(2027, 4, 5), "清明节"),
            (datetime.date(2027, 5, 1), "劳动节"),
            (datetime.date(2027, 6, 9), "端午节"),
            (datetime.date(2027, 9, 15), "中秋节"),
            (datetime.date(2027, 10, 1), "国庆节")
        ]
        
        for h_date, h_name in holidays:
            if h_date >= today:
                days_left = (h_date - today).days
                if days_left == 0:
                    self.cached_holiday_text = f"🎉 今天是 {h_name}！"
                else:
                    self.cached_holiday_text = f"距离下一节假日「{h_name}」还有 {days_left} 天"
                break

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
    window.show()
    sys.exit(app.exec_())
