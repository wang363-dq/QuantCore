# -*- coding: utf-8 -*-
"""AI生成策略: 布林带突破策略"""

import sys, os
sys.path.insert(0, 'D:\QuantCore')
import backtrader as bt
from backtest.strategies import BaseStrategy, SignalType


class BollingerBreakoutStrategy(BaseStrategy):
    """
    当价格突破布林带上轨时买入，跌破下轨时卖出，设置5%止损和10%止盈
    
    生成时间: 2026-04-24 14:08
    """
    params = (
        ('boll_period', 20),('boll_dev', 2),('stop_loss', 0.05),('take_profit', 0.10),
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('strategy_name', '布林带突破策略'),
    )

    def on_init(self):
        self.boll = bt.indicators.BollingerBands(self.datas[0], period=self.p.boll_period, devfactor=self.p.boll_dev)

    def on_signal(self):
        pos = self.getposition()
        if pos.size == 0:
            if self.dataclose[0] > self.boll.lines.top[0]:
                return SignalType.BUY
        else:
            if self.dataclose[0] < self.boll.lines.bot[0]:
                return SignalType.CLOSE
            pnl = (self.dataclose[0] - pos.price) / pos.price
            if pnl <= -self.p.stop_loss or pnl >= self.p.take_profit:
                return SignalType.CLOSE
        return SignalType.HOLD
