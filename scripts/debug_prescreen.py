"""Debug prescreen 500"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['AUTO_PAPER_LEDGER'] = 'false'
os.environ['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
os.environ['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'

import traceback
try:
    from server import app
    with app.test_client() as c:
        r = c.get('/api/prescreen')
        print(f"Status: {r.status_code}")
        print(f"Data (first 500): {r.data.decode('utf-8', errors='replace')[:500]}")
except Exception as e:
    traceback.print_exc()
