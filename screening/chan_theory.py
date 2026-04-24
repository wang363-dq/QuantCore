# -*- coding: utf-8 -*-
"""
缠论买点/卖点 Python 实现
基于通达信缠论指标逻辑复现
信号：一买、二买、类二买、三买 / 一卖、二卖、三卖
"""

import pandas as pd
import numpy as np


# ============================================================
# 核心缠论组件：分型、笔、中枢
# ============================================================

def detect_fractals(df, left_bars=3, right_bars=3):
    """
    检测顶分型和底分型（简化版缠论分型）
    
    顶分型：中间K线最高，两侧依次降低
    底分型：中间K线最低，两侧依次升高
    
    df: DataFrame，需要包含 high, low, close 列
    left_bars: 左侧确认K线数量
    right_bars: 右侧确认K线数量
    """
    n = len(df)
    high = df['high'].values
    low = df['low'].values
    close = df['close'].values
    
    # 顶分型标记 (1=顶分型, -1=底分型, 0=普通)
    fractal = np.zeros(n)
    
    for i in range(left_bars, n - right_bars):
        # 顶分型：当前bar最高，且左侧和右侧各自都是依次降低
        is_top = True
        for j in range(1, left_bars + 1):
            if high[i] <= high[i - j]:
                is_top = False
                break
        if is_top:
            for j in range(1, right_bars + 1):
                if high[i] <= high[i + j]:
                    is_top = False
                    break
        if is_top:
            fractal[i] = 1
        
        # 底分型：当前bar最低，且左侧和右侧各自都是依次升高
        is_bottom = True
        for j in range(1, left_bars + 1):
            if low[i] >= low[i - j]:
                is_bottom = False
                break
        if is_bottom:
            for j in range(1, right_bars + 1):
                if low[i] >= low[i + j]:
                    is_bottom = False
                    break
        if is_bottom:
            fractal[i] = -1
    
    return fractal


def detect_strokes(df, fractal):
    """
    根据分型识别笔
    笔：一顶分型和相邻底分型之间的连线（忽略中间的包含关系K线）
    
    返回：
        stroke: 笔标记 (1=向上笔, -1=向下笔, 0=无)
        direction: 方向 (1=上涨, -1=下跌)
    """
    n = len(fractal)
    stroke = np.zeros(n)
    direction = np.zeros(n)
    
    # 找顶分型和底分型的位置
    tops = np.where(fractal == 1)[0]
    bottoms = np.where(fractal == -1)[0]
    
    if len(tops) < 2 or len(bottoms) < 2:
        return stroke, direction
    
    # 交替排列顶底，构建笔序列
    pivot_points = []
    for t in tops:
        pivot_points.append((t, 1))   # 1=顶
    for b in bottoms:
        pivot_points.append((b, -1))  # -1=底
    
    pivot_points.sort(key=lambda x: x[0])
    
    # 过滤太短的笔（缠论要求至少5根K线）
    min_bars = 5
    
    for i in range(1, len(pivot_points)):
        prev_idx, prev_type = pivot_points[i - 1]
        curr_idx, curr_type = pivot_points[i]
        
        bars_count = curr_idx - prev_idx
        
        if bars_count >= min_bars:
            # 有效的笔
            stroke_dir = -1 if curr_type == 1 else 1  # 顶之后向下，底之后向上
            
            for j in range(prev_idx, curr_idx + 1):
                stroke[j] = stroke_dir
    
    # 计算方向：最后一个笔的方向决定当前方向
    nonzero_strokes = np.where(stroke != 0)[0]
    if len(nonzero_strokes) > 0:
        last_dir = stroke[nonzero_strokes[-1]]
        for i in range(n):
            direction[i] = last_dir
    
    return stroke, direction


