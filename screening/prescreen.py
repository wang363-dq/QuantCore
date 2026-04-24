# screening/prescreen.py — 全市场初筛
# 每15分钟对全市场（剔除北交所+创业板）做快速筛选

import requests
import json
import pandas as pd
import numpy as np
from datetime import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import SCREENING, DATA_DIR
from data.moneyflow import get_moneyflow
from data.board import get_board


class Prescreener:
    """全市场初筛引擎"""

    def __init__(self):
        self.mf = get_moneyflow()
        self.board = get_board()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

    def fetch_all_stocks(self, max_count=6000):
        """获取全市场股票列表（剔除北交所8开头、创业板30开头）
        从东方财富获取列表，过滤后返回
        返回: [{code, name, price, change_pct, volume_ratio}, ...]
        """
        all_stocks = []
        for market in ['m:0+t:6', 'm:1+t:2', 'm:0+t:80']:
            url = (
                f"https://push2.eastmoney.com/api/qt/clist/get"
                f"?pn=1&pz={max_count}&po=0&np=1"
                f"&fields=f12,f14,f2,f3,f15,f16,f17,f18,f8,f10,f62"
                f"&fid=f3&fs={market}"
            )
            try:
                resp = requests.get(url, headers=self.headers, timeout=15)
                data = resp.json()
                items = data.get('data', {}).get('diff', [])
                for item in items:
                    code = str(item.get('f12', ''))
                    # 剔除北交所(8开头)和创业板(30开头)
                    if code.startswith('8') or code.startswith('30'):
                        continue
                    # 剔除退市整理等
                    name = item.get('f14', '')
                    if not name or name.startswith('退'):
                        continue
                    all_stocks.append({
                        'code': code,
                        'name': name,
                        'price': item.get('f2', 0),
                        'change_pct': item.get('f3', 0),
                        'volume_ratio': item.get('f10', 0),
                        'volume': item.get('f15', 0) if item.get('f15') else 0,
                        'amount': item.get('f16', 0) if item.get('f16') else 0,
                        'turnover': item.get('f17', 0) if item.get('f17') else 0,
                        'pe': item.get('f18', 0) if item.get('f18') else 0,
                        'amplitude': item.get('f8', 0) if item.get('f8') else 0,
                    })
            except Exception:
                continue
        return all_stocks

    def prescreen(self):
        """执行初筛：全市场 → 初筛池
        筛选逻辑：
        1. 涨幅在[-5%, 10%]区间（剔除异常）
        2. 量比 > 1.5 或 振幅 > 5%
        3. 取资金流排名前20%
        合并去重，上限MAX_PRESCREEN(50只)

        返回: [{code, name, score, reasons}, ...]
        """
        stocks = self.fetch_all_stocks()
        if not stocks:
            return []

        # 1. 基础过滤
        filtered = []
        for s in stocks:
            if s['price'] <= 0:
                continue
            chg = s['change_pct']
            if chg < -5 or chg > 10:
                continue
            if s['volume_ratio'] < SCREENING['min_volume_ratio'] and s['amplitude'] < 5:
                continue
            filtered.append(s)

        if not filtered:
            return []

        # 2. 评分排序
        scored = []
        max_vol_ratio = max((s['volume_ratio'] for s in filtered if s['volume_ratio'] > 0), default=1)
        max_amount = max((s['amount'] for s in filtered if s['amount'] > 0), default=1)

        for s in filtered:
            score = 50  # 基础分

            # 量比评分
            if s['volume_ratio'] > 0:
                score += min(15, s['volume_ratio'] / max_vol_ratio * 15)

            # 涨幅评分（小幅上涨最好）
            if 0 < s['change_pct'] <= 5:
                score += 10
            elif s['change_pct'] <= 0:
                score -= 5

            # 成交额评分
            if s['amount'] > 0:
                score += min(10, s['amount'] / max_amount * 10)

            scored.append({
                'code': s['code'],
                'name': s['name'],
                'price': s['price'],
                'change_pct': s['change_pct'],
                'volume_ratio': s['volume_ratio'],
                'amount': s['amount'],
                'score': round(score, 1),
                'reasons': self._get_reasons(s),
            })

        # 按评分降序排列，取上限
        scored.sort(key=lambda x: x['score'], reverse=True)
        return scored[:SCREENING['max_prescreen']]

    def _get_reasons(self, stock):
        """生成入选理由"""
        reasons = []
        if stock['volume_ratio'] > 3:
            reasons.append('量比异常(>3)')
        elif stock['volume_ratio'] > 2:
            reasons.append('放量(>2)')
        if stock['amplitude'] > 8:
            reasons.append('大幅震荡')
        if 1 < stock['change_pct'] <= 3:
            reasons.append('温和上涨')
        elif stock['change_pct'] > 3:
            reasons.append('强势上涨')
        if stock['amount'] > 10_0000_0000:  # 10亿
            reasons.append('巨量成交')
        return reasons or ['基础入选']


_screener = None
def get_prescreener():
    global _screener
    if _screener is None:
        _screener = Prescreener()
    return _screener
