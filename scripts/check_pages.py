with open('D:\\QuantCore\\web\\index.html', 'r', encoding='utf-8') as f:
    c = f.read()

import re

pages = re.findall(r'class="page" id="([a-z]+)"', c)
print('Pages:', pages)

funcs = re.findall(r'function ([a-z_0-9A-Z]+)', c)
print('Functions:', funcs[:30])

# 看页面内容和JS之间的分割
idx = c.find('<script>')
if idx > 0:
    print(f'\nHTML body: {idx} chars')
    print(f'JS section: {len(c)-idx} chars')
    
# 看JS代码概览
js_start = c.find('<script>')
js_end = c.rfind('</script>')
if js_start > 0 and js_end > 0:
    js = c[js_start+8:js_end]
    print(f'\nFull JS ({len(js)} chars)')
    # 找所有api调用
    apis = re.findall(r'/api/[a-z_/]+', js)
    print('API calls:', sorted(set(apis)))
