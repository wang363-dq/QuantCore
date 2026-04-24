"""Test server startup"""
import sys, os, traceback
sys.path.insert(0, r'D:\QuantCore')
os.environ['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
os.environ['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
os.environ['AUTO_PAPER_LEDGER'] = 'false'

try:
    from server import app
    print("server.py loaded OK")
    print("Routes:")
    for r in sorted(app.url_map.iter_rules(), key=lambda x: x.rule):
        if not r.rule.startswith('/static'):
            print(f"  {r.rule}")
    print("\nStarting server test...")
    import time
    import threading
    def run():
        app.run(host='0.0.0.0', port=5000, debug=False)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    time.sleep(3)
    import urllib.request
    r = urllib.request.urlopen('http://localhost:5000/api/pool/status', timeout=10)
    print(f"Pool status: {r.read().decode('utf-8')[:200]}")
except Exception as e:
    traceback.print_exc()
