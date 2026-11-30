import time
import requests
import os
import json
import sys
import subprocess

# ================= 1. 配置区域 =================
def get_server_key():
    # 安全获取 Server酱 Key: 优先从环境变量读取，其次从 config.json 读取
    CACHE_DIR = os.path.join(os.path.expanduser("~"), ".market_clock_cache")
    key = os.getenv("SERVER_CHAN_KEY")
    if key:
        return key.strip()
    try:
        config_file = os.path.join(CACHE_DIR, "config.json")
        if os.path.exists(config_file):
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("server_chan_key", "").strip()
    except Exception:
        pass
    return ""

SERVER_CHAN_KEY = get_server_key()
CHECK_INTERVAL = 60  # 每 60 秒检查一次盘面

CACHE_DIR = os.path.join(os.path.expanduser("~"), ".market_clock_cache")
ALERTS_FILE = os.path.join(CACHE_DIR, "price_alerts.json")

# 尝试自动寻找当前脚本所在的 Git 仓库路径下的 price_alerts.json，用于双向同步
def get_repo_alerts_file():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # 向上寻找或直接在当前目录查找 price_alerts.json 或 .git
    target = os.path.join(current_dir, "price_alerts.json")
    if os.path.exists(target) or os.path.exists(os.path.join(current_dir, ".git")):
        return target
    # 递归向上找一级
    parent_dir = os.path.dirname(current_dir)
    target_parent = os.path.join(parent_dir, "price_alerts.json")
    if os.path.exists(target_parent):
        return target_parent
    return None

REPO_ALERTS_FILE = get_repo_alerts_file()


def load_alerts():
    # 优先从本地缓存加载
    if os.path.exists(ALERTS_FILE):
        try:
            with open(ALERTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] 读取预警文件失败: {e}")
    return []

def save_alerts(alerts):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        # 1. 保存到用户缓存目录
        with open(ALERTS_FILE, "w", encoding="utf-8") as f:
            json.dump(alerts, f, ensure_ascii=False, indent=2)
        
        # 2. 如果找到了 Git 仓库中的 price_alerts.json，同步写入并自动执行 git 提交推送
        if REPO_ALERTS_FILE:
            with open(REPO_ALERTS_FILE, "w", encoding="utf-8") as f:
                json.dump(alerts, f, ensure_ascii=False, indent=2)
            
            # 自动执行 Git 同步到云端
            repo_dir = os.path.dirname(REPO_ALERTS_FILE)
            try:
                subprocess.run(["git", "add", "price_alerts.json"], cwd=repo_dir, capture_output=True, text=True, check=True)
                subprocess.run(["git", "commit", "-m", "auto update: price alerts changed"], cwd=repo_dir, capture_output=True, text=True)
                push_res = subprocess.run(["git", "push"], cwd=repo_dir, capture_output=True, text=True)
                if push_res.returncode == 0:
                    print(f"[{time.strftime('%H:%M:%S')}] [自动同步] 预警变更已成功自动推送到云端 GitHub！")
                else:
                    print(f"[{time.strftime('%H:%M:%S')}] [自动同步警告] Git push 失败: {push_res.stderr.strip()}")
            except Exception as git_e:
                print(f"[{time.strftime('%H:%M:%S')}] [自动同步异常]: {git_e}")

    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] 保存预警文件失败: {e}")

def send_wechat_notification(title, desp):
    key = SERVER_CHAN_KEY or get_server_key()
    url = f"https://sctapi.ftqq.com/{key}.send" if key else ""
    data = {
        "title": title,
        "desp": desp
    }
    try:
        response = requests.post(url, data=data, timeout=10)
        if response.status_code == 200:
            res_json = response.json()
            if res_json.get("code") == 0:
                print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [成功] 微信价格预警已成功推送到手机！")
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] [异常] 发送微信消息失败: {e}")

def to_float(val):
    try:
        return float(str(val).replace(",", "").strip())
    except Exception:
        return 0.0


def fetch_ag_price():
    """直连新浪行情取沪银主力现价，替代原来的 akshare + pandas。
    成功返回 (价格, 合约名)，失败返回 (0.0, "")。"""
    headers = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get("https://hq.sinajs.cn/list=nf_AG0", headers=headers, timeout=8)
        if r.status_code == 200:
            r.encoding = "gbk"
            for line in r.text.split(";"):
                if '="' not in line:
                    continue
                vals = line.split('="')[1].strip('"').split(",")
                if len(vals) > 8:
                    for idx in (8, 6, 4, 0):
                        p = to_float(vals[idx])
                        if p > 10:
                            name = vals[0] or "AG0" if len(vals) > 0 else "AG0"
                            return p, name
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] 新浪行情请求失败: {e}")

    # 新浪不可用时退回东方财富
    try:
        r = requests.get(
            "https://push2.eastmoney.com/api/qt/stock/get?secid=113.AG0&fields=f43,f57,f58",
            headers={"Referer": "https://quote.eastmoney.com", "User-Agent": "Mozilla/5.0"},
            timeout=8,
        )
        data = (r.json() or {}).get("data") or {}
        p = to_float(data.get("f43", 0))
        if p > 0:
            if p > 1000:
                p = p / 100.0
            if p > 10:
                return p, str(data.get("f58") or data.get("f57") or "AG0")
    except Exception:
        pass
    return 0.0, ""


def check_market_data():
    try:
        current_price, contract_desc = fetch_ag_price()
        if current_price <= 0:
            print(f"[{time.strftime('%H:%M:%S')}] 未能获取到行情数据...")
            return

        print(f"[{time.strftime('%H:%M:%S')}] 盯盘中 -> 合约: {contract_desc} | 当前最新价: {current_price}")

        alerts = load_alerts()
        updated = False

        for alert in alerts:
            if not alert.get("active", True):
                continue

            target_p = float(alert.get("target", alert.get("target_price", 0)))
            cond = alert.get("type", alert.get("condition", ">="))
            if cond == "up":
                cond = ">="
            elif cond == "down":
                cond = "<="

            c_name = alert.get("contract", alert.get("name", "沪银主力"))

            is_hit = False
            direction_txt = ""
            if cond == ">=" and current_price >= target_p:
                is_hit = True
                direction_txt = f"涨至 / 突破 (>= {target_p})"
            elif cond == "<=" and current_price <= target_p:
                is_hit = True
                direction_txt = f"跌至 / 跌破 (<= {target_p})"

            if is_hit:
                alert["active"] = False
                updated = True
                title = f"【价格预警达成】{c_name}"
                desp = (
                    f"### 设定的目标价格已触发！\n"
                    f"- 监控标的：{c_name}\n"
                    f"- 预警条件：{direction_txt}\n"
                    f"- 当前最新价：**{current_price}**\n"
                    f"- 触发时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                    f"> 提示：此目标价预警已成功触发并通知到手机。"
                )
                send_wechat_notification(title, desp)

        if updated:
            save_alerts(alerts)

    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] [错误] 抓取异常: {e}")

if __name__ == "__main__":
    is_once_mode = "--once" in sys.argv or os.environ.get("GITHUB_ACTIONS") == "true"
    print("=" * 60)
    print(f" 沪银价格预警 Guard 进程启动 | 模式: {'单次抓取(云端)' if is_once_mode else '死循环盯盘(本地)'}")
    print("=" * 60)
    
    if is_once_mode:
        check_market_data()
        print(f"[{time.strftime('%H:%M:%S')}] 云端单次任务执行完成，正常退出。")
    else:
        while Time.sleep(CHECK_INTERVAL) if False else True:
            check_market_data()
            time.sleep(CHECK_INTERVAL)
