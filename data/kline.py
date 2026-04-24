# data/kline.py — K线数据获取（Tushare Pro / 新浪双数据源自动切换）
# 优先用Tushare Pro（需要 TUSHARE_TOKEN 环境变量），没有则回退到新浪接口

import requests
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA, DATA_DIR


# ---------- Tushare 封装 ----------
# 优先读进程环境变量，读不到则从注册表读取（用户级别），适配开机自启场景
import winreg as _wr
def _get_ts_token():
    token = os.environ.get('TUSHARE_TOKEN', '')
    if not token:
        try:
            with _wr.OpenKey(_wr.HKEY_CURRENT_USER, 'Environment') as key:
                token, _ = _wr.QueryValueEx(key, 'TUSHARE_TOKEN')
        except Exception:
            token = ''
    return token

_TUSHARE_TOKEN = _get_ts_token()
_TS_API = None  # 延迟导入


def _get_ts_api():
    """延迟加载tushare模块并返回api"""
    global _TS_API
    if _TS_API is None and _TUSHARE_TOKEN:
        try:
            import tushare as ts
            ts.set_token(_TUSHARE_TOKEN)
            _TS_API = ts
        except ImportError:
            pass
    return _TS_API


def _ts_code_of(code):
    """把纯数字代码转成Tushare格式 000001.SZ / 600000.SH"""
    code = code.strip()
    if '.' in code:
        return code.upper()
    if code.startswith('6') or code.startswith('68'):
        return f'{code}.SH'
    return f'{code}.SZ'


def _ts_daily(ts_code, count=365):
    """用Tushare获取日K线"""
    pro = _get_ts_api().pro_api()
    end_date = datetime.now().strftime('%Y%m%d')
    start_date = (datetime.now() - timedelta(days=count * 2)).strftime('%Y%m%d')

    df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
    if df is None or df.empty:
        return None

    df = df.sort_values('trade_date')
    df['date'] = pd.to_datetime(df['trade_date'])
    df.set_index('date', inplace=True)

    # 统一输出列名
    out = pd.DataFrame()
    out['open'] = df['open'].astype(float)
    out['close'] = df['close'].astype(float)
    out['high'] = df['high'].astype(float)
    out['low'] = df['low'].astype(float)
    out['volume'] = df['vol'].astype(float)  # Tushare成交量是vol（手）
    out['amount'] = df['amount'].astype(float)  # Tushare直接有成交额

    # 最后N个交易日
    return out.tail(count)


# ---------- 新浪接口 ----------
def _sina_daily(code, count=365):
    """使用新浪财经历史K线接口"""
    prefix = 'sh' if code.startswith('6') else 'sz'
    url = ('http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           f'CN_MarketData.getKLineData?symbol={prefix}{code}&scale=240&ma=no&datalen={count}')

    resp = requests.get(url, timeout=15, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    text = resp.text
    if not text or text == 'null' or 'day' not in text:
        return None

    records = json.loads(text)
    if not records:
        return None

    df = pd.DataFrame(records)
    df['date'] = pd.to_datetime(df['day'])
    df['open'] = df['open'].astype(float)
    df['close'] = df['close'].astype(float)
    df['high'] = df['high'].astype(float)
    df['low'] = df['low'].astype(float)
    df['volume'] = df['volume'].astype(float)
    # 新浪无成交额字段，估算
    df['amount'] = (df['open'] + df['close']) / 2 * df['volume']
    df.set_index('date', inplace=True)
    df.sort_index(inplace=True)
    return df


# ---------- 缓存 ----------
def _load_cache(cache_dir, code):
    cache_file = os.path.join(cache_dir, f'{code}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if data:
            df = pd.DataFrame(data)
            df['date'] = pd.to_datetime(df['date'])
            df.set_index('date', inplace=True)
            return df
    return None


def _save_cache(cache_dir, code, df):
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = os.path.join(cache_dir, f'{code}.json')
    df_reset = df.reset_index()
    df_reset['date'] = df_reset['date'].dt.strftime('%Y-%m-%d')
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(df_reset.to_dict('records'), f, ensure_ascii=False)


# ---------- 统一入口 ----------
class KlineFetcher:
    """K线数据获取器，自动选择数据源"""

    def __init__(self):
        self.cache_dir = os.path.join(DATA_DIR, 'kline_cache')
        os.makedirs(self.cache_dir, exist_ok=True)
        self._use_ts = _get_ts_api() is not None
        if self._use_ts:
            msg = '[Kline] Tushare Pro 已启用（Token有效）'
        else:
            print(f'[Kline] 未检测到 TUSHARE_TOKEN，使用新浪接口（基础K线）')

    @property
    def provider(self):
        return 'tushare' if self._use_ts else 'sina'

    def get_daily(self, code, count=365):
        """获取日K线（自动切换数据源）"""
        df = None

        # 优先Tushare
        if self._use_ts:
            try:
                ts_code = _ts_code_of(code)
                df = _ts_daily(ts_code, count)
                if df is not None and not df.empty:
                    _save_cache(self.cache_dir, code, df)
                    return df
                print(f'[Kline] Tushare 无数据({code})，回退到新浪')
            except Exception as e:
                print(f'[Kline] Tushare 失败({code}): {e}，回退到新浪')
                df = None

        # 新浪
        if df is None:
            try:
                df = _sina_daily(code, count)
                if df is not None and not df.empty:
                    _save_cache(self.cache_dir, code, df)
                    return df
            except Exception as e:
                print(f'[Kline] 新浪接口失败({code}): {e}')

        # 缓存兜底
        cached = _load_cache(self.cache_dir, code)
        if cached is not None and not cached.empty:
            return cached

        return None

    def get_history_batch(self, codes, count=365):
        """批量获取历史K线"""
        results = {}
        for code in codes:
            df = self.get_daily(code, count)
            if df is not None and not df.empty:
                results[code] = df
            time.sleep(0.3)  # 避免短时间内大量请求
        return results


# ---------- 单例 ----------
_fetcher = None
def get_kline():
    global _fetcher
    if _fetcher is None:
        _fetcher = KlineFetcher()
    return _fetcher
