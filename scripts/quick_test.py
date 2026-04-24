"""Test prescreen via HTTP"""
import urllib.request, json
try:
    req = urllib.request.Request('http://localhost:5000/api/prescreen')
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read().decode('utf-8'))
        print(f"OK: {len(data.get('stocks', []))} stocks")
        for s in data.get('stocks', [])[:5]:
            print(f"  {s.get('code')} {s.get('name')} {s.get('level')} +{s.get('change')}%")
except Exception as e:
    print(f"FAIL: {e}")
