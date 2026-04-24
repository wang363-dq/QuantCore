# data/market.py — 大盘指数/市场人气

import requests
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class MarketFetcher:
    """大盘指数与市场人气数据"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

    def get_index_snapshot(self):
        """获取主要指数快照
        返回: {sh: {name, price, change_pct}, sz: {}, cy: {}}
        """
        codes = {
            'sh': 'sh000001',
            'sz': 'sz399001',
            'cy': 'sz399006',
            'zz500': 'sh000905',
            'hs300': 'sh000300',
        }
        results = {}
        for key, code in codes.items():
            url = f'https://qt.gtimg.cn/q={code}'
            try:
                resp = requests.get(url, timeout=5)
                resp.encoding = 'gbk'
                if '~' in resp.text:
                    parts = resp.text.split('~')
                    results[key] = {
                        'name': parts[1],
                        'price': float(parts[3]) if parts[3] else 0,
                        'change_pct': float(parts[32]) if len(parts) > 32 and parts[32] else 0,
                        'change': float(parts[31]) if len(parts) > 31 and parts[31] else 0,
                        'volume': float(parts[6]) if parts[6] else 0,
                    }
            except Exception:
                continue
        return results

    def get_limit_up_down(self):
        """获取涨停跌停概况（通过东方财富）"""
        url = (
            "https://push2.eastmoney.com/api/qt/clist/get"
            "?pn=1&pz=20&po=0&np=1&fields=f12,f14,f3"
            "&fid=f3&fs=m:0+t:6"
        )
        try:
            resp = requests.get(url, headers=self.headers, timeout=5)
            data = resp.json()
            items = data.get('data', {}).get('diff', [])
            up = sum(1 for i in items if i.get('f3', 0) > 9.5)
            down = sum(1 for i in items if i.get('f3', 0) < -9.5)
            return {'limit_up': up, 'limit_down': down, 'total': len(items)}
        except Exception:
            return {'limit_up': 0, 'limit_down': 0, 'total': 0}


_fetcher = None
def get_market():
    global _fetcher
    if _fetcher is None:
        _fetcher = MarketFetcher()
    return _fetcher
