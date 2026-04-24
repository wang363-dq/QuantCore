# QuantCore API 文档

## 基础
- 根路径: http://localhost:5000
- 数据格式: JSON

## 端点列表

| 端点 | 方法 | 说明 |
|------|------|------|
| / | GET | 前端SPA页面 |
| /api/market | GET | 大盘概况(上证/深证/创业板/涨停跌停) |
| /api/prescreen | GET | 全市场初筛(约15秒执行) |
| /api/deepscreen | GET | 精筛(自动先调prescreen再深度评分) |
| /api/positions | GET | 当前持仓+汇总统计 |
| /api/position/add | POST | 添加持仓 |
| /api/position/close | POST | 平仓 |
| /api/position/update-price | POST | 更新持仓现价 |
| /api/futures | GET | 期货行情+价差套利信号 |
| /api/trades | GET | 模拟盘订单+统计 |
| /api/trade/open | POST | 模拟开仓 |
| /api/trade/close | POST | 模拟平仓 |
| /api/pledger/stats | GET | 完整交易统计+策略贡献度 |

## POST 请求格式

```
POST /api/position/add
{"code": "600276", "name": "恒瑞医药", "price": 45.50, "quantity": 200, "strategy": "资金流"}

POST /api/position/close
{"id": "600276_20260424_140000", "exit_price": 46.80}

POST /api/trade/open
{"code": "000001", "name": "平安银行", "price": 12.50, "quantity": 1000, "direction": "long", "strategy": "手动"}

POST /api/trade/close
{"id": "000001_20260424_140000", "price": 13.00}

POST /api/position/update-price
{"id": "600276_20260424_140000", "price": 47.00}
```
