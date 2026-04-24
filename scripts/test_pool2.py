"""Full pipeline: fusion → pool → open → stats"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import logging
logging.basicConfig(level=logging.WARNING)

from trading.pool import get_pool
from screening.fusion_selector import run_fusion_selector

p = get_pool()

# 1. fusion
results = run_fusion_selector(max_stocks=50)
print(f"Fusion: {len(results)} stocks")
for s in results:
    lvl = s.get("level", "?")
    print(f"  {lvl} {s.get('code')} {s.get('name')} +{s.get('change')}%")

# 2. into pool
n = p.add_round(results)
print(f"\nPool: {n} candidates")

# 3. get B+ candidates
candidates = p.get_latest_candidates(min_level="B")
print(f"Candidates (B+): {len(candidates)}")
for s in candidates:
    print(f"  {s.get('level')} {s.get('code')} {s.get('name')}")

# 4. open positions
for s in candidates:
    ok, msg = p.try_open(s["code"], s["name"], s["price"])
    print(f"  Open {s['code']}: {msg}")

# 5. stats
positions = p.get_positions()
print(f"\nOpen positions: {len(positions)}")
for code, pos in positions.items():
    print(f"  {code} {pos['name']} {pos['qty']}@{pos['avg_cost']} PnL={pos['pnl']}")

print(f"Capital: {p.data['current_capital']}")
print(f"Total PnL: {p.data['total_pnl']}")

# 6. test close
for code in list(positions.keys()):
    ok, msg = p.try_close(code, positions[code]['avg_cost'] * 1.05)
    print(f"  Close {code}: {msg}")

print(f"\nFinal capital: {p.data['current_capital']}")
print(f"Total closed: {len(p.get_closed())}")
print(f"Total PnL: {p.data['total_pnl']}")
