# coding: utf-8
"""Debug fusion_selector output types"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import logging
logging.basicConfig(level=logging.WARNING)

from screening.fusion_selector import run_fusion_selector
results = run_fusion_selector(max_stocks=50)
if results:
    r = results[0]
    for k, v in r.items():
        print(f'{k}: {type(v).__name__} = {repr(v)[:80]}')
else:
    print('No results')
