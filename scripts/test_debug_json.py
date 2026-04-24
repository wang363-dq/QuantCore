"""Direct debug of get_latest_candidates"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import json
with open(r'D:\QuantCore\data\pool.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print("Pool data keys:", list(data.keys()))
print("Rounds:", len(data.get('rounds', [])))
if data['rounds']:
    latest = data['rounds'][-1]
    print("Latest round time:", latest['time'])
    print("Stocks:", len(latest['stocks']))
    for s in latest['stocks']:
        lvl = s.get('level', '?')
        print("  code={} level={!r} price={}".format(s['code'], lvl, s.get('price')))

    # Test ranks lookup
    ranks = {'[强力共振]': 3, '[标准共振]': 2, '[关注观察]': 1}
    for s in latest['stocks']:
        lvl = s.get('level', '')
        r = ranks.get(lvl, -99)
        print("  ranks.get({!r}) = {}".format(lvl, r))
