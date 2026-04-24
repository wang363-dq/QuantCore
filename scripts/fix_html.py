# coding: utf-8
import os

path = r'D:\QuantCore\web\index.html'

# Read existing content
with open(path, 'rb') as f:
    content = f.read()

# Strip any partial last line
idx = content.rfind(b"display =")
if idx >= 0:
    content = content[:idx + len(b"display =")]

# Append the rest
rest = """ 'none';
  Plotly.purge('klineChart');
}

// 自动加载仪表盘
switchTab('dashboard');
</script>
</body>
</html>
"""

with open(path, 'wb') as f:
    f.write(content + rest.encode('utf-8'))

print(f'Done! File now {os.path.getsize(path)} bytes')
