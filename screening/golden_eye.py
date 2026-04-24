# -*- coding: utf-8 -*-
"""
黄金眼系统 Python 实现
基于通达信黄金眼指标逻辑复现
核心信号：
  - 回调买（VAR23低位金叉）
  - ▲买入（金钻趋势上穿+K线确认）
  - 金钻起涨（量价异动+均线多头）
"""

import pandas as pd
import numpy as np


# ============================================================
# 黄金眼核心指标
# ============================================================

def calculate_golden_trend(df, period=25):
    """
    金钻趋势线（下轨）
    通达信原版：XMA(XMA(L,25),25) - (XMA(XMA(H,25),25)-XMA(XMA(L,25),25))*1
    Python近似：使用双EMA平滑的低轨
    """
    close = df['close']
    high = df['high']
    low = df['low']
    
    # 第一层 EMA 平滑
    ema_low = low.ewm(span=period, adjust=False).mean()
    ema_high = high.ewm(span=period, adjust=False).mean()
    ema_close = close.ewm(span=period, adjust=False).mean()
    
    # 第二层 EMA 平滑（近似 XMA 的多次平滑效果）
    ema_low2 = ema_low.ewm(span=period, adjust=False).mean()
    ema_high2 = ema_high.ewm(span=period, adjust=False).mean()
    
    # 金钻趋势（下轨）
    channel_width = ema_high2 - ema_low2
    golden_trend = ema_low2 - channel_width * 1
    
    # 金牛（上轨）
    golden_bull = ema_high2 + channel_width * 1
    
    # 金牛2（金钻趋势的EMA平滑）
    golden_bull2 = golden_trend.ewm(span=25, adjust=False).mean()
    
    return golden_trend, golden_bull, golden_bull2


def calculate_var23(df, period=6):
    """
    VAR23 核心动量指标
    通达信原版：100*XMA(XMA((C-REF(C,1)),6),6)/XMA(XMA(ABS(C-REF(C,1)),6),6)
    Python近似：双EMA平滑的动量比率（类似 RSI 的变体）
    
    原理：短期动量除以波动率，标准化后的动量强度
    """
    close = df['close']
    
    # 价格变化
    returns = close.diff()  # C - REF(C,1)
    abs_returns = returns.abs()
    
    # 第一层 EMA 平滑
    ema_ret = returns.ewm(span=period, adjust=False).mean()
    ema_abs_ret = abs_returns.ewm(span=period, adjust=False).mean()
    
    # 第二层 EMA 平滑
    ema_ret2 = ema_ret.ewm(span=period, adjust=False).mean()
    ema_abs_ret2 = ema_abs_ret.ewm(span=period, adjust=False).mean()
    
    # VAR23：动量/波动率（类似RSI但用了双重平滑）
    var23 = 100 * ema_ret2 / (ema_abs_ret2 + 1e-10)
    
    return var23


def calculate_volume_proxy(df):
    """
    用成交量近似大单净流入方向（简化版）
    通达信原版用 QJ0-QJ4 分单计算，
    这里用成交量变化 + 价格变化 来近似
    """
    close = df['close']
    open_ = df['open']
    volume = df['volume']
    
    # 价格涨跌
    price_up = (close > close.shift(1)).astype(float) * volume
    price_down = (close < close.shift(1)).astype(float) * volume
    
    # 净流入近似（大单方向）
    v2 = price_up - price_down  # 类似 VAR23 的简化版
    v2_smooth = v2.ewm(span=2, adjust=False).mean()
    
    # V5, V10, V20 均线
    v5 = v2_smooth.ewm(span=5, adjust=False).mean()
    v10 = v5.ewm(span=5, adjust=False).mean()
    v20 = v10.ewm(span=5, adjust=False).mean()
    
    return v2_smooth, v5, v10, v20


def detect_callback_buy(var23):
    """
    回调买信号
    条件：VAR23近2日最低点 且 上穿其均线
    """
    n = len(var23)
    signal = np.zeros(n)
    
    for i in range(2, n):
        # 近2日内VAR23最低
        var23_min = var23.iloc[max(0, i-2):i+1].min()
        is_at_low = var23.iloc[i] <= var23_min * 1.01  # 接近最低
        
        # VAR23上穿其均线
        ma_var23 = var23.iloc[max(0, i-5):i+1].mean()
        crossed_up = var23.iloc[i] > ma_var23 and var23.iloc[i-1] <= ma_var23 * 0.99
        
        # VAR23 < 0（超卖区域）
        is_oversold = var23.iloc[i] < 0
        
        if is_at_low and crossed_up and is_oversold:
            signal[i] = 1
    
    return pd.Series(signal, index=var23.index)


