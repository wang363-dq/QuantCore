# test_import_backtest.py — 验证回测引擎导入+运行
import sys, os
sys.path.insert(0, 'D:\\QuantCore')

print("=== 1. 导入策略 ===")
from backtest.strategies import DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy
print(f'Strategies OK: {[c.__name__ for c in [DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy]]}')

print("\n=== 2. 测试数据桥接 ===")
from backtest.quantcore_fetcher import get_or_fetch
df = get_or_fetch('000001', '2025-01-01', '2025-06-30')
print(f'Data OK: {len(df)} rows, columns={list(df.columns)}')
print(f'Close range: {df["close"].min():.2f} ~ {df["close"].max():.2f}')

print("\n=== 3. 单次回测 ===")
from backtest.engine import run_backtest
result = run_backtest('000001', DoubleMAStrategy, {'short_period':10, 'long_period':20},
                       start_date='2025-01-01', end_date='2025-06-30', initial_cash=500000)
print(f'Final: {result.get("final_value","?")}')
print(f'Trades: {result.get("total_trades","?")}')
print(f'Sharpe: {result.get("sharpe","?")}')
print(f'Drawdown: {result.get("max_drawdown","?")}')

print("\n=== 4. 多策略对比 ===")
from backtest.engine import run_multi_backtest
strategies = [
    ('DoubleMA', DoubleMAStrategy, {'short_period':10, 'long_period':20}),
    ('RSI', RSIStrategy, {'rsi_period':14}),
    ('Bollinger', BollingerStrategy, {'period':20}),
]
results = run_multi_backtest('000001', strategies, start_date='2025-01-01', end_date='2025-06-30')
for name, r in zip(['DoubleMA','RSI','Bollinger'], results):
    print(f'  {name}: final={r.get("final_value","?")}, returns={r.get("total_return","?")}%, trades={r.get("total_trades","?")}')

print("\n=== ALL OK ===")