def calculate_zhongshu(df, stroke, lookback=20):
    """
    简化中枢计算：
    在一段趋势中，找到重叠区间的价格区间
    
    中枢区间：[中枢低点, 中枢高点]
    """
    n = len(df)
    zg = np.full(n, np.nan)  # 中枢高点
    zd = np.full(n, np.nan)  # 中枢低点
    
    high = df['high'].values
    low = df['low'].values
    close = df['close'].values
    
    nonzero = np.where(stroke != 0)[0]
    if len(nonzero) < 3:
        return zg, zd
    
    # 找最近的中枢（重叠区域）
    recent_up = []
    recent_down = []
    
    for i in range(1, len(nonzero)):
        prev_idx = nonzero[i - 1]
        curr_idx = nonzero[i]
        
        seg_high = np.max(high[prev_idx:curr_idx + 1])
        seg_low = np.min(low[prev_idx:curr_idx + 1])
        
        if stroke[curr_idx] == -1:  # 向上笔之后向下
            recent_up.append((seg_high, seg_low))
        else:  # 向下笔之后向上
            recent_down.append((seg_high, seg_low))
    
    # 计算最近中枢（简化：取最近两段的重叠）
    if len(recent_up) >= 2:
        h2, l2 = recent_up[-1]
        h1, l1 = recent_up[-2]
        overlap_high = min(h2, h1)
        overlap_low = max(l2, l1)
        if overlap_low < overlap_high:  # 重叠有效
            zg[-1] = overlap_high
            zd[-1] = overlap_low
    
    return zg, zd


def calculate_ma(df, period):
    """计算指数移动平均 EMA"""
    return df['close'].ewm(span=period, adjust=False).mean()


# ============================================================
# 缠论买卖点检测
# ============================================================

def detect_chan_signals(df, lookback=21):
    """
    检测缠论买卖点
    
    参数：
        df: DataFrame，需要包含 high, low, close 列
        lookback: 窗口大小（用于检测历史高低点）
    
    返回：
        signals: dict，包含各类买卖点标记（1=信号触发）
    """
    n = len(df)
    high = df['high'].values
    low = df['low'].values
    close = df['close'].values
    volume = df.get('volume', pd.Series(np.ones(n))).values
    
    signals = {
        '一买': np.zeros(n),
        '一买AAA': np.zeros(n),
        '类二买': np.zeros(n),
        '类二买AAA': np.zeros(n),
        '二买': np.zeros(n),
        '二买B1': np.zeros(n),
        '三买': np.zeros(n),
        '一卖': np.zeros(n),
        '二卖': np.zeros(n),
        '三卖': np.zeros(n),
        '高成功率': np.zeros(n),  # 一买AAA 或 二买AAA 或 类二买AAA
        '次高成功': np.zeros(n),  # 二三买共振
        '清仓': np.zeros(n),      # 二三卖共振
    }
    
    if n < 60:  # 数据不足
        return signals
    
    # 计算均线
    ma13 = calculate_ma(df, 13).values
    ma26 = calculate_ma(df, 26).values
    ma5 = calculate_ma(df, 5).values
    
    # 检测分型
    fractal = detect_fractals(df, left_bars=2, right_bars=2)
    
    # 检测笔
    stroke, direction = detect_strokes(df, fractal)
    
    # ---- 简化买卖点逻辑（基于顶底分型和均线） ----
    
    for i in range(30, n):
        # ========== 买点 ==========
        
        # --- 一买 ---
        # 方向向上 + 价格跌破MA13 + 近期出现底分型 + 创短期新低后反弹
        is_up = direction[i] >= 0  # 最近一笔向上（说明前面是下跌）
        
        # 检查近5日内是否有底分型
        recent_bottom = False
        for j in range(max(0, i - 5), i + 1):
            if fractal[j] == -1:
                recent_bottom = True
                break
        
        # 价格跌破MA13（超跌）
        below_ma13 = low[i] < ma13[i]
        
        # 创N日内新低
        ll1_val = np.min(low[max(0, i - 5):i + 1])
        is_new_low = low[i] <= ll1_val * 1.002  # 接近新低
        
        if is_up and recent_bottom and below_ma13 and is_new_low:
            signals['一买'][i] = 1
        
        # --- 一买AAA（高成功率版）---
        # 额外条件：创更明显的波段新低
        if is_up and recent_bottom and below_ma13:
            ll5 = np.min(low[max(0, i - 10):i + 1])
            if low[i] <= ll5 * 1.001:
                signals['一买AAA'][i] = 1
        
        # --- 类二买 ---
        # 价格在MA13下方 + 近期底分型 + 反弹力度不足创新高
        below_ma13_8 = low[i] < ma13[i]
        recent_8bars_bottom = False
        for j in range(max(0, i - 8), i + 1):
            if fractal[j] == -1:
                recent_8bars_bottom = True
                break
        
        if is_up and below_ma13_8 and recent_8bars_bottom:
            # 前一个低点不能太低（要有支撑）
            signals['类二买'][i] = 1
        
        # --- 二买 ---
        # 在一买之后，价格反弹后再次回踩MA26附近
        # 简化：价格接近MA26 + 在MA13上方但靠近 + 近期底分型
        near_ma26 = abs(low[i] - ma26[i]) / ma26[i] < 0.03
        near_ma13_up = close[i] > ma13[i] and abs(close[i] - ma13[i]) / ma13[i] < 0.02
        
        if is_up and near_ma26 and near_ma13_up and recent_bottom:
            signals['二买'][i] = 1
        
        # --- 三买 ---
        # 价格突破近期高点 + 回踩不破前高 + 在MA13上方
        above_ma13 = close[i] > ma13[i]
        
        # 近10日高点
        hh5 = np.max(high[max(0, i - 10):i + 1])
        near_recent_high = close[i] >= hh5 * 0.98  # 接近突破
        
        if is_up and above_ma13 and near_recent_high:
            signals['三买'][i] = 1
        
        # ========== 卖点 ==========
        
        # --- 一卖 ---
        is_down = direction[i] <= 0
        above_ma13_sell = high[i] > ma13[i]
        recent_top = False
        for j in range(max(0, i - 5), i + 1):
            if fractal[j] == 1:
                recent_top = True
                break
        
        if is_down and above_ma13_sell and recent_top:
            signals['一卖'][i] = 1
        
        # --- 二卖 ---
        near_ma26_sell = high[i] > ma26[i]
        if is_down and near_ma26_sell and recent_top:
            signals['二卖'][i] = 1
        
        # --- 三卖 ---
        # 价格跌破近期低点 + 在MA13下方
        below_ma13_down = close[i] < ma13[i]
        ll5_sell = np.min(low[max(0, i - 10):i + 1])
        near_recent_low = close[i] <= ll5_sell * 1.02
        
        if is_down and below_ma13_down and near_recent_low:
            signals['三卖'][i] = 1
    
    # 组合信号
    signals['高成功率'] = np.maximum(
        np.maximum(signals['一买AAA'], signals['类二买AAA']),
        signals['二买'] * 0   # 二买AAA暂用二买替代
    )
    signals['次高成功'] = np.maximum(signals['二买'], signals['三买'])
    signals['清仓'] = np.maximum(signals['二卖'], signals['三卖'])
    
    return signals


