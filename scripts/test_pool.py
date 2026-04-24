"""Test pool: fusion → pool → open positions"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import logging
logging.basicConfig(level=logging.WARNING)

from trading.pool import get_pool
from screening.fusion_selector import run_fusion_selector

# Reset pool
p = get_pool()
p.data = {'rounds': [], 'current_capital': 500000, 'positions': {}, 'total_pnl': 0}

results = run_fusion_selector(max_stocks=50)
print("Fusion results:", len(results))
for s in results:
    print(" ", s.get("level"), s.get("name"), s.get("code"), "+{}%".format(s.get("change")))

p.add_round(results)

candidates = p.get_latest_candidates(min_level="B")
print("\nCandidates (min=B):", len(candidates))
for s in candidates:
    print(" ", s.get("level"), s.get("name"), s.get("code"))

for s in candidates:
    ok, msg = p.try_open(s["code"], s["name"], s["price"])
    print("  Open {}: {}".format(s["code"], msg))

print("\nPositions:", len(p.get_positions()))
print("Capital:", p.data["current_capital"])
