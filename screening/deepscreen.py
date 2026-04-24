# screening/deepscreen.py — 精筛引擎
# 对初筛池做深度分析 + AI解读

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import SCREENING
from data.moneyflow import get_moneyflow
from data.kline import get_kline


class DeepScreener:
    """精筛引擎：多维度评分 + AI解读"""

    def __init__(self):
        self.mf = get_moneyflow()
        self.kl = get_kline()

    def deep_scan(self, prescreen_results):
        """对初筛结果做深度分析
        prescreen_results: prescreen() 的输出

        返回: [{code, name, score, tech_score, fund_score, ai_summary}, ...]
        """
        results = []
        for item in prescreen_results:
            deep = self._analyze_single(item)
            if deep:
                results.append(deep)

        # 按综合评分排序
        results.sort(key=lambda x: x['score'], reverse=True)
        return results

    def _analyze_single(self, item):
        """单只股票深度分析"""
        code = item['code']
        kline_data = self.kl.get_daily(code)
        fund_flow = self.mf.get_stock_flow(code)

        # 技术评分 (0-100)
        tech_score = self._tech_score(kline_data, item)

        # 资金评分 (0-100)
        fund_score = self._fund_score(fund_flow)

        # 综合评分
        score = round(tech_score * 0.5 + fund_score * 0.3 + item['score'] * 0.2, 1)

        return {
            'code': code,
            'name': item.get('name', ''),
            'price': item.get('price', 0),
            'change_pct': item.get('change_pct', 0),
            'volume_ratio': item.get('volume_ratio', 0),
            'prescreen_score': item.get('score', 0),
            'tech_score': round(tech_score, 1),
            'fund_score': round(fund_score, 1),
            'score': score,
            'reasons': item.get('reasons', []),
        }

    def _tech_score(self, kline_data, item):
        """技术面评分"""
        if kline_data is None or kline_data.empty:
            return 50  # 默认分

        score = 50
        df = kline_data.tail(60)
        if len(df) < 20:
            return 50

        # MA5 vs MA20 多头排列
        ma5 = df['close'].rolling(5).mean().iloc[-1]
        ma20 = df['close'].rolling(20).mean().iloc[-1]
        if ma5 > ma20:
            score += 15

        # RSI
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss.replace(0, float('inf'))
        rsi = 100 - (100 / (1 + rs)).iloc[-1]

        if 40 <= rsi <= 60:
            score += 10
        elif 30 <= rsi < 40:
            score += 5

        # 成交量放大
        vol_ma5 = df['volume'].rolling(5).mean().iloc[-1]
        if vol_ma5 > 0 and df['close'].iloc[-1] > ma5:
            score += 10

        return min(score, 95)

    def _fund_score(self, fund_flow):
        """资金面评分"""
        if not fund_flow:
            return 50

        score = 50
        net = fund_flow.get('main_net', 0)
        if net > 5000:      # 主力净流入 > 5000万
            score += 25
        elif net > 1000:
            score += 15
        elif net > 0:
            score += 5
        elif net < -5000:
            score -= 20
        elif net < -1000:
            score -= 10

        return max(0, min(100, score))

    def generate_summary(self, deep_results):
        """生成精筛摘要文本（给用户看/推送）"""
        lines = [f"📊 精筛结果 ({len(deep_results)}只)"]
        for r in deep_results[:10]:
            lines.append(
                f"{r['name']}({r['code']}) 评分{r['score']} "
                f"[技术{r['tech_score']}/资金{r['fund_score']}] "
                f"{' '.join(r['reasons'][:2])}"
            )
        return '\n'.join(lines)


_screener = None
def get_deep_screener():
    global _screener
    if _screener is None:
        _screener = DeepScreener()
    return _screener
