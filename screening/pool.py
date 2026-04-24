# screening/pool.py — 持仓池管理 + 完整统计
# 记录每只入选股票/期货的来源策略、开平价格、盈亏、胜率

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_DIR


class PositionPool:
    """持仓池管理"""

    def __init__(self):
        self.file = os.path.join(DATA_DIR, 'positions.json')
        self.positions = self._load()

    def _load(self):
        if os.path.exists(self.file):
            with open(self.file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            'stocks': [],    # 股票持仓
            'futures': [],   # 期货持仓
            'history': [],   # 历史已平仓
            'stats': {       # 统计汇总
                'total_trades': 0,
                'win_trades': 0,
                'loss_trades': 0,
                'total_pnl': 0,
                'max_drawdown': 0,
            }
        }

    def _save(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, 'w', encoding='utf-8') as f:
            json.dump(self.positions, f, ensure_ascii=False, indent=2)

    def add_position(self, asset_type, code, name, entry_price, quantity, strategy_source, note=''):
        """添加持仓
        asset_type: 'stock' | 'futures'
        strategy_source: '资金流' | '板块热度' | '技术形态' | 'AI分析' | '套利信号'
        """
        pos = {
            'id': f"{code}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'code': code,
            'name': name,
            'type': asset_type,
            'entry_date': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'entry_price': entry_price,
            'quantity': quantity,
            'current_price': entry_price,
            'stop_loss': round(entry_price * 0.95, 2),
            'take_profit': round(entry_price * 1.10, 2),
            'strategy_source': strategy_source,
            'note': note,
            'status': 'holding',  # holding | closed
            'pnl': 0,
            'pnl_pct': 0,
        }
        target = self.positions['futures'] if asset_type == 'futures' else self.positions['stocks']
        target.append(pos)
        self.positions['stats']['total_trades'] += 1
        self._save()
        return pos

    def update_price(self, pos_id, current_price):
        """更新持仓现价, 计算浮动盈亏"""
        for group in [self.positions['stocks'], self.positions['futures']]:
            for pos in group:
                if pos['id'] == pos_id and pos['status'] == 'holding':
                    pos['current_price'] = current_price
                    entry = pos['entry_price']
                    pos['pnl'] = round((current_price - entry) * pos['quantity'], 2)
                    pos['pnl_pct'] = round((current_price / entry - 1) * 100, 2)
                    self._save()
                    return pos
        return None

    def close_position(self, pos_id, exit_price):
        """平仓"""
        for group in [self.positions['stocks'], self.positions['futures']]:
            for pos in group:
                if pos['id'] == pos_id and pos['status'] == 'holding':
                    pos['status'] = 'closed'
                    pos['exit_date'] = datetime.now().strftime('%Y-%m-%d %H:%M')
                    pos['exit_price'] = exit_price
                    entry = pos['entry_price']
                    pnl = round((exit_price - entry) * pos['quantity'], 2)
                    pnl_pct = round((exit_price / entry - 1) * 100, 2)
                    pos['pnl'] = pnl
                    pos['pnl_pct'] = pnl_pct

                    # 更新统计
                    stats = self.positions['stats']
                    if pnl > 0:
                        stats['win_trades'] += 1
                    else:
                        stats['loss_trades'] += 1
                    stats['total_pnl'] = round(stats['total_pnl'] + pnl, 2)

                    # 移到历史
                    self.positions['history'].append(pos.copy())
                    self._save()
                    return pos
        return None

    def get_holdings(self, asset_type=None):
        """获取当前持仓"""
        holdings = []
        if asset_type in [None, 'stock']:
            holdings.extend(
                [p for p in self.positions['stocks'] if p['status'] == 'holding']
            )
        if asset_type in [None, 'futures']:
            holdings.extend(
                [p for p in self.positions['futures'] if p['status'] == 'holding']
            )
        return holdings

    def get_statistics(self):
        """获取完整统计"""
        stats = self.positions['stats']
        holdings = self.get_holdings()

        total_pnl = sum(p['pnl'] for p in holdings)
        total_invested = sum(p['entry_price'] * p['quantity'] for p in holdings)

        result = {
            'total_trades': stats['total_trades'],
            'win_trades': stats['win_trades'],
            'loss_trades': stats['loss_trades'],
            'win_rate': round(
                stats['win_trades'] / max(stats['win_trades'] + stats['loss_trades'], 1) * 100, 1
            ),
            'total_pnl': round(stats['total_pnl'] + total_pnl, 2),
            'holding_pnl': round(total_pnl, 2),
            'holding_count': len(holdings),
            'invested': round(total_invested, 2),
            'strategy_breakdown': self._strategy_breakdown(),
        }
        return result

    def _strategy_breakdown(self):
        """各策略贡献度"""
        breakdown = {}
        all_trades = self.positions['stocks'] + self.positions['futures'] + self.positions['history']
        for t in all_trades:
            src = t.get('strategy_source', '未知')
            if src not in breakdown:
                breakdown[src] = {'count': 0, 'pnl': 0, 'wins': 0}
            breakdown[src]['count'] += 1
            breakdown[src]['pnl'] += t.get('pnl', 0)
            if t.get('pnl', 0) > 0:
                breakdown[src]['wins'] += 1
        for src, data in breakdown.items():
            data['win_rate'] = round(
                data['wins'] / max(data['count'], 1) * 100, 1
            ) if data['count'] > 0 else 0
        return breakdown


_pool = None
def get_pool():
    global _pool
    if _pool is None:
        _pool = PositionPool()
    return _pool
