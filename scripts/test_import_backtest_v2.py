# test_import_backtest_v2.py — 完整回测引擎验证
import sys, os
sys.path.insert(0, 'D:\\QuantCore')
import json

print("=== 1. 导入策略 ===")
from backtest.strategies import DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy
print(f'Strategies OK: {len([DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy])} strats')

print("\n=== 2. 测试数据桥接 ===")
from backtest.quantcore_fetcher import get_or_fetch
df = get_or_fetch('000001', '2025-01-01', '2025-06-30')
print(f'Data OK: {len(df)} rows, close range {df["close"].min():.2f}~{df["close"].max():.2f}')

print("\n=== 3. 单次回测 (DoubleMA) ===")
from backtest.engine import run_backtest
result = run_backtest('000001', DoubleMAStrategy, {'short_period':10, 'long_period':20},
                       start_date='2025-01-01', end_date='2025-06-30', initial_cash=500000)
# 看看result结构
print(f'Result type: {type(result).__name__}')
if isinstance(result, dict):
    for k, v in result.items():
        print(f'  {k}: {v}'[:120])
else:
    print(str(result)[:500])

print("\n=== 4. 多策略对比 ===")
from backtest.engine import compare_strategies
comparison = compare_strategies('000001', start_date='2025-01-01', end_date='2025-06-30')
print(f'Comparison type: {type(comparison).__name__}')
if isinstance(comparison, dict):
    for k, v in comparison.items():
        if k != 'equity_curves':
            print(f'  {k}: {v}'[:120])
elif isinstance(comparison, list):
    for r in comparison[:3]:
        print(str(r)[:150])
else:
    print(str(comparison)[:500])

print("\n=== 5. 参数优化 ===")
from backtest.engine import optimize_ma
opt = optimize_ma('000001', start_date='2025-01-01', end_date='2025-06-30', 
                   short_range=range(5, 21, 5), long_range=range(30, 81, 20))
print(f'Optimize type: {type(opt).__name__}')
if isinstance(opt, list):
    for r in opt[:5]:
        print(f'  short={r.get("short_period","?")}, long={r.get("long_period","?")}, final={r.get("final_value","?"):.2f}')
elif isinstance(opt, dict):
    for k, v in list(opt.items())[:5]:
        print(f'  {k}: {v}'[:120])

print("\n=== ALL OK ===")
