#!/usr/bin/env python3
"""搬回旧系统的回测引擎+策略到QuantCore"""

import os, shutil

backup = r'C:\QuantSystem_Backup_20260423_1538\scripts'
target = r'D:\QuantCore'

files = {
    'backtest_engine.py': 'backtest/engine.py',
    'run_optimize.py': 'backtest/optimize.py',
    'strategies.py': 'backtest/strategies.py',
}

for src_name, dst_rel in files.items():
    src = os.path.join(backup, src_name)
    dst = os.path.join(target, dst_rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(src):
        with open(src, 'r', encoding='utf-8') as f:
            content = f.read()
        # 路径替换
        content = content.replace(r'E:\QuantSystem\data\quant.db', r'D:\QuantCore\data\quant.db')
        content = content.replace(r'E:\QuantSystem\backtest_results', r'D:\QuantCore\backtest_results')
        content = content.replace('from data_fetcher import', 'from backtest.quantcore_fetcher import')
        content = content.replace('from strategies import', 'from backtest.strategies import')
        old_sys = "sys.path.insert(0, os.path.dirname(__file__))"
        new_sys = "sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))"
        content = content.replace(old_sys, new_sys)
        
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f'OK: {src_name} -> {dst_rel} ({len(content)}B)')
    else:
        print(f'MISS: {src}')
