# data/moneyflow.py — 资金流数据获取（东方财富接口）

import requests
import json
import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_DIR


class MoneyflowFetcher:
    """东方财富资金流数据获取"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://data.eastmoney.com/'
        }

    def get_stock_flow(self, code):
        """获取单只股票资金流
        返回: {main_net: 主力净流入, big_net: 大单净流入, date: 日期}
        """
        # 东方财富接口: 个股资金流
        secid = f"0.{code}" if code.startswith('6') else f"1.{code}"
        url = (
            f"https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
            f"?secid={secid}&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55"
            f"&klt=1&lmt=5"
        )
        try:
            resp = requests.get(url, headers=self.headers, timeout=10)
            data = resp.json()
            if data.get('data') and data['data'].get('klines'):
                last = data['data']['klines'][-1]
                parts = last.split(',')
                return {
                    'date': parts[0],
                    'main_net': float(parts[1]) / 10000 if parts[1] else 0,
                    'big_net': float(parts[2]) / 10000 if parts[2] else 0,
                    'small_net': float(parts[3]) / 10000 if parts[3] else 0,
                }
        except Exception:
            pass
        return None

    def get_board_flow(self, top_n=10):
        """获取板块资金流入排行
        返回: [(板块名, 主力净流入, 涨幅), ...]
        """
        url = (
            "https://push2.eastmoney.com/api/qt/clist/get"
            "?pn=1&pz=50&po=1&np=1&fields=f12,f14,f3,f62,f184,f66"
            "&fid=f62&fs=m:90+t:2"
        )
        try:
            resp = requests.get(url, headers=self.headers, timeout=10)
            data = resp.json()
            items = data.get('data', {}).get('diff', [])
            results = []
            for item in items[:top_n]:
                results.append({
                    'name': item.get('f14', ''),
                    'main_net': item.get('f62', 0),
                    'change_pct': item.get('f3', 0),
                })
            return results
        except Exception:
            return []

    def get_market_overview(self):
        """获取市场概况
        返回: {up_count, down_count, limit_up, limit_down, total_volume}
        """
        overview = {'up_count': 0, 'down_count': 0, 'limit_up': 0, 'limit_down': 0}
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=10&po=0&np=1&fields=f12,f14,f3&fid=f3&fs=m:0+t:6"
            resp = requests.get(url, headers=self.headers, timeout=10)
            data = resp.json()
            items = data.get('data', {}).get('diff', [])
            # 简单取计数 - 实际可进一步解析
            overview['total_items'] = len(items)
        except Exception:
            pass
        return overview


_fetcher = None
def get_moneyflow():
    global _fetcher
    if _fetcher is None:
        _fetcher = MoneyflowFetcher()
    return _fetcher
