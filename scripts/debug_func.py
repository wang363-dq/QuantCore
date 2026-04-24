with open('D:\\QuantCore\\server.py', 'r', encoding='utf-8') as f:
    content = f.read()
# 找到api_prescreen
idx = content.find('def api_prescreen')
lines = content[idx:idx+600].split('\n')
for i, l in enumerate(lines[:15]):
    print(f'{i}: |{l}|')
