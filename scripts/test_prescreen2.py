import subprocess, os, time
env = os.environ.copy()
env['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
env['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
env['AUTO_PAPER_LEDGER'] = 'false'

# Kill old
subprocess.run(['taskkill', '/F', '/FI', 'PID gt 0'], capture_output=True)
time.sleep(1)

import urllib.request
with urllib.request.urlopen('http://localhost:5000/api/prescreen', timeout=90) as r:
    data = r.read()
    print(f"Status: {r.status}")
    print(f"Data: {len(data)} bytes")
    print(data.decode('utf-8')[:300])
