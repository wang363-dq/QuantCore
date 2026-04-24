"""Test prescreen and see raw response"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
os.environ['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
os.environ['AUTO_PAPER_LEDGER'] = 'false'

import urllib.request
import json

try:
    req = urllib.request.Request('http://localhost:5000/api/prescreen')
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read().decode('utf-8')
        print(f"Status: {r.status}")
        print(f"Content-Type: {r.headers.get('Content-Type')}")
        print(f"Data length: {len(data)}")
        if data.startswith('{'):
            j = json.loads(data)
            stocks = j.get('stocks', [])
            print(f"Stocks: {len(stocks)}")
            for s in stocks[:3]:
                print(f"  {s.get('code')} {s.get('name')} {s.get('level')} +{s.get('change')}%")
        else:
            print(f"First 500 chars:\n{data[:500]}")
except Exception as e:
    print(f"Error: {e}")
