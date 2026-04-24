# -*- coding: utf-8 -*-
"""QuantCore 回测 API 路由"""

import sys, os, json, traceback, pandas as pd, numpy as np
sys.path.insert(0, 'D:\\QuantCore')

from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta

from backtest.engine import run_backtest
from backtest.strategies import (
    DoubleMAStrategy, RSIStrategy, BollingerStrategy, MACDStrategy, MultiStrategy
)
_sys_p = sys.path; _sys_p.insert(0, 'D:\\QuantCore\\backtest\\strategies')
from chan_golden import GoldenEyeStrategy, ChanStrategy

# AI策略钩子 — 由strategy_generator注入
_AI_HOOK = None

def set_ai_hook(hook_fn):
    global _AI_HOOK
    _AI_HOOK = hook_fn

def _get_registry():
    """基础策略 + AI生成策略"""
    r = dict(BASE_REGISTRY)
    if _AI_HOOK:
        try:
            for key, (cls, params_dict, name) in _AI_HOOK().items():
                if key not in r:
                    r[key] = {'name': name, 'class': cls, 'params': params_dict}
        except Exception:
            pass
    return r

BASE_REGISTRY = {
    'double_ma': {'name': '双均线', 'class': DoubleMAStrategy, 'params': {
        'short_period': {'type': 'int', 'default': 10, 'min': 5, 'max': 60, 'step': 5},
        'long_period': {'type': 'int', 'default': 30, 'min': 20, 'max': 120, 'step': 10},
        'stop_loss': {'type': 'float', 'default': 0.05, 'min': 0.01, 'max': 0.2, 'step': 0.01},
        'take_profit': {'type': 'float', 'default': 0.10, 'min': 0.02, 'max': 0.3, 'step': 0.01},
    }},
    'rsi': {'name': 'RSI', 'class': RSIStrategy, 'params': {
        'rsi_period': {'type': 'int', 'default': 14, 'min': 6, 'max': 30, 'step': 2},
        'rsi_buy': {'type': 'int', 'default': 30, 'min': 10, 'max': 40, 'step': 5},
        'rsi_sell': {'type': 'int', 'default': 70, 'min': 60, 'max': 90, 'step': 5},
    }},
    'bollinger': {'name': '布林带', 'class': BollingerStrategy, 'params': {
        'period': {'type': 'int', 'default': 20, 'min': 5, 'max': 50, 'step': 5},
        'devfactor': {'type': 'float', 'default': 2.0, 'min': 1.0, 'max': 3.0, 'step': 0.5},
    }},
    'macd': {'name': 'MACD', 'class': MACDStrategy, 'params': {
        'fast_period': {'type': 'int', 'default': 12, 'min': 5, 'max': 30, 'step': 1},
        'slow_period': {'type': 'int', 'default': 26, 'min': 15, 'max': 50, 'step': 1},
        'signal_period': {'type': 'int', 'default': 9, 'min': 5, 'max': 20, 'step': 1},
    }},
    'multi': {'name': '多策略共振', 'class': MultiStrategy, 'params': {
        'ma_period': {'type': 'int', 'default': 20, 'min': 10, 'max': 60, 'step': 5},
        'rsi_period': {'type': 'int', 'default': 14, 'min': 6, 'max': 30, 'step': 2},
        'volume_threshold': {'type': 'float', 'default': 1.5, 'min': 1.0, 'max': 5.0, 'step': 0.5},
    }},
    'golden_eye': {'name': '黄金眼', 'class': GoldenEyeStrategy, 'params': {
        'ma_period': {'type': 'int', 'default': 60, 'min': 20, 'max': 120, 'step': 10},
        'var_period': {'type': 'int', 'default': 23, 'min': 10, 'max': 60, 'step': 5},
        'vol_ratio_threshold': {'type': 'float', 'default': 1.2, 'min': 1.0, 'max': 3.0, 'step': 0.2},
        'trend_deviation': {'type': 'float', 'default': 0.015, 'min': 0.005, 'max': 0.05, 'step': 0.005},
    }},
    'chan': {'name': '缠论', 'class': ChanStrategy, 'params': {
        'fractal_bars': {'type': 'int', 'default': 2, 'min': 1, 'max': 5, 'step': 1},
        'breakout_bars': {'type': 'int', 'default': 3, 'min': 0, 'max': 10, 'step': 1},
        'ma_filter': {'type': 'int', 'default': 60, 'min': 20, 'max': 120, 'step': 10},
    }},
}

backtest_bp = Blueprint('backtest', __name__)


@backtest_bp.route('/api/backtest/strategies')
def list_strategies():
    reg = _get_registry()
    result = {}
    for key, info in reg.items():
        result[key] = {'name': info['name'], 'params': info['params']}
    return jsonify(result)


