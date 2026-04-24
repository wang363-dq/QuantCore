# -*- coding: utf-8 -*-
"""AI生成策略: 均线交叉策略"""

import sys, os
sys.path.insert(0, 'D:\QuantCore')
import backtrader as bt
from backtest.strategies import BaseStrategy, SignalType


class SmaCrossStrategy(BaseStrategy):
    """
    当5日均线上穿10日均线时买入，下穿时卖出
    
    生成时间: 2026-04-24 14:10
    """
    params = (
        ('fast_period', 5),('slow_period', 10),('stop_loss', 0.05),('take_profit', 0.10),
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('strategy_name', '均线交叉策略'),
    )

    def on_init(self):
        self.sma_fast = bt.indicators.SMA(self.datas[0], period=self.p.fast_period)
        self.sma_slow = bt.indicators.SMA(self.datas[0], period=self.p.slow_period)
        self.crossover = bt.indicators.CrossOver(self.sma_fast, self.sma_slow)

    def on_signal(self):
        pos = self.getposition()
        if pos.size == 0:
            if self.crossover[0] == 1:
                return SignalType.BUY
        else:
            if self.crossover[0] == -1:
                return SignalType.CLOSE
            if self.p.stop_loss > 0 and self.dataclose[0] <= pos.price * (1 - self.p.stop_loss):
                return SignalType.CLOSE
            if self.p.take_profit > 0 and self.dataclose[0] >= pos.price * (1 + self.p.take_profit):
                return SignalType.CLOSE
        return SignalType.HOLD
