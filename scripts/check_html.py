import re

with open('D:\\QuantCore\\web\\index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# 找所有内容区div
idx = c.find('class="content"')
idx1 = c.find('<div', idx)
idx2 = c.find('<script>')
body = c[idx1:idx2]

# 找各种container
for m in re.finditer(r'(?:class|id)="([^"]+)"', body):
    attr = m.group(1)
    if any(k in attr for k in ['page', 'pane', 'tab', 'card', 'container']):
        print(f'  attr: {attr}')
        
print(f'\nHTML body zone: {len(body)} chars')
print('First 2000 chars of body:')
print(body[:2000])
