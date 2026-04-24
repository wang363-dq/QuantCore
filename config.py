# QuantCore 全局配置
# 所有配置集中管理，避免硬编码

import os

# === 数据源 ===
DATA = {
    'kline_days': 365,          # 日K拉取天数
    'prescreen_refresh': 15,    # 初筛刷新间隔（分钟）
    'pool_monitor': 5,          # 持仓监控间隔（分钟）
}

# === 市场 ===
# 全市场初筛排除：北交所(8开头)、创业板(30开头)  — 按代码前缀
MARKET = {
    'kline_base_url': 'https://web.sqt.gtimg.cn/q=',
    'realtime_base_url': 'https://qt.gtimg.cn/q=',
    'moneyflow_source': 'eastmoney',  # 东方财富资金流
}

# === 期货 ===
FUTURES = {
    'pairs': [
        # (品种A, 品种B, 名称)
        ('M', 'RM', '豆粕-菜粕'),
    ],
    'contracts_per_pair': 2,      # 每个品种取的主连数
    'z_score_threshold': 2.0,     # Z-score触发阈值
    'lookback_days': 60,          # 回看天数
    'monitor_hours': (21, 23),    # 夜盘监控时段
}

# === 推送 ===
PUSH = {
    'wechat_channel': 'wechat-access',  # 微信通道名
    'enable_notify': True,              # 是否启用弹窗
}

# === 初筛参数 ===
SCREENING = {
    'max_prescreen': 50,          # 初筛池上限
    'min_moneyflow_rank': 0.2,    # 资金流排名前20%
    'min_volume_ratio': 1.5,      # 量比下限
    'board_top_n': 10,            # 取板块资金流入前10
    'min_rsi_oversold': 30,       # RSI超卖线
    'max_rsi_overbought': 70,     # RSI超买线
}

# === 回测默认参数 ===
BACKTEST = {
    'default_start': '20250101',
    'default_cash': 100000,
    'commission': 0.0003,        # 万3佣金
    'slippage': 0.001,           # 千1滑点
}

# === 路径 ===
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, 'data')
WEB_DIR = os.path.join(ROOT, 'web')

# 确保数据目录存在
os.makedirs(DATA_DIR, exist_ok=True)
