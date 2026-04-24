# -*- coding: utf-8 -*-
"""
量化回测系统 v1.0
数据来源:腾讯财经(公司网络可用)
回测框架:Backtrader
策略:双均线 + RSI + MACD + 布林带 + 多策略共振
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import backtrader as bt
import sqlite3
import time
from datetime import datetime
from backtest.strategies import DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy
from backtest.quantcore_fetcher import get_history_tencent, get_or_fetch, save_to_db, load_from_db

DB_PATH = r'D:\QuantCore\data\quant.db'
RESULTS_DIR = r'D:\QuantCore\backtest_results'
os.makedirs(RESULTS_DIR, exist_ok=True)


def run_backtest(symbol, strategy_class, strategy_params=None,
                 start_date='2020-01-01', end_date=None,
                 initial_cash=None, commission=0.0003):
    """运行单次回测
    
    Args:
        symbol: 股票代码
        strategy_class: 策略类
        strategy_params: 策略参数
        start_date: 开始日期
        end_date: 结束日期
        initial_cash: 初始资金（None=自动计算，确保能买入至少1手）
        commission: 手续费
    """
    cerebro = bt.Cerebro(stdstats=False)

    params = strategy_params or {}
    cerebro.addstrategy(strategy_class, **params)

    # 加载数据
    df = get_or_fetch(symbol, start_date, end_date)
    if df is None or df.empty:
        return None

    # 自动计算初始资金：确保能买入至少1手（100股）+ 10%手续费缓冲
    if initial_cash is None:
        avg_price = df['close'].mean()
        min_cash = avg_price * 100 * 1.1  # 1手 + 10%缓冲
        initial_cash = max(100000, int(min_cash / 10000) * 10000)  # 至少10万，向上取整到万
        # 高价股（如茅台）需要更多资金
        if avg_price > 1000:
            initial_cash = max(initial_cash, 200000)

    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data)

    # 经纪商设置
    cerebro.broker.setcash(initial_cash)
    cerebro.broker.setcommission(commission=commission)
    cerebro.broker.set_coc(True)

    # 分析器
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                       riskfreerate=0.03, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='timereturn')

    initial = cerebro.broker.getvalue()
    results = cerebro.run()
    final = cerebro.broker.getvalue()

    strat = results[0]
    sharpe = strat.analyzers.sharpe.get_analysis()
    dd = strat.analyzers.drawdown.get_analysis()
    trades = strat.analyzers.trades.get_analysis()

    total_return = (final - initial) / initial * 100
    max_dd = dd.get('max', {}).get('drawdown', 0)

    total_n = trades.get('total', {}).get('total', 0)
    won_n = trades.get('won', {}).get('total', 0)
    lost_n = trades.get('lost', {}).get('total', 0)
    win_rate = won_n / total_n * 100 if total_n > 0 else 0

    avg_win = trades.get('won', {}).get('pnl', {}).get('average', 0)
    avg_loss = abs(trades.get('lost', {}).get('pnl', {}).get('average', 0))
    pl_ratio = avg_win / avg_loss if avg_loss > 0 else 0

    sr = sharpe.get('sharperatio')
    if sr is not None and (np.isnan(sr) or np.isinf(sr)):
        sr = None

    end_d = end_date or datetime.now().strftime('%Y-%m-%d')
    years = (pd.Timestamp(end_d) - pd.Timestamp(start_date)).days / 365.25
    annual_ret = ((final / initial) ** (1 / max(years, 0.01)) - 1) * 100

    return {
        'symbol': symbol,
        'strategy': strategy_class.__name__,
        'params': params,
        'start': start_date,
        'end': end_d,
        'initial': initial_cash,
        'final': round(final, 2),
        'total_ret': round(total_return, 2),
        'annual_ret': round(annual_ret, 2),
        'max_dd': round(max_dd, 2),
        'sharpe': round(sr, 2) if sr else None,
        'trades': total_n,
        'won': won_n,
        'lost': lost_n,
        'win_rate': round(win_rate, 1),
        'avg_win': round(avg_win, 2),
        'avg_loss': round(avg_loss, 2),
        'pl_ratio': round(pl_ratio, 2),
        'log': strat.trades_log[-30:] if hasattr(strat, 'trades_log') and strat.trades_log else [],
    }


def compare_strategies(symbol, start_date='2020-01-01', initial_cash=None):
    """对比所有策略"""
    # 自动调整初始资金:确保能买入至少1手(100股)
    if initial_cash is None:
        df_check = get_or_fetch(symbol, start_date)
        if df_check is not None and not df_check.empty:
            avg_price = df_check['close'].mean()
            min_cash = avg_price * 100 * 1.1  # 预留10%手续费
            initial_cash = max(100000, int(min_cash / 10000) * 10000)  # 向上取整到万
        else:
            initial_cash = 100000
    strategies = [
        ('双均线', DoubleMAStrategy,
         {'short_period': 5, 'long_period': 20, 'stop_loss': 0.05, 'take_profit': 0.10}),
        ('RSI超卖', RSIStrategy,
         {'rsi_period': 14, 'rsi_buy': 30, 'rsi_sell': 70,
          'stop_loss': 0.05, 'take_profit': 0.10}),
        ('布林带', BollingerStrategy,
         {'period': 20, 'devfactor': 2.0, 'stop_loss': 0.05, 'take_profit': 0.10}),
        ('MACD', MACDStrategy,
         {'fast_period': 12, 'slow_period': 26, 'signal_period': 9,
          'stop_loss': 0.05, 'take_profit': 0.10}),
        ('多共振', MultiStrategy,
         {'ma_period': 20, 'rsi_period': 14, 'volume_threshold': 1.5,
          'stop_loss': 0.05, 'take_profit': 0.15}),
    ]

    results = []
    print(f'\n策略对比: {symbol}  从 {start_date}')
    print('=' * 60)

    for name, cls, params in strategies:
        print(f'\n运行 {name} ({cls.__name__})...')
        r = run_backtest(symbol, cls, params, start_date, initial_cash=initial_cash)
        if r and r['trades'] > 0:
            results.append(r)
            print(f'  总收益: {r["total_ret"]:+.2f}% | 年化: {r["annual_ret"]:+.2f}%')
            print(f'  回撤: {r["max_dd"]:.2f}% | 夏普: {r["sharpe"]} | 胜率: {r["win_rate"]:.1f}%')
            time.sleep(1)

    if not results:
        print('没有有效的回测结果')
        return None

    df = pd.DataFrame(results)
    # 移除不可序列化的 log 列（含 dict list）
    if 'log' in df.columns:
        df = df.drop(columns=['log'])
    df = df.sort_values('sharpe', ascending=False, na_position='last')

    print('\n' + '=' * 60)
    print('综合排名（按夏普比率）:')
    print('=' * 60)
    for rank, row in df.iterrows():
        print(f"\n{row['strategy']}")
        print(f"  总收益: {row['total_ret']:+.2f}% | 年化: {row['annual_ret']:+.2f}% | "
              f"回撤: {row['max_dd']:.2f}%")
        print(f"  夏普: {row['sharpe']} | 胜率: {row['win_rate']:.1f}% | "
              f"盈亏比: {row['pl_ratio']} | 交易: {row['trades']}")

    out = rf'{RESULTS_DIR}\strategy_compare_{symbol}.csv'
    df.to_csv(out, index=False, encoding='utf-8-sig')
    print(f'\n已保存: {out}')
    return df


def optimize_ma(symbol, start_date='2020-01-01'):
    """双均线参数优化"""
    short_list = [3, 5, 7, 10, 12, 15]
    long_list = [20, 30, 40, 60, 120]

    results = []
    total = sum(1 for s in short_list for l in long_list if s < l)
    done = 0

    print(f'\n双均线参数优化: {symbol}  共 {total} 种组合')
    print('-' * 60)

    best = None
    for short in short_list:
        for long in long_list:
            if short >= long:
                continue
            done += 1
            params = {'short_period': short, 'long_period': long,
                     'stop_loss': 0.05, 'take_profit': 0.10}
            r = run_backtest(symbol, DoubleMAStrategy, params, start_date)
            if r and r['trades'] > 0:
                results.append(r)
                sr = r['sharpe'] if r['sharpe'] else -999
                if best is None or sr > (best['sharpe'] or -999):
                    best = r
                print(f'  [{done}/{total}] MA({short},{long}) -> '
                      f'收益:{r["total_ret"]:+.1f}% 胜率:{r["win_rate"]:.0f}% 夏普:{r["sharpe"]}')
            time.sleep(0.5)

    if not results:
        print('没有有效结果')
        return None

    df = pd.DataFrame(results)
    if 'log' in df.columns:
        df = df.drop(columns=['log'])
    df = df.sort_values('sharpe', ascending=False, na_position='last')

    print('\n' + '=' * 60)
    print(f'最优参数: MA({best["params"]["short_period"]},{best["params"]["long_period"]})')
    print(f'  总收益: {best["total_ret"]:+.2f}% | 年化: {best["annual_ret"]:+.2f}%')
    print(f'  回撤: {best["max_dd"]:.2f}% | 夏普: {best["sharpe"]} | '
          f'胜率: {best["win_rate"]:.1f}% | 盈亏比: {best["pl_ratio"]}')

    out = rf'{RESULTS_DIR}\ma_optimize_{symbol}.csv'
    df.to_csv(out, index=False, encoding='utf-8-sig')
    print(f'\n已保存: {out}')
    return df


def scan_stocks(symbols, strategy_class, params, start_date='2020-01-01'):
    """批量扫描多只股票"""
    results = []
    print(f'\n股票扫描: {strategy_class.__name__}  共 {len(symbols)} 只')
    print('=' * 60)

    for sym in symbols:
        print(f'\n扫描 {sym}...')
        r = run_backtest(sym, strategy_class, params, start_date)
        if r:
            results.append(r)
            flag = 'PASS' if r['win_rate'] >= 50 and r['total_ret'] > 0 else 'FAIL'
            print(f'  [{flag}] 收益:{r["total_ret"]:+.1f}% | '
                  f'年化:{r["annual_ret"]:+.1f}% | '
                  f'胜率:{r["win_rate"]:.0f}% | '
                  f'夏普:{r["sharpe"]} | '
                  f'交易:{r["trades"]}')
        time.sleep(1)

    if not results:
        return None

    df = pd.DataFrame(results)
    if 'log' in df.columns:
        df = df.drop(columns=['log'])
    df = df.sort_values('total_ret', ascending=False)

    print('\n' + '=' * 60)
    print('TOP 5:')
    for _, row in df.head(5).iterrows():
        print(f"\n  {row['symbol']}: 总收益 {row['total_ret']:+.2f}% | "
              f"年化 {row['annual_ret']:+.2f}% | "
              f"回撤 {row['max_dd']:.2f}%")
        print(f"  夏普 {row['sharpe']} | 胜率 {row['win_rate']:.1f}% | "
              f"盈亏比 {row['pl_ratio']} | 交易 {row['trades']}")

    out = rf'{RESULTS_DIR}\stock_scan_{strategy_class.__name__}.csv'
    df.to_csv(out, index=False, encoding='utf-8-sig')
    print(f'\n已保存: {out}')
    return df


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['compare', 'optimize', 'scan'],
                      default='compare')
    parser.add_argument('--symbol', default='600519')
    parser.add_argument('--start', default='2020-01-01')
    args = parser.parse_args()

    if args.mode == 'compare':
        compare_strategies(args.symbol, args.start)
    elif args.mode == 'optimize':
        optimize_ma(args.symbol, args.start)
    elif args.mode == 'scan':
        scan_stocks(['600519', '000858', '601318', '600036', '000333',
                     '002475', '300750', '600276', '002594', '601888'],
                    DoubleMAStrategy,
                    {'short_period': 5, 'long_period': 20,
                     'stop_loss': 0.05, 'take_profit': 0.10},
                    args.start)
