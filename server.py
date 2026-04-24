# server.py — QuantCore Flask 主服务
# 5 Tab SPA: 仪表盘 | 选股 | 持仓池 | 研究 | 统计

import sys
import os
import json
import time
from datetime import datetime
from functools import wraps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request, send_from_directory

from data.market import get_market
from data.moneyflow import get_moneyflow
from data.board import get_board
from data.futures import get_futures
from screening.prescreen import get_prescreener
from screening.deepscreen import get_deep_screener
from screening.ai_analysis import get_ai
from screening.pool import get_pool as get_holdings_pool
from trading.ledger import get_ledger
from trading.pool import get_pool as get_selection_pool
from futures.arbitrage import get_arb
from screening.fusion_selector import run_fusion_selector
from data.kline import get_kline
from backtest.api import backtest_bp, set_ai_hook
from backtest.strategy_generator import get_strategy_generator_api, get_ai_registry

# 注入AI策略钩子到回测API
set_ai_hook(get_ai_registry)

app = Flask(__name__)
app.register_blueprint(backtest_bp)

# ========== 简单缓存 ==========
_cache = {}

def cached(ttl_seconds=60):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            key = func.__name__
            now = time.time()
            if key in _cache and now - _cache[key]['time'] < ttl_seconds:
                return _cache[key]['data']
            result = func(*args, **kwargs)
            _cache[key] = {'data': result, 'time': now}
            return result
        return wrapper
    return decorator

# ========== 工具函数 ==========

def _clean_json(obj):
    """递归清洗 numpy 类型为原生 Python 类型"""
    if isinstance(obj, dict):
        return {k: _clean_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_clean_json(v) for v in obj]
    elif hasattr(obj, 'dtype'):
        return obj.item()
    elif isinstance(obj, float) and (obj != obj):
        return None
    return obj

# ========== API 路由 ==========

@app.route('/')
def index():
    return send_from_directory('web', 'index.html')

@cached(ttl_seconds=60)
def _get_market_cached():
    market = get_market()
    index = market.get_index_snapshot()
    limit = market.get_limit_up_down()
    board = get_board()
    hot = board.get_hot_boards(5)
    return {'index': index, 'limit': limit, 'hot_boards': hot}

@app.route('/api/market')
def api_market():
    """大盘概况（缓存60秒）"""
    return jsonify(_get_market_cached())

@app.route('/api/prescreen')
def api_prescreen():
    """股票共振选股 + 自动入池 + 自动开仓(标准共振及以上自动买入)"""
    results = run_fusion_selector(max_stocks=50)
    cleaned = _clean_json(results)
    # 自动入选股池
    sp = get_selection_pool()
    sp.add_round(cleaned)
    # 自动开仓: 标准共振及以上(level以[标准共振或[强力共振开头)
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
    })
@app.route('/api/pool/status')
def api_pool_status():
    """选股池状态"""
    sp = get_selection_pool()
    summary = sp.screen_summary()
    latest = sp.get_latest_candidates()
    return jsonify({'summary': summary, 'latest': latest})

@app.route('/api/pool/open', methods=['POST'])
def api_pool_open():
    """选股池 → 模拟开仓"""
    data = request.json
    sp = get_selection_pool()
    ok, msg = sp.try_open(data['code'], data['name'], float(data['price']))
    return jsonify({'ok': ok, 'msg': msg})

@app.route('/api/pool/close', methods=['POST'])
def api_pool_close():
    """选股池 → 模拟平仓"""
    data = request.json
    sp = get_selection_pool()
    ok, msg = sp.try_close(data['code'], float(data['price']))
    return jsonify({'ok': ok, 'msg': msg})

@app.route('/api/deepscreen')
def api_deepscreen():
    """精筛（从选股池最新候选做AI分析）"""
    sp = get_selection_pool()
    candidates = sp.get_latest_candidates(min_level='B')
    if not candidates:
        return jsonify({'count': 0, 'stocks': []})
    # 取前5只做AI精筛
    ai = get_ai()
    for r in candidates[:5]:
        tech_data = {
            'ma5': r.get('ma5', 0),
            'ma20': r.get('ma20', 0),
            'rsi': r.get('rsi', 50),
            'volume_ratio': r.get('volume_ratio', 1),
            'high_3d': r.get('high_3d', r.get('price', 0)),
        }
        r['ai_analysis'] = ai.analyze_stock(
            r['code'], r['name'],
            r.get('price', 0), r.get('change', 0),
            tech_data
        )
    return jsonify({'count': len(candidates[:5]), 'stocks': candidates[:5]})

