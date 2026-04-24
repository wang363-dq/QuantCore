import subprocess, os, time, socket

# Kill old flask
s = subprocess.run(['taskkill', '/F', '/FI', 'PID gt 0'], capture_output=True, text=True, timeout=5)
# Find port 5000
try:
    result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, timeout=5)
    for line in result.stdout.splitlines():
        if '5000' in line and 'LISTENING' in line:
            pid = line.strip().split()[-1]
            subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True, timeout=3)
            print(f'Killed PID {pid}')
            time.sleep(2)
except Exception as e:
    print(f'Kill issue: {e}')

# Start new server in background
SERVER = os.path.join('D:\\QuantCore', 'scripts', 'start_minimal.py')
proc = subprocess.Popen(
    ['python3', SERVER],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
)
time.sleep(6)

# Verify
result = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, timeout=5)
for line in result.stdout.splitlines():
    if '5000' in line and 'LISTENING' in line:
        pid = line.strip().split()[-1]
        print(f'Server running on port 5000, PID {pid}')
        break
else:
    print('Server NOT running!')
