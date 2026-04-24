"""Compare level strings byte by byte"""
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
    print("level string:", repr(lvl))
    print("level bytes:", lvl.encode('utf-8').hex())
    print()

# compare with hardcoded
target = '[标准共振]'
print("target string:", repr(target))
print("target bytes:", target.encode('utf-8').hex())
print("match:", lvl == target)
