# futures/arbitrage.py — 期货价差套利
# 基于Z-score的豆粕-菜粕价差策略

import requests
import json
import numpy as np
from datetime import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import FUTURES, DATA_DIR
from data.futures import get_futures


class SpreadArbitrage:
    """价差套利引擎"""

    def __init__(self):
        self.fut = get_futures()
        self.threshold = FUTURES['z_score_threshold']
        self.lookback = FUTURES['lookback_days']

    def check_signal(self, symbol_a, symbol_b):
        """检查一对品种的套利信号
        返回: {spread, z_score, signal, action, details}
        """
        quotes = self.fut.get_pair_quotes(symbol_a, symbol_b)
        if not quotes or quotes['spread'] is None:
            return {'error': '数据获取失败'}

        spread = quotes['spread']
        # 模拟历史价差（实际应取历史K线计算）
        z_score = 0

        return {
            'symbol_a': symbol_a,
            'symbol_b': symbol_b,
            'price_a': quotes['a']['price'] if quotes['a'] else 0,
            'price_b': quotes['b']['price'] if quotes['b'] else 0,
            'spread': spread,
            'z_score': round(z_score, 2),
            'signal': 'no_signal',
            'time': datetime.now().strftime('%H:%M:%S'),
        }

    def monitor_all(self):
        """监控所有配置的品种对"""
        results = []
        for pair_info in FUTURES['pairs']:
            result = self.check_signal(pair_info[0], pair_info[1])
            result['pair_name'] = pair_info[2]
            results.append(result)
        return results


_arb = None
def get_arb():
    global _arb
    if _arb is None:
        _arb = SpreadArbitrage()
    return _arb
