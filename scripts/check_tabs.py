with open('D:\\QuantCore\\web\\index.html', 'r', encoding='utf-8') as f:
    c = f.read()
import re
tabs = re.findall(r'data-tab="(\w+)"', c)
print('Tabs:', tabs)
panes = re.findall(r'<div class="tab-pane" id="(\w+)"', c)
print('Panes:', panes)
print('File size:', len(c))
# Show first 2000 chars to understand structure
print('---HEAD---')
print(c[:2000])
