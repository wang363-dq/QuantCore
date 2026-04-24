#!/usr/bin/env python3
"""QuantCore 回测数据桥接 — 把kline模块包装成旧引擎需要的get_or_fetch接口"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from data.kline import get_kline

def get_history_tencent(symbol, start_date, end_date):
    """获取历史K线，兼容旧引擎格式"""
    k = get_kline()
    df = k.get_daily(symbol)
    if df is None or df.empty:
        return None
    df = df.copy()
    # 索引转成date列
    if not pd.api.types.is_datetime64_any_dtype(df.index):
        df['date'] = pd.to_datetime(df.iloc[:, 0])
    else:
        df['date'] = df.index

    if 'date' in df.columns:
        df.set_index('date', inplace=True)

    df.sort_index(inplace=True)
    df = df[(df.index >= start_date) & (df.index <= end_date)]

    # 统一列名小写
    col_map = {}
    for c in df.columns:
        lc = c.lower().strip()
        if lc in ('open','high','low','close','volume','amount','openinterest'):
            col_map[c] = lc
    df.rename(columns=col_map, inplace=True)

    for c in ['open','high','low','close']:
        if c not in df.columns:
            return None

    df['openinterest'] = 0
    return df


def get_or_fetch(symbol, start_date, end_date, db_path=None):
    """主入口：兼容旧接口"""
    return get_history_tencent(symbol, start_date, end_date)


def save_to_db(df, symbol, db_path):
    pass

def load_from_db(symbol, db_path, start_date, end_date):
    return get_history_tencent(symbol, start_date, end_date)
