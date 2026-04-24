import urllib.request, json
try:
    req = urllib.request.Request('http://localhost:5000/api/prescreen')
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode('utf-8'))
        print(f'Stocks: {data["count"]}')
        print(f'Auto opened: {len(data.get("auto_opened", []))}')
        for s in data.get('auto_opened', []):
            print(f'  + {s["name"]}({s["code"]}) @ {s["price"]}')
        for f in data.get('auto_failed', []):
            print(f'  x {f["name"]}({f["code"]}) : {f["reason"]}')
except Exception as e:
    import traceback
    traceback.print_exc()
