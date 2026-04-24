import subprocess, os
env = os.environ.copy()
env['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
env['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
env['AUTO_PAPER_LEDGER'] = 'false'
r = subprocess.run(['python3', 'D:\\QuantCore\\scripts\\debug_prescreen.py'], capture_output=True, text=True, timeout=120, env=env)
print(r.stdout)
if r.stderr:
    print("STDERR:", r.stderr[-1000:])
