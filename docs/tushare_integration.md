# Tushare Pro 集成

## 配置状态
- **Token**: c63c29...（用户已注册）
- **存储位置**:
  1. 用户环境变量（`[Environment]::User`）
  2. Windows注册表 `HKCU\Environment\TUSHARE_TOKEN`
  3. `D:\QuantCore\scripts\start_server.bat`（bat wrapper）
  4. `D:\QuantCore\scripts\launch.vbs`（开机自启）

## 双数据源架构
```
kline.py:_get_ts_token() →
  os.environ['TUSHARE_TOKEN'] 优先
  → 没有则 winreg 读 HKCU\Environment
  → 有Token → Tushare Pro（精确数据）
  → 没有 → 新浪接口（估算成交额）
```

## K线数据差异
- **Tushare**: amount单位千元，volume单位手
- **新浪**: amount估算值，volume单位股
