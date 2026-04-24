"""Find actual level strings from fusion_selector source"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

from screening.fusion_selector import run_fusion_selector
results = run_fusion_selector(max_stocks=50)

for s in results:
    lvl = s.get("level", "?")
    print("level:", repr(lvl))