@backtest_bp.route('/api/backtest/run', methods=['POST'])
def run_single_backtest():
    data = request.get_json(force=True, silent=True) or {}
    symbol = data.get('symbol', '000001')
    strategy_key = data.get('strategy', 'double_ma')
    params = data.get('params', {})
    start_date = data.get('start_date', (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d'))
    end_date = data.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    initial_cash = data.get('initial_cash', 500000)

    reg = _get_registry()
    if strategy_key not in reg:
        return jsonify({'ok': False, 'error': f'未知策略: {strategy_key}'}), 400

    info = reg[strategy_key]
    strategy_class = info['class']

    try:
        result = run_backtest(
            symbol, strategy_class,
            strategy_params=params,
            start_date=start_date,
            end_date=end_date,
            initial_cash=initial_cash
        )
        if result is None:
            return jsonify({'ok': False, 'error': '回测返回空（数据不足？）'}), 400

        return jsonify({
            'ok': True,
            'result': {
                'symbol': result.get('symbol', symbol),
                'strategy': info['name'],
                'params': params,
                'start': start_date,
                'end': end_date,
                'initial_cash': result.get('initial', initial_cash),
                'final_value': round(result.get('final', 0), 2),
                'total_return_pct': round(result.get('total_ret', 0), 2),
                'annual_return_pct': round(result.get('annual_ret', 0), 2),
                'max_drawdown_pct': round(result.get('max_dd', 0), 2),
                'sharpe': result.get('sharpe'),
                'total_trades': result.get('trades', 0),
                'win_trades': result.get('won', 0),
                'loss_trades': result.get('lost', 0),
                'win_rate': result.get('win_rate', 0),
            }
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'ok': False, 'error': str(e)}), 500


@backtest_bp.route('/api/backtest/compare', methods=['POST'])
def compare_strategies_api():
    data = request.get_json(force=True, silent=True) or {}
    symbol = data.get('symbol', '000001')
    reg = _get_registry()
    strategy_keys = data.get('strategies', list(reg.keys())[:4])
    start_date = data.get('start_date', (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d'))
    end_date = data.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    initial_cash = data.get('initial_cash', 500000)

    results = []
    errors = []

    for key in strategy_keys:
        if key not in reg:
            errors.append(f'未知策略: {key}')
            continue
        info = reg[key]
        try:
            r = run_backtest(symbol, info['class'],
                           strategy_params={},
                           start_date=start_date,
                           end_date=end_date,
                           initial_cash=initial_cash)
            if r:
                results.append({
                    'strategy': info['name'],
                    'strategy_key': key,
                    'final_value': round(r.get('final', 0), 2),
                    'total_return_pct': round(r.get('total_ret', 0), 2),
                    'annual_return_pct': round(r.get('annual_ret', 0), 2),
                    'max_drawdown_pct': round(r.get('max_dd', 0), 2),
                    'sharpe': r.get('sharpe'),
                    'total_trades': r.get('trades', 0),
                    'win_rate': r.get('win_rate', 0),
                })
        except Exception as e:
            errors.append(f'{key}: {str(e)}')

    return jsonify({'ok': True, 'results': results, 'errors': errors})


@backtest_bp.route('/api/backtest/optimize', methods=['POST'])
def run_optimize_api():
    data = request.get_json(force=True, silent=True) or {}
    symbol = data.get('symbol', '000001')
    strategy_key = data.get('strategy', 'double_ma')
    param_name = data.get('param_name', 'short_period')
    param_values = data.get('param_values', [5, 10, 15, 20, 30])
    start_date = data.get('start_date', (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d'))
    end_date = data.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    initial_cash = data.get('initial_cash', 500000)

    reg = _get_registry()
    if strategy_key not in reg:
        return jsonify({'ok': False, 'error': f'未知策略: {strategy_key}'}), 400

    info = reg[strategy_key]
    strategy_class = info['class']
    base_params = data.get('base_params', {})
    if param_name in base_params:
        del base_params[param_name]

    results = []
    for val in param_values:
        try:
            p = {**base_params, param_name: val}
            r = run_backtest(symbol, strategy_class,
                           strategy_params=p,
                           start_date=start_date,
                           end_date=end_date,
                           initial_cash=initial_cash)
            if r:
                sharp = r.get('sharpe') or 0
                ret = r.get('total_ret', 0)
                win = r.get('win_rate', 0) / 100
                dd = r.get('max_dd', 0) / 100
                score = sharp * 0.3 + (ret / 50) * 0.3 + win * 0.2 + (1 - dd) * 0.15
                results.append({
                    'param_value': val,
                    'final_value': round(r.get('final', 0), 2),
                    'total_return_pct': round(ret, 2),
                    'max_drawdown_pct': round(r.get('max_dd', 0), 2),
                    'sharpe': round(sharp, 4) if sharp else None,
                    'total_trades': r.get('trades', 0),
                    'win_rate': r.get('win_rate', 0),
                    'score': round(score, 4),
                })
        except Exception as e:
            results.append({'param_value': val, 'error': str(e)})

    results.sort(key=lambda x: x.get('score', -999), reverse=True)

    return jsonify({
        'ok': True,
        'strategy': info['name'],
        'param_name': param_name,
        'symbol': symbol,
        'results': results,
        'best': results[0] if results else None
    })
