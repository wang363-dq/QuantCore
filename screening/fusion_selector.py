# -*- coding: utf-8 -*-
"""
三重共振选股模块
融合：五维系统 × 缠论买点 × 黄金眼信号

筛选流程：
  Step1. 涨幅筛选（昨日2%~9.9%，排除涨停）
  Step2. 五维共振（资金+板块+均线）
  Step3. 缠论买点（一买/二买/类二买/三买）
  Step4. 黄金眼确认（回调买/金钻起涨）
  → 输出：共振通过股票池
"""

import os
import sys
import time
import json
import sqlite3
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path

# 确保当前目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import DATA_DIR, ROOT

_BASE_DIR = Path(ROOT)
_DATA_DIR = Path(DATA_DIR)
_DB_PATH = _DATA_DIR / 'quant.db'

# 日志
_log_file = _DATA_DIR / f'fusion_{datetime.now().strftime("%Y%m%d")}.log'
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(str(_log_file), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 模拟盘台账（可选）
PAPER_LEDGER_AVAILABLE = False
_paper_ledger = None
AUTO_PAPER_LEDGER = os.environ.get('AUTO_PAPER_LEDGER', 'false').lower() == 'true'
BASE_DIR = _BASE_DIR
DATA_DIR = _DATA_DIR
DB_PATH = _DB_PATH

# 尝试导入缠论和黄金眼（同目录下）
try:
    from screening.chan_theory import detect_chan_signals, get_latest_signals
    from screening.golden_eye import detect_golden_eye_signals, get_latest_golden_eye
    CHAN_AVAILABLE = True
    logger.info("[OK] 缠论 + 黄金眼模块加载成功")
except ImportError as e:
    CHAN_AVAILABLE = False
    logger.warning(f"[WARN] chan_theory.py 或 golden_eye.py 未找到: {e}")
    logger.warning("缠论/黄金眼信号将跳过，仅执行五维选股")

# BaseQuote 统一行情接口 — 不存在于v4，所有数据通过data模块获取
BASE_QUOTE_AVAILABLE = False
_base_quote = None


# ============================================================
# Step 1: 获取候选股票池（昨日涨幅2%~9.9%，排除涨停）
# ============================================================

def get_candidate_pool():
    """
    获取候选股票池
    条件：涨幅 2% ~ 9.9%（排除涨停，可以正常买入）
    使用腾讯批量行情接口查询预设龙头股票池
    """
    stocks = []
    
    try:
        import urllib.request
        
        # 预设各行业龙头股池（主板为主，可自行扩展）
        known_codes = [
            # 科技/互联网
            'sh600519','sh600745','sh603160','sh688111','sh600588',
            'sh601012','sh600438','sh002475','sh000651','sh603259',
            # 新能源/电力
            'sh600900','sh600905','sh600089','sh002594','sh300750',
            'sh601615','sh600406','sh002459','sh688223','sh600732',
            # 医药/消费
            'sh600276','sh000538','sh600329','sh600566','sh300760',
            'sh603288','sh000596','sh002557','sh600887','sh603501',
            # 金融/地产
            'sh600036','sh601166','sh600016','sh601288','sh601318',
            'sh600030','sh601601','sh601628','sh601688','sh600048',
            # 制造/材料
            'sh601899','sh600019','sh601857','sh600028','sh600690',
            'sh002714','sh600660','sh002078','sh600309','sh601225',
            # 军工/半导体
            'sh600893','sh002025','sh600760','sh002049','sh688396',
            'sh600184','sh002013','sh000733','sh603986','sh688008',
            # 其他活跃
            'sh600330','sz000065','sh600219','sh600590','sh601012',
            'sh603799','sh300059','sh002230','sh002410','sh002352',
            'sh600703','sh601012','sh002466','sh600703','sh600176',
            'sh000858','sh002601','sh300015','sh600298','sh002594',
            'sh601127','sh600006','sh601127','sh688981','sh600309',
            'sz000725','sz000002','sh600031','sh601766','sh601186',
        ]
        
        # 去重
        known_codes = list(dict.fromkeys(known_codes))
        
        # 腾讯批量行情（每次最多40个）
        seen = set()
        batch_size = 30
        
        for batch_start in range(0, len(known_codes), batch_size):
            batch = known_codes[batch_start:batch_start + batch_size]
            batch_str = ','.join(batch)
            url = f'https://qt.gtimg.cn/q={batch_str}'
            
            try:
                req = urllib.request.Request(url, headers={
                    'User-Agent': 'Mozilla/5.0',
                    'Referer': 'https://finance.qq.com'
                })
                with urllib.request.urlopen(req, timeout=15) as r:
                    raw = r.read().decode('gbk', errors='ignore')
                
                for line in raw.split('\n'):
                    if 'v_' not in line:
                        continue
                    try:
                        content = line.split('"')[1]
                        parts = content.split('~')
                        if len(parts) < 33:
                            continue
                        code = parts[2]
                        name = parts[1]
                        price = float(parts[3])
                        yclose = float(parts[4])
                        change_pct = float(parts[32])
                        
                        if price <= 0 or yclose <= 0:
                            continue
                        if code.startswith(('30', '8', '4')):
                            continue
                        if name.startswith(('ST', '*', 'N ', 'C ')):
                            continue
                        if code in seen:
                            continue
                        
                        seen.add(code)
                        
                        if 2.0 <= change_pct < 9.9:
                            stocks.append({
                                'code': code,
                                'name': name,
                                'price': price,  # 当前价格
                                'yclose': yclose,  # 昨收价
                                'change': round(change_pct, 2),
                                'vol': 0,
                                'amount': 0,
                                'main_net': 0
                            })
                    except:
                        continue
                
                time.sleep(0.3)
                
            except Exception as e:
                logger.warning(f"[Step1] 腾讯批量查询失败: {e}")
                continue
        
        # 按涨幅降序
        stocks.sort(key=lambda x: x['change'], reverse=True)
        logger.info(f"[Step1] 涨幅2-9.9%候选池: {len(stocks)} 只")
        return stocks
        
    except Exception as e:
        logger.error(f"[Step1] 获取候选池失败: {e}")
        return []


# ============================================================
# Step 2: 五维系统 - 资金共振
# ============================================================

def check_fund_flow(stock, df=None):
    """
    五维系统 - 资金维度检测
    优先使用实时主力净流入；若为0则用K线量价分析辅助判断
    返回：(是否通过, 得分, 说明)
    """
    amount = stock.get('amount', 0)
    main_net = stock.get('main_net', 0)
    code = stock.get('code', '')

    # 优先：BaseQuote 获取实时主力资金数据（akshare 东财接口）
    if BASE_QUOTE_AVAILABLE and code:
        try:
            import akshare as ak
            symbol_6 = code  # 600519 格式
            df_money = ak.stock_individual_fund_flow(stock=symbol_6, market="sh" if symbol_6.startswith('6') else "sz")
            if df_money is not None and not df_money.empty:
                # 取最近一条记录的主力净流入
                latest = df_money.iloc[-1]
                main_net_val = float(latest.get('主力净流入-净额', 0))
                if main_net_val > 0:
                    # 将净流入存回 stock 以供后续使用
                    stock['main_net'] = main_net_val
                    stock['amount'] = float(latest.get('成交额', 0))
                    main_pct = (main_net_val / stock['amount'] * 100) if stock['amount'] > 0 else 0
                    return True, min(50, int(main_pct)), f"主力净流入{main_pct:.1f}%"
                elif main_net_val < 0:
                    stock['main_net'] = main_net_val
                    return False, 0, f"主力净流出{abs(main_net_val/1e4):.0f}万"
        except Exception as e:
            logger.debug(f"BaseQuote/akshare 资金流查询失败({code}): {e}")

    # 回退1：已有 main_net 数据
    if amount > 0 and main_net != 0:
        main_ratio = abs(main_net) / amount
        main_pct = main_ratio * 100
        if main_net > 0 and main_ratio > 0.05:
            return True, min(50, int(main_pct)), f"主力净流入{main_pct:.1f}%"
        return False, 0, f"主力净流入{main_pct:.1f}%"

    # 回退2：K线量价分析（涨幅本身就是资金推动的体现）
    if df is not None and len(df) >= 10:
        try:
            close = df['close'].values
            vol = df['volume'].values
            change = stock.get('change', 0)
            
            # 量价配合分析
            vol_ma5 = vol[-6:-1].mean() if len(vol) >= 6 else vol.mean()
            vol_ratio = vol[-1] / vol_ma5 if vol_ma5 > 0 else 1
            
            # 涨幅配合量能放大 = 资金推动
            if vol_ratio > 1.5 and change > 3:
                return True, 40, f"量价共振(量{vol_ratio:.1f}x,涨{change:.1f}%)"
            elif vol_ratio > 1.2 and change > 2:
                return True, 25, f"量价配合(量{vol_ratio:.1f}x,涨{change:.1f}%)"
            elif change > 3:
                return True, 20, f"强势股(涨幅{change:.1f}%)"
            elif change > 2:
                return True, 10, f"涨幅{change:.1f}%"
            
            return False, 5, f"资金面一般(涨{change:.1f}%)"
        except:
            pass
    
    # 最简单判断：只要有涨幅就算资金认可
    change = stock.get('change', 0)
    if change >= 2.0:
        return True, 10, f"涨幅{change:.1f}%"
    
    return False, 0, "无明显资金推动"


# ============================================================
# Step 3: 获取K线数据
# ============================================================

def fetch_kline_data(symbol, count=120):
    """
    获取K线数据，返回DataFrame
    优先使用 BaseQuote（带缓存），回退到腾讯直接接口
    """
    # 优先：BaseQuote 统一行情接口
    if BASE_QUOTE_AVAILABLE and _base_quote:
        try:
            df = _base_quote.get_history(symbol, count=count)
            if df is not None and not df.empty and len(df) >= 10:
                return df
        except Exception as e:
            logger.debug(f"BaseQuote K线获取失败({symbol}): {e}")

    # 回退：腾讯前复权K线
    try:
        import urllib.request, json
        
        # 腾讯前复权K线
        market = 'sh' if symbol.startswith('6') else 'sz'
        url = (f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
               f"_var=kline_dayqfq&param={market}{symbol},day,,,{count},qfq")
        
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0',
            'Referer': 'https://finance.qq.com'
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode('utf-8')
        
        # 解析: kline_dayqfq={...}
        json_str = raw[raw.index('{'):]
        data = json.loads(json_str)
        
        key = f"{market}{symbol}"
        if data.get('data') and key in data['data']:
            klines = data['data'][key].get('qfqday', [])
            
            if not klines:
                # 尝试无复权K线
                klines = data['data'][key].get('day', [])
            
            if klines:
                bars = []
                for k in klines:
                    if len(k) >= 6:
                        try:
                            bars.append({
                                'date': k[0],
                                'open': float(k[1]),
                                'close': float(k[2]),
                                'high': float(k[3]),
                                'low': float(k[4]),
                                'volume': float(k[5])
                            })
                        except:
                            continue
                
                df = pd.DataFrame(bars)
                df['date'] = pd.to_datetime(df['date'])
                df = df.set_index('date').sort_index()
                df = df.astype(float)
                return df.tail(count)
        
        return None
        
    except Exception as e:
        logger.warning(f"K线获取失败 {symbol}: {e}")
        return None


# ============================================================
# Step 4: 缠论买点检测
# ============================================================

def check_chan_signals(df):
    """
    检测缠论买卖点信号
    返回：(是否有点买信号, 信号详情)
    """
    if not CHAN_AVAILABLE or df is None or len(df) < 60:
        return {'has_buy': False, '信号': '数据不足'}
    
    try:
        signals = detect_chan_signals(df, lookback=21)
        
        result = {
            'has_buy': False,
            'buy_signals': [],
            'signal_strength': 0,
            '信号': '无买点'
        }
        
        buy_signal_names = ['一买', '一买AAA', '类二买', '类二买AAA', '二买', '二买B1', '三买']
        
        for sig_name in buy_signal_names:
            if sig_name in signals and len(signals[sig_name]) > 0:
                arr = signals[sig_name]
                recent_count = int(np.sum(arr[-10:]))  # 近10日出现次数
                if recent_count > 0:
                    result['buy_signals'].append(f"{sig_name}({recent_count}次)")
                    result['has_buy'] = True
                    # 累加得分
                    if 'AAA' in sig_name:
                        result['signal_strength'] += 30
                    else:
                        result['signal_strength'] += 15
        
        # 高成功率买点
        if '高成功率' in signals:
            if np.any(signals['高成功率'][-5:]):
                result['信号'] = '高成功率买点'
                result['signal_strength'] += 20
        
        # 近5日有任何买点
        any_recent = any(np.any(signals.get(sn, np.zeros(1))[-5:]) 
                        for sn in buy_signal_names if sn in signals)
        if any_recent:
            result['信号'] = '缠论买点有效'
        
        return result
        
    except Exception as e:
        return {'has_buy': False, '信号': f'缠论分析失败: {e}'}


# ============================================================
# Step 5: 黄金眼信号检测
# ============================================================

def check_golden_eye(df):
    """
    检测黄金眼买卖信号
    返回：(是否有买入确认, 信号详情)
    """
    if not CHAN_AVAILABLE or df is None or len(df) < 60:
        return {'has_buy': False, '信号': '数据不足'}
    
    try:
        signals = detect_golden_eye_signals(df)
        
        result = {
            'has_buy': False,
            'buy_signals': [],
            'signal_strength': 0,
            '信号': '无黄金眼信号'
        }
        
        # 检测三类买入信号
        signal_names = ['回调买', '▲买入', '金钻起涨']
        
        for sig_name in signal_names:
            if sig_name in signals:
                arr = signals[sig_name]
                recent_count = int(np.sum(arr[-10:]))
                if recent_count > 0:
                    result['buy_signals'].append(f"{sig_name}({recent_count}次)")
                    result['has_buy'] = True
                    if sig_name == '金钻起涨':
                        result['signal_strength'] += 30
                    elif sig_name == '▲买入':
                        result['signal_strength'] += 25
                    else:
                        result['signal_strength'] += 15
        
        # 均线多头加成
        if '均线多头' in signals:
            if np.any(signals['均线多头'][-3:]):
                result['signal_strength'] += 10
        
        # VAR23超卖区域
        if 'VAR23' in signals:
            var23_val = signals['VAR23'].iloc[-1]
            if var23_val < -20:
                result['信号'] = 'VAR23超卖，蓄势中'
            elif result['has_buy']:
                result['信号'] = '黄金眼买入确认'
        
        return result
        
    except Exception as e:
        return {'has_buy': False, '信号': f'黄金眼分析失败: {e}'}


# ============================================================
# Step 6: 均线系统检测（简化版五维）
# ============================================================

def check_trend(df):
    """
    均线系统检测：MA多头 + 趋势确认
    """
    if df is None or len(df) < 30:
        return False, 0, "数据不足"
    
    try:
        close = df['close'].values
        ma5 = df['close'].ewm(span=5, adjust=False).mean().iloc[-1]
        ma10 = df['close'].ewm(span=10, adjust=False).mean().iloc[-1]
        ma20 = df['close'].ewm(span=20, adjust=False).mean().iloc[-1]
        ma60 = df['close'].ewm(span=60, adjust=False).mean().iloc[-1]
        
        # 均线多头排列
        ma_bull = ma5 > ma10 > ma20
        
        # 价格在均线之上
        price_above = close[-1] > ma20
        
        # 近10日趋势向上
        trend_up = close[-1] > close[-10] if len(close) >= 10 else True
        
        score = 0
        reasons = []
        
        if ma_bull:
            score += 30
            reasons.append("均线多头")
        if price_above:
            score += 10
            reasons.append("价格>MA20")
        if trend_up:
            score += 10
            reasons.append("10日趋势向上")
        
        passed = score >= 30
        return passed, score, ', '.join(reasons) if reasons else "均线偏弱"
        
    except Exception as e:
        return False, 0, f"均线分析失败: {e}"


# ============================================================
# Step 7: 成交量检测
# ============================================================

def check_volume(df):
    """
    成交量检测：量能放大
    """
    if df is None or len(df) < 10:
        return False, 0, "数据不足"
    
    try:
        vol = df['volume'].values
        vol_ma5 = vol[-6:-1].mean() if len(vol) >= 6 else vol.mean()
        vol_ratio = vol[-1] / vol_ma5 if vol_ma5 > 0 else 1
        
        passed = vol_ratio >= 1.5
        score = min(20, int(vol_ratio * 10))
        
        return passed, score, f"量比{vol_ratio:.1f}x"
        
    except Exception as e:
        return False, 0, f"量能分析失败: {e}"


# ============================================================
# 主函数：三重共振选股
# ============================================================

def run_fusion_selector(stock_list=None, max_stocks=30):
    """
    执行三重共振选股
    
    参数：
        stock_list: 可选，指定股票列表（格式：[{code, name, change, main_net}, ...]）
        max_stocks: 最多分析多少只（涨幅榜候选）
    
    返回：
        list: 共振通过的股票列表
    """
    logger.info("=" * 60)
    logger.info("【三重共振选股】开始执行")
    logger.info("筛选条件：涨幅2-9.9% + 五维共振 + 缠论买点 + 黄金眼确认")
    logger.info("=" * 60)
    
    # Step 1: 获取候选池
    if stock_list:
        candidates = [s for s in stock_list 
                     if 2.0 <= s.get('change', 0) < 9.9]
        logger.info(f"[Step1] 指定候选池: {len(candidates)} 只")
    else:
        candidates = get_candidate_pool()
    
    if not candidates:
        logger.warning("[Step1] 候选池为空，尝试放宽条件")
        candidates = get_candidate_pool()
        if not candidates:
            logger.error("无法获取候选股票池")
            return []
    
    # 限制分析数量
    candidates = candidates[:max_stocks]
    
    # Step 2-7: 逐个分析
    results = []
    
    for i, stock in enumerate(candidates):
        code = stock['code']
        name = stock['name']
        
        logger.info(f"[{i+1}/{len(candidates)}] 分析 {name}({code}) 涨幅{stock['change']:+.2f}%")
        
        # 获取K线数据
        df = fetch_kline_data(code, 120)
        if df is None or len(df) < 30:
            logger.info(f"  └─ K线数据不足，跳过")
            continue
        
        # 五维 - 资金（传入df用于辅助判断）
        fund_pass, fund_score, fund_reason = check_fund_flow(stock, df)
        
        # 五维 - 均线
        trend_pass, trend_score, trend_reason = check_trend(df)
        
        # 五维 - 量能
        vol_pass, vol_score, vol_reason = check_volume(df)
        
        # 缠论信号
        chan_result = check_chan_signals(df)
        
        # 黄金眼信号
        ge_result = check_golden_eye(df)
        
        # ===== 共振判定 =====
        # 五维通过（至少2/3维度）
        wuwei_dimensions = [fund_pass, trend_pass, vol_pass]
        wuwei_pass = sum(wuwei_dimensions) >= 2
        
        # 缠论买点
        chan_pass = chan_result.get('has_buy', False)
        chan_strength = chan_result.get('signal_strength', 0)
        
        # 黄金眼确认
        ge_pass = ge_result.get('has_buy', False)
        ge_strength = ge_result.get('signal_strength', 0)
        
        # 综合得分（五维基础分 + 技术信号加成）
        total_score = (
            fund_score + 
            trend_score + 
            vol_score + 
            chan_strength +
            ge_strength
        )
        
        # 共振通过：五维通过 AND (缠论有信号 OR 黄金眼有信号 OR 综合得分>=50)
        fusion_pass = wuwei_pass and (
            chan_pass or ge_pass or total_score >= 50
        )
        
        # 标记级别
        if fusion_pass:
            if chan_pass and ge_pass:
                level = "[强力共振★★★]"
            elif (chan_pass and chan_strength >= 30) or (ge_pass and ge_strength >= 30):
                level = "[标准共振★★☆]"
            else:
                level = "[关注★☆☆]"
        else:
            level = "[未通过]"
        
        result = {
            'code': code,
            'name': name,
            'price': stock.get('price', 0),  # 实时价格
            'yclose': stock.get('yclose', 0),  # 昨收价
            'change': stock['change'],
            'main_net': stock.get('main_net', 0),
            # 五维评分
            'fund_pass': fund_pass,
            'fund_score': fund_score,
            'fund_reason': fund_reason,
            'trend_pass': trend_pass,
            'trend_score': trend_score,
            'trend_reason': trend_reason,
            'vol_pass': vol_pass,
            'vol_score': vol_score,
            'vol_reason': vol_reason,
            'wuwei_pass': wuwei_pass,
            # 缠论
            'chan_pass': chan_pass,
            'chan_signals': chan_result.get('buy_signals', []),
            'chan_strength': chan_result.get('signal_strength', 0),
            'chan_reason': chan_result.get('信号', ''),
            # 黄金眼
            'ge_pass': ge_pass,
            'ge_signals': ge_result.get('buy_signals', []),
            'ge_strength': ge_result.get('signal_strength', 0),
            'ge_reason': ge_result.get('信号', ''),
            # 综合
            'total_score': total_score,
            'level': level,
            'fusion_pass': fusion_pass,
            'analyze_time': datetime.now().strftime('%H:%M:%S')
        }
        
        results.append(result)
        
        # 日志输出
        if fusion_pass:
            logger.info(f"  └─ ✅ {level}")
            logger.info(f"      五维: {'通过' if wuwei_pass else '未通过'} | "
                       f"缠论: {chan_result.get('信号','')} | "
                       f"黄金眼: {ge_result.get('信号','')}")
            logger.info(f"      缠论信号: {', '.join(chan_result.get('buy_signals',[]))}")
            logger.info(f"      黄金眼信号: {', '.join(ge_result.get('buy_signals',[]))}")
        else:
            wuwei_status = f"五维{'✅' if wuwei_pass else '❌'}"
            chan_status = f"缠论{'✅' if chan_pass else '❌'}"
            ge_status = f"黄金眼{'✅' if ge_pass else '❌'}"
            logger.info(f"  └─ ❌ 未通过 ({wuwei_status} {chan_status} {ge_status})")
        
        time.sleep(0.2)  # 避免请求过快
    
    # 按综合得分排序
    results.sort(key=lambda x: x['total_score'], reverse=True)
    
    # 共振通过的票
    fusion_stocks = [r for r in results if r['fusion_pass']]
    
    logger.info("=" * 60)
    logger.info(f"【选股完成】分析{candidates.__len__()}只 | "
                f"共振通过{fusion_stocks.__len__()}只")
    logger.info("=" * 60)
    
    # 打印共振通过列表
    if fusion_stocks:
        logger.info("=== 共振通过股票池 ===")
        for r in fusion_stocks:
            logger.info(f"  [{r['level']}] {r['name']}({r['code']}) "
                       f"涨幅{r['change']:+.2f}% 得分{r['total_score']}")
            logger.info(f"    缠论: {r['chan_reason']} | 黄金眼: {r['ge_reason']}")
    
    # ===== 自动记录到模拟盘台账 =====
    if PAPER_LEDGER_AVAILABLE and AUTO_PAPER_LEDGER and fusion_stocks:
        logger.info("[模拟盘联动] 正在记录选股结果到模拟盘台账...")
        recorded_count = 0
        
        for stock in fusion_stocks:
            try:
                # 构建信号描述
                signals = []
                if stock['chan_pass']:
                    signals.append(f"缠论:{stock['chan_reason']}")
                if stock['ge_pass']:
                    signals.append(f"黄金眼:{stock['ge_reason']}")
                signals.append(f"得分:{stock['total_score']}")
                
                # 开仓记录
                _paper_ledger.open_position(
                    symbol=stock['code'],
                    name=stock['name'],
                    direction='BUY',
                    qty=100,  # 默认1手
                    entry_price=stock['price'],
                    strategy_id='fusion_selector',
                    strategy_name=f"三重共振-{stock['level'].strip('[]')}",
                    notes=f"涨幅{stock['change']:+.2f}% | " + " | ".join(signals)
                )
                recorded_count += 1
                logger.info(f"  └─ 已记录: {stock['name']}({stock['code']}) @ {stock['price']}")
                
            except Exception as e:
                logger.warning(f"  └─ 记录失败 {stock['code']}: {e}")
        
        logger.info(f"[模拟盘联动] 完成，共记录 {recorded_count}/{len(fusion_stocks)} 只")
    
    return fusion_stocks


# ============================================================
# 生成报告
# ============================================================

def generate_report(results, title="三重共振选股报告"):
    """
    生成文字报告
    """
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    
    lines = [
        f"== {title} ==",
        f"生成时间：{now}",
        "",
        "--------------------------------------------",
        ""
    ]
    
    fusion = [r for r in results if r['fusion_pass']]
    
    if fusion:
        lines.append(f"[OK] 共振通过 {len(fusion)} 只")
        lines.append("")
        
        # 按等级分组
        level3 = [r for r in fusion if '强力共振' in r['level']]
        level2 = [r for r in fusion if '标准共振' in r['level']]
        level1 = [r for r in fusion if '关注' in r['level']]
        
        if level3:
            lines.append(f"[A] 强力共振 {len(level3)} 只")
            for r in level3:
                lines.append(f"  > {r['name']}({r['code']}) "
                           f"涨幅{r['change']:+.2f}% "
                           f"缠论:{r['chan_reason']} 黄金眼:{r['ge_reason']}")
            lines.append("")
        
        if level2:
            lines.append(f"[B] 标准共振 {len(level2)} 只")
            for r in level2:
                lines.append(f"  > {r['name']}({r['code']}) "
                           f"涨幅{r['change']:+.2f}% "
                           f"缠论:{r['chan_reason']} 黄金眼:{r['ge_reason']}")
            lines.append("")
        
        if level1:
            lines.append(f"[C] 关注 {len(level1)} 只")
            for r in level1:
                lines.append(f"  > {r['name']}({r['code']}) "
                           f"涨幅{r['change']:+.2f}% "
                           f"缠论:{r['chan_reason']} 黄金眼:{r['ge_reason']}")
            lines.append("")
    else:
        lines.append("[X] 本次无共振通过的股票")
        lines.append("")
        lines.append("可能原因：")
        lines.append("  1. 市场今日无满足条件的股票")
        lines.append("  2. 缠论/黄金眼信号尚未触发")
        lines.append("  3. 可尝试放宽条件或增加候选池")
        lines.append("")
    
    # 未通过但有缠论/黄金眼信号的
    interesting = [r for r in results 
                  if not r['fusion_pass'] and (r['chan_pass'] or r['ge_pass'])]
    if interesting:
        lines.append("--------------------------------------------")
        lines.append("")
        lines.append(f"[D] 值得关注 {len(interesting)} 只（单项信号有效但未共振）")
        for r in interesting[:10]:
            reason = []
            if r['chan_pass']:
                reason.append(f"缠论{r['chan_reason']}")
            if r['ge_pass']:
                reason.append(f"黄金眼{r['ge_reason']}")
            lines.append(f"  * {r['name']}({r['code']}) "
                       f"涨幅{r['change']:+.2f}% " + " | ".join(reason))
    
    lines.append("")
    lines.append(f"共计分析 {len(results)} 只股票")
    
    return '\n'.join(lines)


# ============================================================
# 主入口
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("三重共振选股系统")
    print("=" * 60)
    
    results = run_fusion_selector()
    
    if results:
        report = generate_report(results)
        print("\n" + report)
    else:
        print("[X] 未找到符合条件的股票")
        print("建议：")
        print("  - 调整涨幅区间")
        print("  - 等待缠论/黄金眼信号触发")
        print("  - 增加候选池数量")