@app.route('/api/positions')
def api_positions():
    """获取持仓"""
    pool = get_holdings_pool()
    holdings = pool.get_holdings()
    stats = pool.get_statistics()
    return jsonify({'holdings': holdings, 'stats': stats})

@app.route('/api/position/add', methods=['POST'])
def api_add_position():
    """添加持仓"""
    data = request.json
    pool = get_holdings_pool()
    pos = pool.add_position(
        asset_type=data.get('type', 'stock'),
        code=data['code'],
        name=data['name'],
        entry_price=float(data['price']),
        quantity=int(data['quantity']),
        strategy_source=data.get('strategy', '手动'),
        note=data.get('note', '')
    )
    return jsonify({'ok': True, 'position': pos})

@app.route('/api/position/close', methods=['POST'])
def api_close_position():
    """平仓"""
    data = request.json
    pool = get_holdings_pool()
    result = pool.close_position(data['id'], float(data['exit_price']))
    return jsonify({'ok': result is not None, 'position': result})

@app.route('/api/position/update-price', methods=['POST'])
def api_update_price():
    """更新持仓现价"""
    data = request.json
    pool = get_holdings_pool()
    result = pool.update_price(data['id'], float(data['price']))
    return jsonify({'ok': result is not None, 'position': result})

@cached(ttl_seconds=60)
def _get_futures_cached():
    fut = get_futures()
    quotes = {}
    for pair in ['M', 'RM', 'RB', 'HC', 'MA']:
        q = fut.get_main_contract(pair)
        if q:
            quotes[pair] = q
    arb = get_arb()
    signals = arb.monitor_all()
    return {'quotes': quotes, 'signals': signals}

@app.route('/api/futures')
def api_futures():
    """期货行情（缓存60秒）"""
    return jsonify(_get_futures_cached())

@app.route('/api/trades')
def api_trades():
    """交易记录"""
    ledger = get_ledger()
    open_ords = ledger.get_open_orders()
    closed = ledger.get_closed_orders()
    stats = ledger.get_stats()
    return jsonify({
        'open_orders': open_ords,
        'closed_orders': closed,
        'stats': stats
    })

@app.route('/api/trade/open', methods=['POST'])
def api_open_trade():
    """开仓交易"""
    data = request.json
    ledger = get_ledger()
    order = ledger.open_order(
        code=data['code'],
        name=data['name'],
        direction=data.get('direction', 'long'),
        price=float(data['price']),
        quantity=int(data['quantity']),
        strategy=data.get('strategy', '手动')
    )
    return jsonify({'ok': True, 'order': order})

@app.route('/api/trade/close', methods=['POST'])
def api_close_trade():
    """平仓交易"""
    data = request.json
    ledger = get_ledger()
    result = ledger.close_order(data['id'], float(data['price']))
    return jsonify({'ok': result is not None, 'order': result})

@app.route('/api/pledger/stats')
def api_pledger_stats():
    """交易统计汇总（pool + ledger 双视图）"""
    ledger = get_ledger()
    sp = get_selection_pool()
    ledger_stats = ledger.get_stats()
    positions = sp.get_positions()
    closed = sp.get_closed()
    open_pnl = sum(p.get('pnl', 0) for p in positions.values())
    closed_pnl = sum(p.get('pnl', 0) for p in closed.values())
    return jsonify({
        'capital': sp.data['current_capital'],
        'initial_capital': 500000,
        'total_pnl': round(sp.data['total_pnl'], 2),
        'open_pnl': round(open_pnl, 2),
        'open_positions': len(positions),
        'closed_positions': len(closed),
        'positions': positions,
        'ledger_stats': ledger_stats,
    })

