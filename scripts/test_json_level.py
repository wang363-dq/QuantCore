"""Check actual level from pool.json"""
import json
with open(r'D:\QuantCore\data\pool.json', 'r', encoding='utf-8') as f:
    raw = f.read()

# find the level field
import re
matches = re.findall(r'"level"\s*:\s*([^,}]+)', raw)
for m in matches:
    print("level in json:", m.strip())

# also check as unicode escapes
lines = raw.split('\n')
for i, l in enumerate(lines):
    if 'level' in l:
        print("line {}: {}".format(i, l.strip()))
