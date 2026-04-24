# data/futures.py — 期货主连行情

import requests
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_DIR


class FuturesFetcher:
    """期货主连行情获取（腾讯接口）"""

    def __init__(self):
        self.cache_dir = os.path.join(DATA_DIR, 'futures_cache')
        os.makedirs(self.cache_dir, exist_ok=True)

    def get_main_contract(self, symbol):
        """获取主连合约行情
        symbol: 品种代码，如 'M' (豆粕), 'RM' (菜粕)
        腾讯期货格式: qf_{exchange}{code}
        """
        codes = {
            'M': 'nf_M0',    # 豆粕主连
            'RM': 'nf_RM0',  # 菜粕主连
            'RB': 'nf_RB0',  # 螺纹钢主连
            'HC': 'nf_HC0',  # 热卷主连
            'I': 'nf_I0',    # 铁矿石
            'J': 'nf_J0',    # 焦炭
            'JM': 'nf_JM0',  # 焦煤
            'MA': 'nf_MA0',  # 甲醇
            'P': 'nf_P0',    # 棕榈油
            'Y': 'nf_Y0',    # 豆油
        }
        tx_code = codes.get(symbol)
        if not tx_code:
            return None

        url = f'https://qt.gtimg.cn/q={tx_code}'
        try:
            resp = requests.get(url, timeout=10)
            resp.encoding = 'gbk'
            if '~' not in resp.text:
                return None
            parts = resp.text.split('~')
            return {
                'symbol': symbol,
                'name': parts[1] if len(parts) > 1 else symbol,
                'price': float(parts[3]) if parts[3] else 0,
                'change': float(parts[31]) if len(parts) > 31 and parts[31] else 0,
                'change_pct': float(parts[32]) if len(parts) > 32 and parts[32] else 0,
                'volume': int(float(parts[6])) if parts[6] else 0,
                'open_interest': int(float(parts[10])) if len(parts) > 10 and parts[10] else 0,
                'high': float(parts[33]) if len(parts) > 33 and parts[33] else 0,
                'low': float(parts[34]) if len(parts) > 34 and parts[34] else 0,
                'time': parts[30] if len(parts) > 30 else '',
            }
        except Exception:
            return None

    def get_pair_quotes(self, symbol_a, symbol_b):
        """获取一对品种的报价"""
        a = self.get_main_contract(symbol_a)
        b = self.get_main_contract(symbol_b)
        return {'a': a, 'b': b, 'spread': (a['price'] - b['price']) if a and b else None}


_fetcher = None
def get_futures():
    global _fetcher
    if _fetcher is None:
        _fetcher = FuturesFetcher()
    return _fetcher
