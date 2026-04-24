# -*- coding: utf-8 -*-
"""GoldenEye 黄金眼策略 — Backtrader包装版
将黄金眼评分逻辑简化为时序买卖信号策略"""

import sys, os
sys.path.insert(0, 'D:\\QuantCore')

import backtrader as bt
import numpy as np
import pandas as pd
from backtest.strategies import BaseStrategy, SignalType


class GoldenEyeStrategy(BaseStrategy):
    """黄金眼策略：检测超卖反弹+放量确认的入场信号
    
    逻辑：
    1. VAR23 < 0 且回升 → 超卖区反弹
    2. 成交量放量（volume_ratio > 1.2）
    3. 价格在MA60附近（< 1.5%偏离）
    4. 出现黄金眼开仓信号
    
    出场：跌破MA60/止损5%/止盈15%
    """
    params = (
        ('ma_period', 60),
        ('var_period', 23),
        ('vol_ratio_threshold', 1.2),
        ('trend_deviation', 0.015),
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('strategy_name', '黄金眼策略'),
    )

    def on_init(self):
        self.ma_trend = bt.indicators.SMA(self.datas[0], period=self.p.ma_period)
        self.ma60 = self.ma_trend
        # VAR23模拟：最近23日涨跌幅的加权
        self.var23 = bt.indicators.Momentum(self.datas[0], period=self.p.var_period)
        # 成交量EMA
        self.vol_ema = bt.indicators.EMA(self.datas[0].volume, period=20)
        self.entry_price = None

    def on_signal(self):
        pos = self.getposition()
        price = self.dataclose[0]
        ma60_v = self.ma60[0]
        vol = self.datas[0].volume[0]
        vol_ema_v = self.vol_ema[0]

        # VAR23 = 当前close/23日前close - 1的近似
        var_val = self.var23[0] / ma60_v if ma60_v != 0 else 0
        ma60_dev = (price - ma60_v) / ma60_v if ma60_v != 0 else 0
        vol_ratio = vol / vol_ema_v if vol_ema_v > 0 else 1

        if pos.size == 0:
            # 入场条件：
            # 1) 价格在MA60附近（不偏离超过阈值）
            # 2) 超卖反弹：Momentum回升（比前几bar大）
            # 3) 放量
            near_ma60 = abs(ma60_dev) < self.p.trend_deviation
            oversold_recovery = var_val > -0.05  # 动量回升
            volume_confirm = vol_ratio > self.p.vol_ratio_threshold

            if near_ma60 and oversold_recovery and volume_confirm:
                # 前一个bar的动量应该更小（确认回升）
                prev_var = self.var23[-1] / (
                    self.ma60[-1] if self.ma60[-1] != 0 else 1
                )
                if var_val > prev_var:
                    return SignalType.BUY
        else:
            # 出场条件：跌破MA60/止损/止盈
            if price < ma60_v * 0.99:
                return SignalType.CLOSE
            if self.entry_price:
                pnl = (price - self.entry_price) / self.entry_price
                if pnl <= -self.p.stop_loss:
                    return SignalType.CLOSE
                if pnl >= self.p.take_profit:
                    return SignalType.CLOSE

        return SignalType.HOLD


class ChanStrategy(BaseStrategy):
    """缠论策略：简化版 — 底分型确认+笔突破的进出场
    
    简化逻辑：
    1. 底分型形成(连续3bar: low[1]最低, 两侧更高) → 潜在买入
    2. 底分型后突破前高(超过底分型右边bar的高点) → 买入确认
    3. 顶分型形成(连续3bar: high[1]最高, 两侧更低) → 卖出信号
    4. 止损5%/止盈15%
    """
    params = (
        ('fractal_bars', 2),     # 分型左右bar数
        ('breakout_bars', 3),    # 突破确认等待bar数
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('ma_filter', 60),       # MA60趋势过滤
        ('strategy_name', '缠论策略'),
    )

    def on_init(self):
        self.ma60 = bt.indicators.SMA(self.datas[0], period=self.p.ma_filter)
        self.entry_bar = -999  # 记录入场bar索引

    def on_signal(self):
        pos = self.getposition()
        price = self.dataclose[0]
        ma60_v = self.ma60[0]

        # 计算分型
        # 底分型: 3根bar, 中间bar low最低
        # 顶分型: 3根bar, 中间bar high最高
        bottom_fractal = False
        top_fractal = False

        if len(self.datas[0]) >= 3:
            l0 = self.datas[0].low[-2]  # 左
            l1 = self.datas[0].low[-1]  # 中
            l2 = self.datas[0].low[0]   # 右 (当前)
            h0 = self.datas[0].high[-2]
            h1 = self.datas[0].high[-1]
            h2 = self.datas[0].high[0]

            # 底分型: l1 < l0 and l1 < l2
            bottom_fractal = l1 < l0 and l1 < l2
            # 顶分型: h1 > h0 and h1 > h2
            top_fractal = h1 > h0 and h1 > h2

        # 底分型突破确认: 当前close > 底分型右边bar high
        if len(self.datas[0]) >= 3:
            bottom_breakout = (price > self.datas[0].high[-1]) if bottom_fractal else False
        else:
            bottom_breakout = False

        if pos.size == 0:
            # 入场：底分型形成 + 突破确认 + MA60上方(上升趋势)
            above_ma60 = price > ma60_v
            if bottom_breakout and above_ma60:
                self.entry_bar = len(self.datas[0])
                return SignalType.BUY
        else:
            # 出场：
            # 1) 顶分型形成
            # 2) 止损止盈
            if top_fractal:
                return SignalType.CLOSE
            if self.entry_price:
                pnl = (price - self.entry_price) / self.entry_price
                if pnl <= -self.p.stop_loss:
                    return SignalType.CLOSE
                if pnl >= self.p.take_profit:
                    return SignalType.CLOSE

        return SignalType.HOLD
