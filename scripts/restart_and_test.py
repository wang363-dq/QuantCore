import subprocess, os, time
env = os.environ.copy()
env['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
env['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'

# Kill old
subprocess.run(['taskkill', '/F', '/FI', 'PID gt 0'], capture_output=True)
time.sleep(2)

# Start server
p = subprocess.Popen(['python3', r'D:\QuantCore\scripts\start_quiet.py'], env=env, cwd=r'D:\QuantCore')
time.sleep(6)

# Test prescreen
import urllib.request
try:
    req = urllib.request.Request('http://localhost:5000/api/prescreen')
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read().decode('utf-8')
        print(f"Status: {r.status}")
        if data.startswith('{'):
            import json
            j = json.loads(data)
            print(f"Stocks: {len(j.get('stocks', []))}")
            for s in j.get('stocks', [])[:3]:
                print(f"  {s.get('code')} {s.get('name')} {s.get('level')}")
        else:
            print(f"First 200: {data[:200]}")
except Exception as e:
    print(f"Error: {e}")
