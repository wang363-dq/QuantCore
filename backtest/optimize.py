"""
策略参数优化实战
对 DoubleMAStrategy 进行网格搜索，寻找最优参数
"""
import sys
import os
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.param_optimizer import ParamOptimizer
from backtest.strategies import DoubleMAStrategy, RSIStrategy, BollingerStrategy

def optimize_double_ma():
    """优化双均线策略参数"""
    print("=" * 60)
    print("DoubleMAStrategy 参数网格搜索")
    print("=" * 60)

    # 参数空间
    param_space = {
        'short_period': [5, 10, 15, 20],
        'long_period': [30, 40, 60, 80],
    }

    opt = ParamOptimizer(
        strategy_class=DoubleMAStrategy,
        param_space=param_space,
        initial_cash=100000,
        commission=0.001
    )

    print(f"\n参数空间: {param_space}")
    print(f"总组合数: {len(list(itertools.product(*param_space.values())))}")
    print("\n开始优化...\n")

    result = opt.grid_search(symbol='600276', start_date='2023-01-01')

    print("\n" + "-" * 60)
    print("优化结果:")
    print("-" * 60)
    print(f"最优参数: {result.best_params}")
    print(f"最优夏普: {result.best_metrics.get('sharpe', 'N/A')}")
    print(f"最优收益: {result.best_metrics.get('total_return', 'N/A')}%")
    print(f"最大回撤: {result.best_metrics.get('max_drawdown', 'N/A')}%")
    print(f"交易次数: {result.best_metrics.get('trades', 'N/A')}")

    print("\nTop 5 参数组合:")
    for i, r in enumerate(result.all_results[:5], 1):
        p = r.params
        s = r.metrics.get('sharpe', 'N/A')
        ret = r.metrics.get('total_ret', 'N/A')
        print(f"  #{i} params={p}, sharpe={s}, ret={ret}%")

    # 保存结果
    if result.all_results:
        df = pd.DataFrame(result.all_results)
        out_path = os.path.join(os.path.dirname(__file__), 'data', 'optimize_double_ma.csv')
        df.to_csv(out_path, index=False, encoding='utf-8-sig')
        print(f"\n结果已保存: {out_path}")

    return result


def optimize_rsi():
    """优化RSI策略参数"""
    print("\n" + "=" * 60)
    print("RSIStrategy 参数网格搜索")
    print("=" * 60)

    param_space = {
        'rsi_period': [7, 14, 21],
        'rsi_buy': [20, 25, 30],
        'rsi_sell': [70, 75, 80],
    }

    opt = ParamOptimizer(
        strategy_class=RSIStrategy,
        param_space=param_space,
        initial_cash=100000,
        commission=0.001
    )

    print(f"\n参数空间: {param_space}")
    print(f"总组合数: {len(list(itertools.product(*param_space.values())))}")
    print("\n开始优化...\n")

    result = opt.grid_search(symbol='600276', start_date='2023-01-01')

    print("\n" + "-" * 60)
    print("优化结果:")
    print("-" * 60)
    print(f"最优参数: {result.best_params}")
    print(f"最优夏普: {result.best_metrics.get('sharpe', 'N/A')}")
    print(f"最优收益: {result.best_metrics.get('total_return', 'N/A')}%")

    return result


def optimize_bollinger():
    """优化布林带策略参数"""
    print("\n" + "=" * 60)
    print("BollingerStrategy 参数网格搜索")
    print("=" * 60)

    param_space = {
        'period': [10, 20, 30],
        'devfactor': [1.5, 2.0, 2.5],
    }

    opt = ParamOptimizer(
        strategy_class=BollingerStrategy,
        param_space=param_space,
        initial_cash=100000,
        commission=0.001
    )

    print(f"\n参数空间: {param_space}")
    print(f"总组合数: {len(list(itertools.product(*param_space.values())))}")
    print("\n开始优化...\n")

    result = opt.grid_search(symbol='600276', start_date='2023-01-01')

    print("\n" + "-" * 60)
    print("优化结果:")
    print("-" * 60)
    print(f"最优参数: {result.best_params}")
    print(f"最优夏普: {result.best_metrics.get('sharpe', 'N/A')}")
    print(f"最优收益: {result.best_metrics.get('total_return', 'N/A')}%")

    return result


if __name__ == '__main__':
    import itertools

    print("\n[1/3] 优化双均线策略...")
    r1 = optimize_double_ma()

    print("\n[2/3] 优化RSI策略...")
    r2 = optimize_rsi()

    print("\n[3/3] 优化布林带策略...")
    r3 = optimize_bollinger()

    print("\n" + "=" * 60)
    print("全部优化完成!")
    print("=" * 60)
    print(f"DoubleMA最优: {r1.best_params}")
    print(f"RSI最优: {r2.best_params}")
    print(f"Bollinger最优: {r3.best_params}")
