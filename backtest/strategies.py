# -*- coding: utf-8 -*-
"""
回测策略库（重构版）
所有策略继承 core.BaseStrategy，消除重复的 notify_order/止损止盈代码。
新增策略只需实现 on_signal() 一个方法即可。
"""

import backtrader as bt
from backtest.base_strategy import BaseStrategy, SignalType


# ============================================================
# 策略1：双均线交叉
# ============================================================

class DoubleMAStrategy(BaseStrategy):
    """
    双均线交叉策略

    入场：短期均线金叉（向上穿越长期均线），且短期 > 长期
    出场：死叉 / 止损5% / 止盈10%

    优化后参数（2026-04-20）: short=20, long=80, 夏普0.58, 收益+22.43%
    """
    params = (
        ('short_period', 20),  # 优化后: 5 -> 20
        ('long_period', 80),   # 优化后: 20 -> 80
        ('stop_loss', 0.05),
        ('take_profit', 0.10),
        ('strategy_name', '双均线策略'),
    )

    def on_init(self):
        self.sma_short = bt.indicators.SMA(self.datas[0], period=self.p.short_period)
        self.sma_long = bt.indicators.SMA(self.datas[0], period=self.p.long_period)
        self.crossover = bt.indicators.CrossOver(self.sma_short, self.sma_long)

    def on_signal(self):
        if not self.getposition():
            # 无持仓：金叉买入
            if self.crossover > 0 and self.sma_short[0] > self.sma_long[0]:
                return SignalType.BUY
        else:
            # 有持仓：死叉平仓（止损止盈由基类自动处理）
            if self.crossover < 0:
                return SignalType.CLOSE
        return SignalType.HOLD


# ============================================================
# 策略2：RSI 超买超卖
# ============================================================

class RSIStrategy(BaseStrategy):
    """
    RSI 超买超卖策略

    入场：RSI < rsi_buy（超卖买入）
    出场：RSI > rsi_sell（超买卖出）/ 止损 / 止盈
    """
    params = (
        ('rsi_period', 14),
        ('rsi_buy', 30),
        ('rsi_sell', 70),
        ('stop_loss', 0.05),
        ('take_profit', 0.10),
        ('strategy_name', 'RSI策略'),
    )

    def on_init(self):
        self.rsi = bt.indicators.RSI(self.datas[0].close, period=self.p.rsi_period)

    def on_signal(self):
        if not self.getposition():
            if self.rsi[0] < self.p.rsi_buy:
                return SignalType.BUY
        else:
            if self.rsi[0] > self.p.rsi_sell:
                return SignalType.CLOSE
        return SignalType.HOLD


# ============================================================
# 策略3：布林带
# ============================================================

class BollingerStrategy(BaseStrategy):
    """
    布林带策略

    入场：价格触及布林下轨（下轨买入）
    出场：止损 / 止盈

    优化后参数（2026-04-20）: period=10, devfactor=2.0, 夏普0.31, 收益+26.97%
    """
    params = (
        ('period', 10),        # 优化后: 20 -> 10
        ('devfactor', 2.0),    # 保持2.0
        ('stop_loss', 0.05),
        ('take_profit', 0.10),
        ('strategy_name', '布林带策略'),
    )

    def on_init(self):
        self.boll = bt.indicators.BollingerBands(
            self.datas[0].close,
            period=self.p.period,
            devfactor=self.p.devfactor,
        )

    def on_signal(self):
        if not self.getposition():
            if self.dataclose[0] <= self.boll.lines.bot[0]:
                return SignalType.BUY
        return SignalType.HOLD


# ============================================================
# 策略4：MACD
# ============================================================

class MACDStrategy(BaseStrategy):
    """
    MACD 金叉死叉策略

    入场：MACD线金叉（MACD > Signal）
    出场：死叉 / 止损 / 止盈
    """
    params = (
        ('fast_period', 12),
        ('slow_period', 26),
        ('signal_period', 9),
        ('stop_loss', 0.05),
        ('take_profit', 0.10),
        ('strategy_name', 'MACD策略'),
    )

    def on_init(self):
        self.macd = bt.indicators.MACD(
            self.datas[0].close,
            period_me1=self.p.fast_period,
            period_me2=self.p.slow_period,
            period_signal=self.p.signal_period,
        )
        self.macd_cross = bt.indicators.CrossOver(self.macd.macd, self.macd.signal)

    def on_signal(self):
        if not self.getposition():
            if self.macd_cross > 0:
                return SignalType.BUY
        else:
            if self.macd_cross < 0:
                return SignalType.CLOSE
        return SignalType.HOLD


# ============================================================
# 策略5：多策略共振（MA + RSI + 成交量）
# ============================================================

class MultiStrategy(BaseStrategy):
    """
    多指标共振策略

    入场：收盘价>均线  AND  30<RSI<70  AND  成交量放大
    出场：止损 / 止盈
    """
    params = (
        ('ma_period', 20),
        ('rsi_period', 14),
        ('volume_threshold', 1.5),
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('strategy_name', '多策略共振'),
    )

    def on_init(self):
        self.sma = bt.indicators.SMA(self.datas[0].close, period=self.p.ma_period)
        self.rsi = bt.indicators.RSI(self.datas[0].close, period=self.p.rsi_period)
        self.vol_sma = bt.indicators.SMA(self.datas[0].volume, period=20)

    def on_signal(self):
        if not self.getposition():
            cond1 = self.dataclose[0] > self.sma[0]
            cond2 = 30 < self.rsi[0] < 70
            vol_ratio = self.datavolume[0] / self.vol_sma[0] if self.vol_sma[0] > 0 else 0
            cond3 = vol_ratio > self.p.volume_threshold
            if cond1 and cond2 and cond3:
                return SignalType.BUY
        return SignalType.HOLD


# ============================================================
# 便捷导出（兼容旧接口）
# ============================================================

__all__ = [
    'DoubleMAStrategy',
    'RSIStrategy',
    'BollingerStrategy',
    'MACDStrategy',
    'MultiStrategy',
]
