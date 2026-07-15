# EMA 均线交叉提醒机器人

可配置的 **EMA 交叉策略提醒机器人**：从币安 / OKX / Gate 拉取加密货币（及各所上架的代币化/链上股票交易对）K 线，检测 EMA 金叉/死叉，并通过**企业微信群机器人**推送。

## 功能

- 自定义关注标的（交易所 + 交易对）
- 自定义交叉策略：快/慢 EMA 周期、提醒类型（金叉/死叉/全部）、K 线周期
- 默认策略：`EMA 50 / 100`，周期 `4H / 8H / 1D`
- 多数据源：Binance、OKX、Gate.io（公开 REST K 线，无需 API Key）
- 推送平台：企业微信机器人（可扩展）
- 本地状态去重：同一根 K 线同一信号只提醒一次
- **Web 配置界面**：密码登录后可视化管理标的 / 策略 / 推送

## 交易所 API 说明

| 交易所 | K 线接口 | 交易对示例 | 说明 |
|--------|----------|------------|------|
| 币安 Binance | `GET /api/v3/klines` | `BTCUSDT` | 现货公开接口；主站不可达时自动回退 `data-api.binance.vision` / `api.binance.us` |
| OKX | `GET /api/v5/market/candles` | `BTC-USDT` | 现货公开接口；链上/股票类合约按官方 `instId` 填写 |
| Gate.io | `GET /spot/candlesticks` | `BTC_USDT` | 现货公开接口；Gate Stock 交易对按官方 `currency_pair` 填写 |

> 「链上股票 / 代币化股票」本身没有统一独立行情源，通常以各交易所现货或 Stock 专区交易对形式提供。本机器人通过配置对应交易对即可监控。

## 快速开始

```bash
# 1. 安装
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# 2. 配置
cp config/config.example.yaml config/config.yaml
# 编辑 config.yaml：填入标的、企业微信 webhook

# 3. 运行
# 持续扫描
python -m ema_bot.main --config config/config.yaml

# 或只跑一轮（适合 crontab）
python -m ema_bot.main --config config/config.yaml --once

# 4. 启动 Web 配置界面（默认 http://127.0.0.1:8080/login）
python -m ema_bot.web --config config/config.yaml
# 默认示例密码见 config 中 web.password（请尽快修改）
```


## Web 配置界面

```bash
python -m ema_bot.web --config config/config.yaml
# 浏览器打开 http://127.0.0.1:8080/login
```

配置项（`config.yaml` 的 `web` 段）：

```yaml
web:
  enabled: true
  host: 127.0.0.1
  port: 8080
  secret_key: "change-me-to-a-long-random-string"
  password: "admin123"   # 首次可用明文；在界面改密后自动存为 password_hash
```

- 登录后可编辑：扫描间隔、EMA 策略、周期、标的、企业微信 Webhook、Web 密码
- 也可用环境变量 `EMA_WEB_PASSWORD` / `EMA_WEB_SECRET` 覆盖
- 未登录无法访问 `/api/config` 与配置页

## 配置示例

```yaml
strategy:
  fast_period: 50
  slow_period: 100
  intervals: [4h, 8h, 1d]
  alert_on: both          # golden | death | both
  closed_candle_only: true

symbols:
  - name: BTC
    exchange: binance
    symbol: BTCUSDT
  - name: ETH
    exchange: okx
    symbol: ETH-USDT
  - name: SOL
    exchange: gate
    symbol: SOL_USDT

notifiers:
  - type: wecom
    enabled: true
    webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=你的KEY"
    mention_all: false
```

### 获取企业微信 Webhook

1. 打开企业微信群聊 → 右上角 `...` → **添加群机器人**
2. 创建机器人后复制 Webhook 地址填入 `webhook_url`

## 项目结构

```
config/                 # 配置示例
src/ema_bot/
  config.py             # 配置加载校验
  exchanges/            # binance / okx / gate 客户端
  indicators/           # EMA 计算
  strategy/             # 交叉检测
  notifiers/            # 企业微信推送
  state/                # 去重状态
  scanner.py            # 扫描编排
  main.py               # 扫描入口
  web/                  # 密码登录的 Web 配置界面
tests/                  # 单元测试
```

## 测试

```bash
pip install -r requirements.txt
pip install -e .
pytest -q
```

## 注意事项

- Gate 不支持部分短周期（如 `3m`/`2h`/`6h`/`12h`），请按该所能力配置
- OKX 原生不提供 `8H`，机器人会自动用 `4H` 聚合合成 `8H`，以兼容默认策略
- 建议 `closed_candle_only: true`，避免未收盘 K 线产生假交叉
- Webhook 属于敏感信息，勿提交真实 `config.yaml` 到仓库
