# coding: utf-8
"""Test full pipeline: prescreen → pool → deepscreen"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import logging
logging.basicConfig(level=logging.WARNING)

from screening.fusion_selector import run_fusion_selector
from trading.pool import get_pool
from screening.ai_analysis import get_ai

# 1. Run fusion
print("=== Step 1: fusion_selector ===")
results = run_fusion_selector(max_stocks=50)
print(f"{len(results)} stocks")

# 2. Into pool
print("\n=== Step 2: into pool ===")
sp = get_pool()
n = sp.add_round(results)
print(f"Pool now has {n} candidates (excluding held)")

# 3. Pool status
print("\n=== Step 3: pool status ===")
summary = sp.screen_summary()
print(summary)

# 4. Deep screen (AI enhanced)
print("\n=== Step 4: deep screen (top 5 AI) ===")
candidates = sp.get_latest_candidates(min_level='B')
print(f"{len(candidates)} candidates with level B+")

ai = get_ai()
for r in candidates[:5]:
    tech_data = {
        'ma5': r.get('ma5', 0), 'ma20': r.get('ma20', 0),
        'rsi': r.get('rsi', 50), 'volume_ratio': r.get('volume_ratio', 1),
        'high_3d': r.get('high_3d', r.get('price', 0)),
    }
    result = ai.analyze_stock(r['code'], r['name'], r.get('price', 0), r.get('change', 0), tech_data)
    print(f"\n  {r['name']}({r['code']}) +{r['change']}% score={r.get('total_score',0)}")
    print(f"  AI: {result[:200] if result else 'FAIL'}...")
