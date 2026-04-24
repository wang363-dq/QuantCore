"""Minimal pool test"""
import sys, os, json
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'

# Create a clean pool with manually crafted data
test_data = {
    'rounds': [{
        'time': 'test',
        'stocks': [
            {'code': '000001', 'name': '平安', 'level': '[标准共振]', 'change': 3.5, 'price': 10, 'total_score': 150},
            {'code': '000002', 'name': '万科', 'level': '[关注观察]', 'change': 2.1, 'price': 8, 'total_score': 80},
        ]
    }],
    'current_capital': 500000,
    'positions': {},
    'total_pnl': 0,
}

os.makedirs(r'D:\QuantCore\data', exist_ok=True)
with open(r'D:\QuantCore\data\pool.json', 'w', encoding='utf-8') as f:
    json.dump(test_data, f, ensure_ascii=False)

# reload
from trading.pool import get_pool
p = get_pool()
print("Rounds:", len(p.data['rounds']))
c = p.get_latest_candidates(min_level='B')
print("Candidates (B):", len(c))
for s in c:
    print(" ", s['code'], s['level'])

# try direct rank lookup
from trading.pool import SelectionPool
sp = SelectionPool()
print("\nDirect test:")
ranks = {'[强力共振]': 3, '[标准共振]': 2, '[关注观察]': 1}
for s in sp.data['rounds'][0]['stocks']:
    lvl = s.get('level', '')
    r = ranks.get(lvl, 0)
    print(f"  level={repr(lvl)} rank={r}")
