"""给server.py的api_prescreen添加自动开仓逻辑"""
with open('D:\\QuantCore\\server.py', 'r', encoding='utf-8') as f:
    content = f.read()

old_func = '''def api_prescreen():
    """股票共振选股 + 自动入池"""
    results = run_fusion_selector(max_stocks=50)
    cleaned = _clean_json(results)
    # 自动入选股池
    sp = get_selection_pool()
    sp.add_round(cleaned)
    return jsonify({'count': len(cleaned), 'stocks': cleaned})'''

new_func = '''def api_prescreen():
    """股票共振选股 + 自动入池 + 自动开仓(标准共振及以上才开)"""
    results = run_fusion_selector(max_stocks=50)
    cleaned = _clean_json(results)
    # 自动入选股池
    sp = get_selection_pool()
    sp.add_round(cleaned)
    # 自动开仓: 标准共振及以上(level以[标准共振或[强力共振开头)自动模拟买入
    ledger = get_ledger()
    opened = []
    failed = []
    for s in cleaned:
        level = s.get('level', '')
        if not (level.startswith('[标准共振') or level.startswith('[强力共振')):
            continue
        code = s.get('code', '')
        name = s.get('name', '')
        price = s.get('price', 0)
        if price <= 0:
            continue
        # pool开仓
        pool_ok, pool_msg = sp.try_open(code, name, price)
        if pool_ok:
            # 同步写入ledger
            ledger.open_order(code, name, 'long', price, 100, strategy='三重共振')
            opened.append({'code': code, 'name': name, 'price': price, 'msg': pool_msg})
        else:
            failed.append({'code': code, 'name': name, 'reason': pool_msg})
    return jsonify({
        'count': len(cleaned),
        'stocks': cleaned,
        'auto_opened': opened,
        'auto_failed': failed
    })'''

if old_func in content:
    content = content.replace(old_func, new_func)
    with open('D:\\QuantCore\\server.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('OK: api_prescreen patched with auto-open')
else:
    print('FAIL: old_func not found')
    # debug: 打印附近内容
    idx = content.find('def api_prescreen')
    if idx >= 0:
        print(repr(content[idx:idx+500]))
