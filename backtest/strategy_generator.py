# -*- coding: utf-8 -*-
"""AI策略生成器 — 用DeepSeek将自然语言想法转化为可回测的Backtrader策略

工作流：
1. 用户输入策略想法（自然语言）
2. 调用DeepSeek生成策略Python代码 + 参数定义
3. 验证代码语法 + 导入测试
4. 自动注册到策略列表
5. 自动添加到回测API
6. 在策略Tab中展示新策略
"""

import sys, os, re, json, ast, traceback
from datetime import datetime

sys.path.insert(0, 'D:\\QuantCore')

# ---- API调用 ----

def _call_deepseek(prompt, timeout=30):
    """调用DeepSeek API"""
    import requests as req
    api_key = os.environ.get('DEEPSEEK_API_KEY', '')
    if not api_key:
        return {'ok': False, 'error': 'DEEPSEEK_API_KEY 未设置'}
    
    try:
        r = req.post(
            'https://api.deepseek.com/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            },
            json={
                'model': 'deepseek-chat',
                'messages': [
                    {'role': 'system', 'content': '你是一个量化策略专家。输出纯JSON，不要Markdown包裹。'},
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': 0.3,
                'max_tokens': 3000,
            },
            timeout=timeout
        )
        data = r.json()
        content = data['choices'][0]['message']['content'].strip()
        # 去掉可能的Markdown代码块包裹
        if content.startswith('```'):
            content = re.sub(r'^```\w*\n?', '', content)
            content = re.sub(r'\n?```$', '', content)
        return json.loads(content)
    except Exception as e:
        return {'ok': False, 'error': str(e)}

# ---- 策略模板 ----

STRATEGY_TEMPLATE = '''# -*- coding: utf-8 -*-
"""AI生成策略: {name}"""

import sys, os
sys.path.insert(0, 'D:\\QuantCore')
import backtrader as bt
from backtest.strategies import BaseStrategy, SignalType


class {class_name}(BaseStrategy):
    """
    {description}
    
    生成时间: {timestamp}
    """
    params = (
        {params_tuple}
        ('stop_loss', 0.05),
        ('take_profit', 0.15),
        ('strategy_name', '{name}'),
    )

    def on_init(self):
{on_init_code}

    def on_signal(self):
{on_signal_code}
'''

# ---- 核心函数 ----

def generate_prompt(idea, context=None):
    """构建prompt"""
    ctx = context or ''
    return f"""你是一个量化策略专家。请将以下策略想法转化为可用的Backtrader策略代码。

用户想法: {idea}

{ctx}

要求:
1. 输出严格JSON格式，不要Markdown包裹
2. 字段: class_name, name, description, params_tuple, on_init_code, on_signal_code
3. params_tuple: Python元组字符串，如 ('ma_period', 20),('rsi_period', 14),
4. on_init_code: on_init方法体（缩进8空格），设置指标
5. on_signal_code: on_signal方法体（缩进8空格），返回SignalType.BUY/SELL/CLOSE/HOLD
6. 策略需继承BaseStrategy，使用self.dataclose[0]获取当前价格
7. 支持止损止盈: self.p.stop_loss, self.p.take_profit
8. 有仓位时: self.getposition().size > 0
9. 当前可用指标: bt.indicators.SMA, EMA, MACD, RSI, CrossOver, WilliamsR, BollingerBands
10. 使用self.datas[0].volume[0]获取成交量
11. 代码要简洁有效，不要包装在class外面

示例参数: {{"class_name": "MyStrategy", "name": "我的策略", "description": "策略说明", 
  "params_tuple": "('fast_period', 10),('slow_period', 30),('rsi_threshold', 30),",
  "on_init_code": "        self.sma_fast = bt.indicators.SMA(self.datas[0], period=self.p.fast_period)\\n        self.sma_slow = bt.indicators.SMA(self.datas[0], period=self.p.slow_period)\\n        self.rsi = bt.indicators.RSI(self.datas[0], period=14)",
  "on_signal_code": "        pos = self.getposition()\\n        if pos.size == 0:\\n            if self.rsi[0] < self.p.rsi_threshold:\\n                return SignalType.BUY\\n        else:\\n            if self.rsi[0] > 70:\\n                return SignalType.CLOSE\\n        return SignalType.HOLD"}}"""


def generate_strategy(idea, context=None):
    """主入口：生成策略 → 写入文件 → 注册"""
    result = _call_deepseek(generate_prompt(idea, context))
    if not result.get('ok', True):
        return {'ok': False, 'error': result.get('error', 'API调用失败')}
    
    required = ['class_name', 'name', 'params_tuple', 'on_init_code', 'on_signal_code']
    for field in required:
        if field not in result:
            return {'ok': False, 'error': f'返回缺少字段: {field}'}
    
    class_name = result['class_name']
    strategy_name = result['name']
    params_tuple = result['params_tuple']
    on_init_code = result['on_init_code']
    on_signal_code = result['on_signal_code']
    description = result.get('description', f'AI生成: {idea[:50]}')
    
    # 生成代码
    code = STRATEGY_TEMPLATE.format(
        name=strategy_name,
        class_name=class_name,
        description=description,
        timestamp=datetime.now().strftime('%Y-%m-%d %H:%M'),
        params_tuple=params_tuple,
        on_init_code=on_init_code,
        on_signal_code=on_signal_code,
    )
    
    # 写入文件
    gen_dir = os.path.join('D:\\QuantCore', 'backtest', 'ai_strategies')
    os.makedirs(gen_dir, exist_ok=True)
    filepath = os.path.join(gen_dir, f'{class_name.lower()}.py')
    
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)
    except Exception as e:
        return {'ok': False, 'error': f'写入文件失败: {e}'}
    
    # 语法检查
    try:
        ast.parse(code)
    except SyntaxError as e:
        os.remove(filepath)
        return {'ok': False, 'error': f'生成的代码语法错误: {e}'}
    
    # 导入测试
    try:
        sys.path.insert(0, gen_dir)
        module = __import__(class_name.lower())
        strategy_class = getattr(module, class_name)
        # 验证继承
        if not hasattr(strategy_class, 'on_signal'):
            os.remove(filepath)
            return {'ok': False, 'error': '生成的策略缺少 on_signal 方法'}
    except Exception as e:
        os.remove(filepath)
        return {'ok': False, 'error': f'生成的策略导入失败: {e}'}
    
    return {
        'ok': True,
        'strategy': {
            'class_name': class_name,
            'name': strategy_name,
            'file': filepath,
            'lines': len(code.split('\n')),
        },
        'code': code,
    }


