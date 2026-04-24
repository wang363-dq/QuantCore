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
from screening.pool import get_pool
from trading.ledger import get_ledger
from futures.arbitrage import get_arb
from screening.fusion_selector import run_fusion_selector
from data.kline import get_kline

app = Flask(__name__)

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
    """全市场初筛"""
    prescreener = get_prescreener()
    results = prescreener.prescreen()
    return jsonify({'count': len(results), 'stocks': results})

@app.route('/api/deepscreen')
def api_deepscreen():
    """精筛（规则评分 + AI分析）"""
    prescreener = get_prescreener()
    prescreen_results = prescreener.prescreen()
    if not prescreen_results:
        return jsonify({'count': 0, 'stocks': []})
    deep = get_deep_screener()
    results = deep.deep_scan(prescreen_results[:20])
    # AI增强
    ai = get_ai()
    for r in results[:5]:
        tech_data = {
            'ma5': r.get('tech_score', 50),
            'ma20': 45,
            'rsi': 50,
            'volume_ratio': r.get('volume_ratio', 1),
            'high_3d': r.get('price', 0),
        }
        r['ai_analysis'] = ai.analyze_stock(
            r['code'], r['name'],
            r.get('price', 0), r.get('change_pct', 0),
            tech_data
        )
    return jsonify({'count': len(results), 'stocks': results})

@app.route('/api/positions')
def api_positions():
    """获取持仓"""
    pool = get_pool()
    holdings = pool.get_holdings()
    stats = pool.get_statistics()
    return jsonify({'holdings': holdings, 'stats': stats})

@app.route('/api/position/add', methods=['POST'])
def api_add_position():
    """添加持仓"""
    data = request.json
    pool = get_pool()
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
    pool = get_pool()
    result = pool.close_position(data['id'], float(data['exit_price']))
    return jsonify({'ok': result is not None, 'position': result})

@app.route('/api/position/update-price', methods=['POST'])
def api_update_price():
    """更新持仓现价"""
    data = request.json
    pool = get_pool()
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
    """交易统计汇总"""
    ledger = get_ledger()
    pool = get_pool()
    ledger_stats = ledger.get_stats()
    pool_stats = pool.get_statistics()
    return jsonify({
        'ledger': ledger_stats,
        'pool': pool_stats,
        'strategy_breakdown': pool_stats.get('strategy_breakdown', {})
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
    # 转为前端需要的格式
    records = df.tail(60).to_dict('records')
    # 计算技术指标
    closes = [r['close'] for r in records]
    ma5 = sum(closes[-5:]) / min(5, len(closes)) if len(closes) >= 5 else 0
    ma20 = sum(closes[-20:]) / min(20, len(closes)) if len(closes) >= 20 else 0
    # RSI
    rsi = 50
    if len(closes) > 14:
        gains = 0
        losses = 0
        for i in range(len(closes)-14, len(closes)):
            diff = closes[i] - closes[i-1]
            if diff > 0:
                gains += diff
            else:
                losses -= diff
        avg_gain = gains / 14
        avg_loss = losses / 14
        if avg_loss != 0:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
    indicators = {
        'ma5': round(ma5, 2),
        'ma20': round(ma20, 2),
        'rsi': round(rsi, 1),
        'high': max(closes) if closes else 0,
        'low': min(closes) if closes else 0,
        'close': closes[-1] if closes else 0,
    }
    return jsonify({'code': code, 'provider': kline.provider, 'kline': records, 'indicators': indicators})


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