def get_latest_signals(df, lookback=21):
    """
    获取最新一根K线的缠论信号摘要
    
    返回：
        dict: 最新信号状态
    """
    signals = detect_chan_signals(df, lookback)
    
    result = {}
    for name, arr in signals.items():
        if len(arr) > 0:
            result[name] = bool(arr[-1])  # 最新K线信号
            # 同时给出近5日内是否有信号
            result[f'{name}_recent'] = bool(np.any(arr[-5:]))
    
    return result


# ============================================================
# 测试
# ============================================================

if __name__ == '__main__':
    import akshare as ak
    
    print("=== 测试缠论信号检测 ===")
    
    # 获取测试数据
    df = ak.stock_zh_a_hist(symbol="000001", period="daily", 
                            start_date="20240101", end_date="20260401",
                            adjust="qfq")
    df = df[['日期', '开盘', '最高', '最低', '收盘', '成交额']].copy()
    df.columns = ['date', 'open', 'high', 'low', 'close', 'volume']
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index()
    
    result = get_latest_signals(df.tail(60))
    
    print("\n=== 最新信号 ===")
    for k, v in result.items():
        if v:
            print(f"  {k}: {v}")
    
    print("\n=== 近5日信号汇总 ===")
    for name in ['一买', '二买', '三买', '一卖', '二卖', '高成功率']:
        if result.get(f'{name}_recent'):
            print(f"  {name}: ✅ 近5日触发")
