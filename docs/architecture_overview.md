# QuantCore 架构概述

**位置**: D:\QuantCore
**语言**: Python 3.13
**框架**: Flask (后端) + 原生JS (前端 SPA)
**数据源**: 腾讯财经(Sina/QQ) + 东方财富资金流

## 目录结构

```
D:\QuantCore
├── config.py               # 全局配置
├── server.py               # Flask 主服务 (17个API端点)
├── web/
│   └── index.html          # 前端 SPA (5个Tab)
├── data/
│   ├── kline.py            # 日K线获取（腾讯接口）
│   ├── market.py           # 大盘指数/涨停跌停
│   ├── moneyflow.py        # 东方财富资金流
│   ├── board.py            # 板块热度
│   └── futures.py          # 期货主连行情
├── screening/
│   ├── prescreen.py        # 全市场初筛（约15秒）
│   ├── deepscreen.py       # 精筛评分（技术+资金）
│   └── pool.py             # 持仓池管理+统计
├── trading/
│   └── ledger.py           # 模拟盘台账
├── futures/
│   └── arbitrage.py        # 价差套利引擎
├── push/
│   └── wechat.py           # 推送格式适配
├── cron/
│   ├── monitor.py          # 盘中异动监控（cron入口）
│   └── daily.py            # 收盘简报（cron入口）
└── docs/
    ├── 架构概述.md
    ├── API文档.md
    └── 模块说明.md
```

## 数据流

全市场(5000+只) -> 初筛过滤(量比>1.5/振幅>5%) -> 评分取TOP50 -> 精筛(技术+资金+初筛加权) -> 持仓池