def detect_golden_entry(df, golden_trend, var23, ma5, ma60):
    """
    ▲买入 信号
    条件：金钻趋势上穿最高价 + 回调买确认
    """
    n = len(df)
    high = df['high'].values
    close = df['close'].values
    low = df['low'].values
    
    signal = np.zeros(n)
    golden_trend_arr = golden_trend.values
    var23_arr = var23.values
    
    for i in range(2, n):
        # 金钻趋势上穿最高价
        trend_cross_high = (close[i] > golden_trend_arr[i] and 
                           close[i-1] <= golden_trend_arr[i-1])
        
        # 回调买成立
        callback = (var23_arr[i] < 0 and var23_arr[i] > var23_arr[i-1])
        
        # 当日最低价 <= 金钻趋势
        near_trend = low[i] <= golden_trend_arr[i] * 1.01
        
        if trend_cross_high and callback and near_trend:
            signal[i] = 1
    
    return pd.Series(signal, index=df.index)


def detect_golden_rising(df, v2_smooth, ma5, ma60):
    """
    金钻起涨 信号
    条件：量能异动（V2由负转正）+ 均线多头 + 涨幅>=2%
    """
    n = len(df)
    close = df['close'].values
    
    signal = np.zeros(n)
    v2_arr = v2_smooth.values
    ma5_arr = ma5.values
    ma60_arr = ma60.values
    
    for i in range(2, n):
        # V2由负转正（量能异动）
        vol_reversal = v2_arr[i] > 0 and v2_arr[i-1] <= 0
        
        # 均线多头排列（MA5 > MA60）
        ma_bull = ma5_arr[i] > ma60_arr[i]
        
        # 涨幅>=2%
        gain = (close[i] - close[i-1]) / close[i-1]
        has_gain = gain >= 0.02
        
        if vol_reversal and ma_bull and has_gain:
            signal[i] = 1
    
    return pd.Series(signal, index=df.index)


# ============================================================
# 主函数：黄金眼信号检测
# ============================================================

def detect_golden_eye_signals(df, period=25):
    """
    检测黄金眼所有信号
    
    返回：
        dict: 各类信号标记 DataFrame
    """
    results = {}
    
    # 1. 金钻趋势线
    golden_trend, golden_bull, golden_bull2 = calculate_golden_trend(df, period)
    results['金钻趋势'] = golden_trend
    results['金牛'] = golden_bull
    results['金牛2'] = golden_bull2
    
    # 2. VAR23 动量
    var23 = calculate_var23(df)
    results['VAR23'] = var23
    
    # 3. 均线
    ma5 = df['close'].ewm(span=5, adjust=False).mean()
    ma60 = df['close'].ewm(span=60, adjust=False).mean()
    results['MA5'] = ma5
    results['MA60'] = ma60
    
    # 4. 量能
    v2_smooth, v5, v10, v20 = calculate_volume_proxy(df)
    results['V2'] = v2_smooth
    results['V5'] = v5
    
    # 5. 买卖信号
    results['回调买'] = detect_callback_buy(var23)
    results['▲买入'] = detect_golden_entry(df, golden_trend, var23, ma5, ma60)
    results['金钻起涨'] = detect_golden_rising(df, v2_smooth, ma5, ma60)
    
    # 6. 综合信号
    # 均线多头（MA5 > MA60）
    results['均线多头'] = (ma5 > ma60).astype(int)
    
    # 黄金眼共振（任意买入信号）
    results['黄金眼共振'] = np.maximum(
        np.maximum(results['回调买'], results['▲买入']),
        results['金钻起涨']
    )
    
    return results


def get_latest_golden_eye(df):
    """
    获取黄金眼最新信号摘要
    """
    if len(df) < 60:
        return {}
    
    signals = detect_golden_eye_signals(df)
    
    result = {}
    # 只输出关键买卖信号
    key_signals = ['回调买', '▲买入', '金钻起涨', '黄金眼共振', '均线多头']
    
    for name in key_signals:
        if name in signals:
            arr = signals[name]
            result[name] = bool(arr.iloc[-1])
            result[f'{name}_recent'] = bool(np.any(arr[-5:]))
            # 给出信号数量
            result[f'{name}_count'] = int(np.sum(arr[-20:]))
    
    # 额外输出VAR23当前值（用于判断超卖）
    result['VAR23_current'] = round(signals['VAR23'].iloc[-1], 2)
    result['VAR23_oversold'] = signals['VAR23'].iloc[-1] < 0
    
    # 金钻趋势与价格关系
    result['金钻趋势_value'] = round(signals['金钻趋势'].iloc[-1], 2)
    result['close_vs_trend'] = 'above' if df['close'].iloc[-1] > signals['金钻趋势'].iloc[-1] else 'below'
    
    return result


# ============================================================
# 测试
# ============================================================

if __name__ == '__main__':
    import akshare as ak
    
    print("=== 测试黄金眼信号检测 ===")
    
    df = ak.stock_zh_a_hist(symbol="000001", period="daily",
                            start_date="20240101", end_date="20260401",
                            adjust="qfq")
    df = df[['日期', '开盘', '最高', '最低', '收盘', '成交额']].copy()
    df.columns = ['date', 'open', 'high', 'low', 'close', 'volume']
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index()
    
    result = get_latest_golden_eye(df.tail(60))
    
    print("\n=== 最新信号 ===")
    for k, v in result.items():
        print(f"  {k}: {v}")
