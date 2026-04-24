import re

with open('D:\\QuantCore\\web\\index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# 找所有内容区div
idx = c.find('class="content"')
idx1 = c.find('<div', idx)
idx2 = c.find('<script>')
body = c[idx1:idx2]

print(f'Pages: page-dashboard, page-screening, page-positions, page-futures, page-stats')
print(f'HTML body zone: {len(body)} chars')

# 看看screening页面的内容长度
for pid in ['page-screening', 'page-positions', 'page-futures', 'page-stats', 'page-dashboard']:
    sidx = body.find(pid + '"')
    if sidx > 0:
        # 找到这个page div的结束
        closetag = body.find('</div>', sidx)
        # 找下一个page id
        nextpid = body.find('page-', sidx+len(pid))
        if nextpid > 0:
            closetag = body.rfind('</div>', sidx, nextpid)
        if closetag > 0:
            plen = closetag - sidx
            lines = body[sidx:closetag].count('\n')
            print(f'  {pid}: ~{plen} chars, {lines} lines')

# 找JS中所有和回测、策略相关的东西
js_start = c.find('<script>')
js = c[js_start:]
bt_funcs = []
for kw in ['backtest', 'strategy', 'optimize', '回测', '策略', '优化']:
    idx = 0
    while True:
        idx = js.find(kw, idx)
        if idx < 0: break
        start = max(0, idx-50)
        end = min(len(js), idx+100)
        bt_funcs.append(js[start:end])
        idx += 1

if bt_funcs:
    print(f'\nBacktest/strategy related in JS ({len(bt_funcs)} refs):')
    for ref in bt_funcs[:10]:
        print(f'  ...{ref}...')
else:
    print('\nNo backtest/strategy references in JS')
