# trading/pool.py — 选股池 + 精筛队列 + 模拟执行管道

import json, os, sys
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_DIR

POOL_FILE = os.path.join(DATA_DIR, 'pool.json')
INITIAL_CAPITAL = 500000  # 起始50万
POSITION_VALUE_PCT = 0.15  # 单笔开仓占总资金15%（约7.5万，够1手多数股票）


def _clean_numpy(obj):
    """递归清洗 numpy 类型为 JSON 可序列化的 Python 原生类型"""
    import numpy as np
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _clean_numpy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_numpy(v) for v in obj]
    return obj


class SelectionPool:
    """
    选股池：每轮fusion_selector的结果入库
    → 精筛时取最新候选加工
    → 精筛通过的可手动/自动发单给ledger
    """

    def __init__(self):
        self.data = self._load()

    def _load(self):
        if os.path.exists(POOL_FILE):
            with open(POOL_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            'rounds': [],
            'current_capital': INITIAL_CAPITAL,
            'positions': {},
            'total_pnl': 0,
        }

    def _save(self):
        os.makedirs(os.path.dirname(POOL_FILE), exist_ok=True)
        cleaned = _clean_numpy(self.data)
        with open(POOL_FILE, 'w', encoding='utf-8') as f:
            json.dump(cleaned, f, ensure_ascii=False, indent=2)

    def add_round(self, stocks):
        """录入一轮初筛结果，排除已持仓的"""
        now = datetime.now().strftime('%Y-%m-%d %H:%M')
        held = set(self.data['positions'].keys())
        entry = {
            'time': now,
            'stocks': [s for s in stocks if s.get('code') not in held],
        }
        self.data['rounds'].append(entry)
        if len(self.data['rounds']) > 10:
            self.data['rounds'] = self.data['rounds'][-10:]
        self._save()
        return len(entry['stocks'])

    LEVEL_RANKS = {
        # fusion_selector 实际 level 值（含星星评级）
        '[强力共振★★★]': 4, '[强力共振★★☆]': 3,
        '[标准共振★★★]': 3, '[标准共振★★☆]': 2, '[标准共振★☆☆]': 2,
        '[关注观察★☆☆]': 1, '[关注观察☆☆☆]': 1,
    }
    # 按前缀匹配降级
    LEVEL_PREFIX_RANKS = {'[强力共振]': 3, '[标准共振]': 2, '[关注观察]': 1}

    def _level_rank(self, level_str):
        """获取级别数值"""
        # 精确匹配
        rank = self.LEVEL_RANKS.get(level_str)
        if rank:
            return rank
        # 前缀匹配（兼容星星变化）
        for prefix, r in self.LEVEL_PREFIX_RANKS.items():
            if level_str.startswith(prefix):
                return r
        return 0

    def get_latest_candidates(self, min_level='B'):
        """取最新一轮中 >= 指定级别的候选
        min_level: 'A'=强力共振(3), 'B'=标准共振(2), 'C'=关注(1)
                 或中文 '[强力共振]'、'[标准共振]'、'[关注观察]'
        """
        letter_map = {'A': 3, 'B': 2, 'C': 1}
        prefix_map = {'[强力共振]': 3, '[标准共振]': 2, '[关注观察]': 1}
        threshold = letter_map.get(min_level, prefix_map.get(min_level, 2))

        if not self.data['rounds']:
            return []
        latest = self.data['rounds'][-1]
        return [s for s in latest['stocks'] if self._level_rank(s.get('level', '')) >= threshold]

    def screen_summary(self):
        """当前候选汇总"""
        if not self.data['rounds']:
            return '选股池为空'
        latest = self.data['rounds'][-1]
        lines = [f"最新一轮: {latest['time']}，{len(latest['stocks'])}只"]
        for s in latest['stocks'][:10]:
            lines.append(f"  {s.get('level','C')} {s.get('name','')}({s.get('code','')}) +{s.get('change',0)}% 评分{s.get('total_score',0)}")
        if len(latest['stocks']) > 10:
            lines.append(f"  ... 还有{len(latest['stocks'])-10}只")
        if self.data['positions']:
            lines.append(f"\n持仓: {len(self.data['positions'])}只")
            pnl = sum(p.get('pnl', 0) for p in self.data['positions'].values())
            lines.append(f"浮动盈亏: {pnl:+.2f}")
        lines.append(f"当前资金: {self.data['current_capital']:.0f}")
        return '\n'.join(lines)

    def try_open(self, code, name, price, strategy='三重共振'):
        """
        尝试开仓1手（100股）。
        返回 (success, reason)
        """
        if code in self.data['positions']:
            return False, '已持仓'

        cost = round(price * 100, 2)
        max_cost = self.data['current_capital'] * POSITION_VALUE_PCT
        if cost > max_cost and cost > self.data['current_capital']:
            return False, f'资金不足 (需{cost:.0f}, 可用{self.data["current_capital"]:.0f})'

        actual_cost = cost * 1.001
        if actual_cost > self.data['current_capital']:
            return False, f'资金不足含手续费 (需{actual_cost:.0f}, 可用{self.data["current_capital"]:.0f})'

        self.data['positions'][code] = {
            'name': name,
            'status': 'open',
            'qty': 100,
            'avg_cost': price,
            'cost_total': round(actual_cost, 2),
            'open_time': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'strategy': strategy,
            'pnl': 0,
            'last_price': price,
            'high_water': price,
        }
        self.data['current_capital'] = round(self.data['current_capital'] - actual_cost, 2)
        self._save()
        return True, f'开仓{code} 100股@{price:.2f} 占用{actual_cost:.2f}'

    def update_position(self, code, current_price):
        """更新持仓市值/PnL（盘中cron调用）"""
        if code not in self.data['positions']:
            return
        pos = self.data['positions'][code]
        if pos['status'] != 'open':
            return
        cost_total = pos['cost_total']
        market_value = round(current_price * pos['qty'], 2)
        pnl = round(market_value - cost_total, 2)
        pos['pnl'] = pnl
        pos['last_price'] = current_price
        if current_price > pos['high_water']:
            pos['high_water'] = current_price
        pos['pnl_pct'] = round(pnl / cost_total * 100, 2)
        self._save()

    def try_close(self, code, current_price):
        """平仓持仓"""
        if code not in self.data['positions']:
            return False, '无此持仓'
        pos = self.data['positions'][code]
        if pos['status'] != 'open':
            return False, '已平仓'

        market_value = round(current_price * pos['qty'], 2)
        cost_total = pos['cost_total']
        pnl = round(market_value - cost_total, 2)
        pos['pnl'] = pnl
        pos['close_price'] = current_price
        pos['close_time'] = datetime.now().strftime('%Y-%m-%d %H:%M')
        pos['status'] = 'closed'

        self.data['current_capital'] = round(self.data['current_capital'] + market_value - 0.001 * market_value, 2)
        self.data['total_pnl'] = round(self.data['total_pnl'] + pnl, 2)
        self._save()
        return True, f'平仓{code} {pos["qty"]}股@{current_price:.2f} PnL{pnl:+.2f}'

    def get_positions(self):
        """当前持仓"""
        return {k: v for k, v in self.data['positions'].items() if v['status'] == 'open'}

    def get_closed(self):
        """已平仓"""
        return {k: v for k, v in self.data['positions'].items() if v['status'] == 'closed'}


_pool = None
def get_pool():
    global _pool
    if _pool is None:
        _pool = SelectionPool()
    return _pool
