import subprocess, os
env = os.environ.copy()
env['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
env['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
env['AUTO_PAPER_LEDGER'] = 'false'
r = subprocess.run(['python3', r'D:\QuantCore\scripts\test_pipeline.py'], capture_output=True, text=True, timeout=120, env=env)
if r.stderr:
    print('=== STDERR ===')
    print(r.stderr[-1500:])
print('=== STDOUT ===')
print(r.stdout[-3000:] if len(r.stdout) > 3000 else r.stdout)
