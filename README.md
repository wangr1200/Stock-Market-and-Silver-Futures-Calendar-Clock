# 📈 期货行情悬浮时钟（rili HUD）

PyQt5 无边框桌面浮窗，盯盘用：7 个品种实时行情 + Google Sheets 台账（持仓/资金/成交/备忘/佣金/小结）+ 宏观事件倒计时，配套手机版 HUD 网页。

---

## ✨ 功能

* **7 品种实时行情**（多源聚合，红涨绿跌）
  * 沪银主力 AG0、沪金主力 AU0
  * 伦敦金 XAUUSD、伦敦银现 XAGUSD
  * IAU 黄金 ETF、SLV 白银 ETF
  * 比特币 BTCUSD（Coinbase 主 / Kraken 兜底）
* **台账联动**（Google Sheets，服务账号鉴权）
  * 当前持仓、客户权益/可用/风险度、最新一笔成交
  * 单手来回佣金（最新买手续费 + 最新卖手续费）
  * 夜盘/日盘盈亏小结、备忘增删（本地 + 云端双向同步）
* **基准对比**：各品种按收盘时点（02:30 / 10:15 / 11:30 / 15:00）存基准，行情卡片显示较基准涨跌。
* **数据新鲜度**：沪银/伦敦银行首状态点（绿=实时、黄=延迟、灰=过期/休市定格），过期价格变灰；悬停行情卡可看 7 品种数据源与最后成功时间。周末/节假日自动折叠五时点快照格。
* **宏观事件**：ADP / 非农 / CPI / PPI / 美联储 / 欧央行利率，东财 7×24 快讯匹配公布值，本地缓存防重启丢失。
* **桌面交互**：无边框拖拽、位置锁定、窗口置顶、透明度调节、系统托盘常驻、开机自启、全局单例防多开。
* **手机版 HUD**：`mobile_hud.html` 经 Apps Script Web App 中转拉取同一台账与行情。

## 📂 目录结构

```
├── create.py            # 主程序（UI、行情线程、台账读取、基准、备忘、宏观）
├── rili_logic.py        # 纯逻辑（交易日/时段、佣金、节假日、新鲜度等，可独立单测）
├── test_rili_logic.py   # 纯逻辑回归测试：python test_rili_logic.py（无 pytest 依赖）
├── mobile_hud.html      # 手机版 HUD 网页原型
├── create.spec          # PyInstaller 打包配置（onedir）
├── 打包.bat             # 备份配置 → 打包 → 还原配置/密钥/语音
├── build.bat            # 直接 pyinstaller 打包
├── run.bat              # 本地源码运行
├── gcp-key.json         # Google 服务账号密钥（不入库）
├── config.json          # 运行期配置（基准、快照、窗口位置、主题）
├── macro_cache.json     # 宏观公布值本地缓存
├── remind.wav           # 到点提示音
├── close-price/         # Apps Script 定时抓收盘基准脚本（本地副本）
└── diag/                # 一次性排查/探针脚本（开发辅助，非运行依赖）
```

## 🚀 本地运行

```bash
pip install PyQt5 requests google-auth
python create.py        # 或 run.bat
```

## 📦 打包发布

```bash
打包.bat
# 产物：dist\create\create.exe，整个 dist\create 文件夹即发布包
```

打包前 `打包.bat` 会先把 `dist\create\config.json` 备份到 `config.runtime.json`，打包后还原配置、密钥与提示音。

## 🔧 配置

`config.json` 主要项：

* `google_spreadsheet_id`：台账表格 ID
* `google_key_file`：服务账号密钥文件名
* `google_proxy`：留空则读 Windows 系统代理，读不到兜底 `127.0.0.1:7897`
* `*_refs`：各品种分段收盘基准
* `pos_snapshot` / `fund_snapshot`：持仓、资金冷启动回填快照

## 📱 手机版

`mobile_hud.html` 内 `GAS_URL` 指向 Apps Script Web App（`/exec`）。脚本项目 `rili-close`：读台账 + 服务端批量抓行情，返回聚合 JSON / JSONP。改线上脚本后需在 Apps Script「部署 → 管理部署 → 编辑 → 新版本 → 部署」发布，`/exec` 才生效。

## 📜 License

MIT