@app.route('/api/kline')
def api_kline():
    """获取股票K线数据"""
    code = request.args.get('code', '')
    if not code:
        return jsonify({'error': '缺少code参数'}), 400
    kline = get_kline()
    df = kline.get_daily(code)
    if df is None or df.empty:
        return jsonify({'error': '数据获取失败', 'code': code}), 404
    records = df.tail(60).to_dict('records')
    closes = [r['close'] for r in records]
    ma5 = sum(closes[-5:]) / min(5, len(closes)) if len(closes) >= 5 else 0
    ma20 = sum(closes[-20:]) / min(20, len(closes)) if len(closes) >= 20 else 0
    rsi = 50
    if len(closes) > 14:
        gains = losses = 0
        for i in range(len(closes)-14, len(closes)):
            diff = closes[i] - closes[i-1]
            if diff > 0: gains += diff
            else: losses -= diff
        avg_g = gains / 14
        avg_l = losses / 14
        if avg_l != 0:
            rs = avg_g / avg_l
            rsi = 100 - (100 / (1 + rs))
    indicators = {
        'ma5': round(ma5, 2), 'ma20': round(ma20, 2), 'rsi': round(rsi, 1),
        'high': max(closes) if closes else 0,
        'low': min(closes) if closes else 0,
        'close': closes[-1] if closes else 0,
    }
    return jsonify({'code': code, 'provider': kline.provider, 'kline': records, 'indicators': indicators})

# ========== AI策略生成器 ==========

_ai_strategy_api = get_strategy_generator_api()

@app.route('/api/strategy/generate', methods=['POST'])
def api_strategy_generate():
    """AI策略生成: 自然语言→策略"""
    data = request.get_json(force=True, silent=True) or {}
    idea = data.get('idea', '')
    if not idea:
        return jsonify({'ok': False, 'error': '请提供策略想法'}), 400
    result = _ai_strategy_api['generate'](idea)
    return jsonify(result)

@app.route('/api/strategy/list')
def api_strategy_list():
    """列出已生成的AI策略"""
    return jsonify(_ai_strategy_api['register']())


@app.route('/api/ai/analyze')
def api_ai_analyze():
    """AI分析单只股票"""
    code = request.args.get('code', '')
    if not code:
        return jsonify({'error': '缺少code参数'}), 400
    kline = get_kline()
    df = kline.get_daily(code)
    if df is None or df.empty:
        return jsonify({'error': '数据获取失败'}), 404
    records = df.tail(60).to_dict('records')
    closes = [r['close'] for r in records]
    volumes = [r['volume'] for r in records]
    last = records[-1] if records else {}
    ma5_v = sum(closes[-5:]) / min(5, len(closes)) if len(closes) >= 5 else 0
    ma20_v = sum(closes[-20:]) / min(20, len(closes)) if len(closes) >= 20 else 0
    vol_ma5 = sum(volumes[-5:]) / min(5, len(volumes)) if len(volumes) >= 5 else 0
    volume_ratio = round(volumes[-1] / vol_ma5, 2) if vol_ma5 > 0 else 1
    rsi_v = 50
    if len(closes) > 14:
        gains = losses = 0
        for i in range(len(closes)-14, len(closes)):
            diff = closes[i] - closes[i-1]
            if diff > 0: gains += diff
            else: losses -= diff
        avg_g = gains / 14
        avg_l = losses / 14
        if avg_l != 0:
            rs = avg_g / avg_l
            rsi_v = 100 - (100 / (1 + rs))
    tech_data = {
        'ma5': round(ma5_v, 2), 'ma20': round(ma20_v, 2),
        'rsi': round(rsi_v, 1), 'volume_ratio': volume_ratio,
        'high_3d': max(closes[-3:]) if len(closes) >= 3 else closes[-1],
    }
    ai = get_ai()
    name = last.get('name', code)
    analysis = ai.analyze_stock(code, name, last.get('close', 0), 0, tech_data)
    return jsonify({'code': code, 'name': name, 'analysis': analysis, 'tech': tech_data})


# ========== 启动 ==========

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"QuantCore server starting on http://0.0.0.0:{port}")
    app.run(host='0.0.0.0', port=port, debug=False)
