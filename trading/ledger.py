# trading/ledger.py — 模拟盘台账

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_DIR


class PaperLedger:
    """模拟盘台账：开仓/平仓/持仓/记录"""

    def __init__(self):
        self.file = os.path.join(DATA_DIR, 'ledger.json')
        self.data = self._load()

    def _load(self):
        if os.path.exists(self.file):
            with open(self.file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {'orders': [], 'balance': 1000000, 'total_pnl': 0}

    def _save(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def open_order(self, code, name, direction, price, quantity, strategy='手动'):
        """开仓"""
        order = {
            'id': f"{code}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'code': code,
            'name': name,
            'direction': direction,  # 'long' | 'short'
            'open_price': price,
            'quantity': quantity,
            'open_time': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'strategy': strategy,
            'status': 'open',
            'close_price': None,
            'close_time': None,
            'pnl': 0,
            'pnl_pct': 0,
        }
        self.data['orders'].append(order)
        self._save()
        return order

    def close_order(self, order_id, close_price):
        """平仓"""
        for order in self.data['orders']:
            if order['id'] == order_id and order['status'] == 'open':
                order['status'] = 'closed'
                order['close_price'] = close_price
                order['close_time'] = datetime.now().strftime('%Y-%m-%d %H:%M')
                if order['direction'] == 'long':
                    order['pnl'] = round((close_price - order['open_price']) * order['quantity'], 2)
                else:
                    order['pnl'] = round((order['open_price'] - close_price) * order['quantity'], 2)
                order['pnl_pct'] = round(order['pnl'] / (order['open_price'] * order['quantity']) * 100, 2)
                self.data['total_pnl'] = round(self.data['total_pnl'] + order['pnl'], 2)
                self._save()
                return order
        return None

    def get_open_orders(self):
        return [o for o in self.data['orders'] if o['status'] == 'open']

    def get_closed_orders(self):
        return [o for o in self.data['orders'] if o['status'] == 'closed']

    def get_stats(self):
        """交易统计"""
        closed = self.get_closed_orders()
        open_ords = self.get_open_orders()
        wins = sum(1 for o in closed if o['pnl'] > 0)
        losses = sum(1 for o in closed if o['pnl'] <= 0)
        total_orders = len(self.data['orders'])

        return {
            'total_orders': total_orders,
            'open_orders': len(open_ords),
            'closed_orders': len(closed),
            'wins': wins,
            'losses': losses,
            'win_rate': round(wins / max(wins + losses, 1) * 100, 1),
            'total_pnl': round(self.data['total_pnl'], 2),
            'balance': self.data['balance'],
        }


_ledger = None
def get_ledger():
    global _ledger
    if _ledger is None:
        _ledger = PaperLedger()
    return _ledger
