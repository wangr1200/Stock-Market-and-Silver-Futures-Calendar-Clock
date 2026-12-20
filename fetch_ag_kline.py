# -*- coding: utf-8 -*-
"""沪银历史分钟线拉取（TqSdk）。

拉取沪银主连 1 分钟 K 线，导出 CSV：时间(到分钟)、开/高/低/收、成交量、持仓量。

账号：环境变量 TQ_USER / TQ_PASS（天勤账号，勿硬编码进文件）。
  - TQ_USER：天勤手机号/用户名
  - TQ_PASS：天勤密码
  - TQ_SYMBOL：可选，覆盖合约（默认主连 KQ.m@SHFE.ag；具体合约如 SHFE.ag2704）

数据深度说明：
  - 免费档 get_kline_serial 单次最多 10000 根（从最新一根往回取），1 分钟约覆盖
    一个多月交易日；要半年~一年的分钟线，需 TqSdk 专业版（get_kline_data_series 按
    时间段取数，该接口仅限专业版），或行情软件导出 / 付费数据商。
  - 主连换月由 TqSdk 主连合约自动拼接；若要单合约历史，改 TQ_SYMBOL 指定具体月份合约。

运行：
  set TQ_USER=手机号
  set TQ_PASS=密码
  python fetch_ag_kline.py
"""
import os
import sys

import pandas as pd
from tqsdk import TqApi, TqAuth

SYMBOL = os.environ.get("TQ_SYMBOL", "KQ.m@SHFE.ag")
DUR_SEC = 60          # 1 分钟线
DATA_LENGTH = 10000   # 免费档单次最大根数
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT_CSV = os.path.join(OUT_DIR, "ag_kline_1m.csv")

KEEP_COLS = ["datetime", "open", "high", "low", "close", "volume", "hold"]


def _auth():
    user = os.environ.get("TQ_USER", "").strip()
    pwd = os.environ.get("TQ_PASS", "").strip()
    if not user or not pwd:
        print("未配置环境变量 TQ_USER / TQ_PASS，退出。")
        sys.exit(2)
    return TqAuth(user, pwd)


def _wait_ready(api, kl, tries=20):
    """等待 K 线回填：close 非空且长度连续两次稳定。"""
    last_len = -1
    stable = 0
    for _ in range(tries):
        api.wait_update()
        df = kl.to_pandas() if hasattr(kl, "to_pandas") else kl
        n = int((df["close"].notna()).sum()) if "close" in df.columns else 0
        if n > 0 and n == last_len:
            stable += 1
            if stable >= 2:
                return df
        else:
            stable = 0
        last_len = n
    return kl.to_pandas() if hasattr(kl, "to_pandas") else kl


def fetch():
    api = TqApi(auth=_auth())
    try:
        kl = api.get_kline_serial(SYMBOL, DUR_SEC, data_length=DATA_LENGTH)
        df = _wait_ready(api, kl)
        if not isinstance(df, pd.DataFrame):
            df = kl.to_pandas()

        # datetime 为自 epoch 纳秒，转北京时间
        ns = pd.to_numeric(df["datetime"], errors="coerce")
        df["datetime"] = (
            pd.to_datetime(ns, unit="ns", utc=True)
            .dt.tz_convert("Asia/Shanghai")
            .dt.strftime("%Y-%m-%d %H:%M")
        )

        cols = [c for c in KEEP_COLS if c in df.columns]
        df = df[cols].dropna(subset=["close"])
        df = df.drop_duplicates(subset=["datetime"]).sort_values("datetime").reset_index(drop=True)

        os.makedirs(OUT_DIR, exist_ok=True)
        df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

        print("合约：%s" % SYMBOL)
        print("导出 %d 根 1 分钟 K 线 -> %s" % (len(df), OUT_CSV))
        if len(df):
            print("区间：%s ~ %s" % (df["datetime"].iloc[0], df["datetime"].iloc[-1]))
        missing = [c for c in ("open", "high", "low", "close", "volume") if c not in df.columns]
        if missing:
            print("提示：缺列 %s" % "、".join(missing))
    finally:
        api.close()


if __name__ == "__main__":
    fetch()
