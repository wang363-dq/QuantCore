# data/board.py — 板块资金/热度数据

import requests
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.moneyflow import get_moneyflow


class BoardAnalyzer:
    """板块分析"""

    def __init__(self):
        self.mf = get_moneyflow()

    def get_hot_boards(self, top_n=10):
        """获取热门板块（资金流入+涨幅）
        返回: [{name, main_net, change_pct, stock_count}, ...]
        """
        flow_data = self.mf.get_board_flow(top_n)
        return flow_data

    def get_board_stocks(self, board_code):
        """获取板块内个股（暂未实现，留接口）"""
        return []


_analyzer = None
def get_board():
    global _analyzer
    if _analyzer is None:
        _analyzer = BoardAnalyzer()
    return _analyzer