# 内存注册表：AI生成的策略注册到此，不修改api.py
_ai_registry = {}

def register_strategy(strategy_info):
    """将AI策略注册到内存注册表"""
    class_name = strategy_info['class_name']
    strategy_name = strategy_info['name']
    filepath = strategy_info['file']
    
    gen_dir = os.path.dirname(filepath)
    module_name = os.path.basename(filepath).replace('.py', '')
    
    sys.path.insert(0, gen_dir)
    module = __import__(module_name)
    strategy_class = getattr(module, class_name)
    
    # 提取参数定义
    params_def = {}
    if hasattr(strategy_class, 'params'):
        skip_names = ('stop_loss', 'take_profit', 'strategy_name', 'isdefault', 'notdefault')
        for attr_name in dir(strategy_class.params):
            if attr_name.startswith('_') or attr_name in skip_names:
                continue
            pdefault = getattr(strategy_class.params, attr_name)
            if isinstance(pdefault, property):
                continue
            if isinstance(pdefault, int):
                params_def[attr_name] = {'type':'int', 'default':pdefault, 'min':max(1,pdefault//2), 'max':pdefault*3, 'step':1}
            elif isinstance(pdefault, float):
                params_def[attr_name] = {'type':'float', 'default':pdefault, 'min':0.0, 'max':pdefault*5, 'step':pdefault/2}
    
    _ai_registry[class_name.lower()] = (strategy_class, params_def, strategy_name)
    
    return {'ok': True, 'msg': f'{strategy_name} 已注册', 'params': params_def}


def get_ai_registry():
    """供外部获取所有AI策略注册信息"""
    return dict(_ai_registry)


# ---- Flask API 包装 ----

def get_strategy_generator_api():
    """为server.py提供API处理函数"""
    return {
        'generate': _api_generate,
        'register': _api_register_strategies,
    }


def _api_generate(idea, context=None):
    """API: 生成策略"""
    result = generate_strategy(idea, context)
    if not result.get('ok'):
        return result
    
    # 注册到内存
    reg = register_strategy(result['strategy'])
    
    return {
        'ok': True,
        'name': result['strategy']['name'],
        'class_name': result['strategy']['class_name'],
        'file': result['strategy']['file'],
        'lines': result['strategy']['lines'],
        'register_status': reg.get('msg', '注册完成'),
        'code': result['code'],
    }


def _api_register_strategies():
    """API: 列出已生成的AI策略"""
    reg = get_ai_registry()
    strategies = []
    for key, (cls, params, name) in reg.items():
        strategies.append({
            'key': key,
            'class_name': cls.__name__,
            'name': name,
            'params': params,
        })
    return {'ok': True, 'strategies': strategies}


# ---- 命令行入口 ----

if __name__ == '__main__':
    import sys as _sys
    if len(_sys.argv) < 2:
        print('用法: python3 backtest/strategy_generator.py "<策略想法描述>"')
        _sys.exit(1)
    
    idea = _sys.argv[1]
    print(f'正在用DeepSeek生成策略: "{idea}"...')
    result = _api_generate(idea)
    if result.get('ok'):
        print(f'✅ 生成成功: {result["name"]} ({result["class_name"]})')
        print(f'   文件: {result["file"]}')
        print(f'   代码行数: {result["lines"]}')
        print(f'   注册状态: {result["register_status"]}')
        print('\n--- 生成的代码 ---')
        print(result['code'][:500])
    else:
        print(f'❌ 失败: {result.get("error", "未知错误")}')
