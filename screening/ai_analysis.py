# screening/ai_analysis.py — deepseek-chat AI分析
# 对精筛结果做AI解读

import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class AIAnalyzer:
    """基于deepseek-chat的选股AI分析"""

    def __init__(self):
        self.api_url = "https://api.deepseek.com/v1/chat/completions"
        self.api_key = self._get_api_key()
        self.model = "deepseek-chat"

    def _get_api_key(self):
        """从环境变量获取API Key"""
        key = os.environ.get('DEEPSEEK_API_KEY')
        if key:
            return key
        # 从配置文件兜底
        key_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.deepseek_key')
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                return f.read().strip()
        return None

    def analyze_stock(self, code, name, price, change_pct, tech_data):
        """分析单只股票，返回AI解读
        tech_data: {ma5, ma20, rsi, macd, volume_ratio, high_3d}
        """
        if not self.api_key:
            return self._fallback_analysis(name, tech_data)

        prompt = f"""你是A股量化分析师。请分析以下股票并给出判断（控制在80字内）：

股票：{name}({code})
现价：{price}元
涨幅：{change_pct:.2f}%
MA5: {tech_data.get('ma5', 'N/A')}
MA20: {tech_data.get('ma20', 'N/A')}
RSI(14): {tech_data.get('rsi', 'N/A')}
量比: {tech_data.get('volume_ratio', 'N/A')}
近3日最高: {tech_data.get('high_3d', 'N/A')}

请给出：1)技术形态判断 2)操作建议 3)风险提示"""

        try:
            import requests
            resp = requests.post(self.api_url, json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 200,
                "temperature": 0.3,
            }, headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }, timeout=30)
            data = resp.json()
            if 'choices' in data:
                return data['choices'][0]['message']['content']
        except Exception:
            pass

        return self._fallback_analysis(name, tech_data)

    def _fallback_analysis(self, name, tech_data):
        """无AI时的规则兜底"""
        rsi = tech_data.get('rsi', 50)
        ma5 = tech_data.get('ma5', 0)
        ma20 = tech_data.get('ma20', 0)
        parts = [f"{name}"]
        if ma5 > ma20:
            parts.append("均线多头")
        else:
            parts.append("均线偏弱")
        if rsi > 60:
            parts.append("偏强")
        elif rsi < 40:
            parts.append("偏弱")
        else:
            parts.append("中性")
        parts.append("建议观望")
        return '，'.join(parts)

    def batch_analyze(self, deep_results):
        """批量分析精筛结果"""
        results = []
        for r in deep_results[:5]:
            tech_data = {
                'ma5': r.get('tech_score', 50),
                'ma20': 45,
                'rsi': 50,
                'volume_ratio': r.get('volume_ratio', 1),
                'high_3d': r.get('price', 0),
            }
            ai_text = self.analyze_stock(
                r['code'], r['name'],
                r.get('price', 0), r.get('change_pct', 0),
                tech_data
            )
            results.append({**r, 'ai_analysis': ai_text})
        return results


_analyzer = None
def get_ai():
    global _analyzer
    if _analyzer is None:
        _analyzer = AIAnalyzer()
    return _analyzer
