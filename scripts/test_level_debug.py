"""Debug level format"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'
import logging
logging.basicConfig(level=logging.WARNING)

from trading.pool import get_pool
from screening.fusion_selector import run_fusion_selector

p = get_pool()
p.data = {'rounds': [], 'current_capital': 500000, 'positions': {}, 'total_pnl': 0}

results = run_fusion_selector(max_stocks=50)
for s in results:
    lvl = s.get("level", "?")
    print("level value:", repr(lvl))
    print("level type:", type(lvl).__name__)
    # test ranks lookup
    ranks = {'[强力共振]': 3, '[标准共振]': 2, '[关注观察]': 1}
    print("  ranks match:", ranks.get(lvl, -1))
    print()
