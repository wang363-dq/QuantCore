with open('D:\\QuantCore\\web\\index.html', 'r', encoding='utf-8') as f:
    c = f.read()

import re

# 找所有page div的内容
idx = c.find('<div class="content">')
end_idx = c.find('<script>')
html_body = c[idx:end_idx]
print(f'Content HTML: {len(html_body)} chars')

# 找page的ID
for m in re.finditer(r'<div class="page" id="([a-zA-Z0-9_]+)"', html_body):
    print(f'  Page found: {m.group(1)} at pos {m.start()}')

# 如果没有page，找其他结构的div
if 'class="page"' not in html_body:
    # 可能是tab-pane结构
    panes = re.findall(r'class="tab-pane" id="([a-zA-Z0-9_]+)"', html_body)
    print(f'  Tab-panes: {panes}')
    # 也可能是直接显示的内容块
    blocks = re.findall(r'<div[^>]*id="([a-zA-Z0-9_]+)"[^>]*class="[^"]*card[^"]*"', html_body)
    print(f'  Card blocks: {blocks[:10]}')
