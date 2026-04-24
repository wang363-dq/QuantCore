"""Minimal Flask server to test"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
os.environ['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
os.environ['AUTO_PAPER_LEDGER'] = 'false'
import json, traceback

# Ensure pool.json
os.makedirs(r'D:\QuantCore\data', exist_ok=True)
pool_path = r'D:\QuantCore\data\pool.json'
if not os.path.exists(pool_path):
    with open(pool_path, 'w', encoding='utf-8') as f:
        json.dump({'rounds': [], 'current_capital': 500000, 'positions': {}, 'total_pnl': 0}, f)

try:
    from server import app
    print("import OK")
    import flask
    print("flask:", flask.__version__)
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
except SystemExit:
    pass
except Exception as e:
    traceback.print_exc()
