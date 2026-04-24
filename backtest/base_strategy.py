#!/usr/bin/env python3
"""
BaseStrategy — 回测策略基类
封装止损止盈、信号类型、notify_order、仓位管理
所有回测策略继承此类，只需实现 on_signal()
"""

import backtrader as bt
from enum import Enum


class SignalType(Enum):
    HOLD = 0
    BUY = 1
    SELL = 2
    CLOSE = 3


class BaseStrategy(bt.Strategy):
    """回测策略基类

    子类只需：
    1. 定义 params
    2. 实现 on_init() 初始化指标
    3. 实现 on_signal() 返回 SignalType
    """

    params = (
        ('stop_loss', 0.05),
        ('take_profit', 0.10),
        ('strategy_name', 'BaseStrategy'),
    )

    def __init__(self):
        self.entry_price = None
        self.order = None
        self.trade_count = 0
        # 记录每次开仓的bar索引，用于止损止盈
        self.bar_executed = 0
        self.on_init()

    def on_init(self):
        """子类重写：初始化指标"""
        pass

    def on_signal(self):
        """子类重写：返回 SignalType"""
        return SignalType.HOLD

    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        print(f'{dt.isoformat()} [{self.p.strategy_name}] {txt}')

    def notify_order(self, order):
        if order.status in (order.Submitted, order.Accepted):
            return
        if order.status in (order.Completed,):
            if order.isbuy():
                self.entry_price = order.executed.price
                self.bar_executed = len(self)
                self.trade_count += 1
            else:
                self.entry_price = None
        self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            pnl = trade.pnlcomm
            if pnl > 0:
                pass  # 可以在这里记录盈利

    def next(self):
        """每个bar调用"""
        if self.order:
            return

        signal = self.on_signal()

        pos = self.getposition()
        if pos.size == 0:
            if signal == SignalType.BUY:
                size = int(self.broker.getcash() * 0.95 / self.dataclose[0])
                size = (size // 100) * 100
                if size >= 100:
                    self.order = self.buy(size=size)
            elif signal == SignalType.SELL:
                self.order = self.sell(size=100)
        else:
            # 止损止盈
            if self.entry_price:
                pnl_pct = (self.dataclose[0] - self.entry_price) / self.entry_price
                if pnl_pct <= -self.p.stop_loss:
                    self.order = self.close()
                    return
                if pnl_pct >= self.p.take_profit:
                    self.order = self.close()
                    return
            # 信号平仓
            if signal in (SignalType.CLOSE, SignalType.SELL):
                self.order = self.close()

    @property
    def dataclose(self):
        return self.datas[0].close

    @property
    def datavolume(self):
        return self.datas[0].volume
