# cron/monitor.py — 盘中异动监控（cron调用入口）
# 使用三重共振选股器：涨幅初筛 → 五维评分 → 缠论买点 → 黄金眼确认

import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.market import get_market

# 压制 fusion_selector 的日志（cron环境不想刷屏）
import logging
logging.getLogger().setLevel(logging.WARNING)

# 延迟导入 fusion_selector（初始化有点慢）
from screening.fusion_selector import run_fusion_selector, generate_report


def run_monitor():
    """执行盘中监控：大盘概况 → 全市场初筛 → 三重共振选股"""
    now = datetime.now()
    is_weekend = now.weekday() >= 5
    if is_weekend:
        return '监控：休市'

    hour = now.hour
    if hour < 9 or (11 < hour < 13) or hour >= 15:
        return f'监控：非交易时段 ({now.strftime("%H:%M")})'

    output = []

    # 1. 大盘概况
    try:
        market = get_market()
        index = market.get_index_snapshot()
        if index:
            sh = index.get('sh', {})
            sz = index.get('sz', {})
            output.append(f"大盘 | 沪{sh.get('price','--')}({sh.get('change_pct','--')}) "
                         f"深{sz.get('price','--')}({sz.get('change_pct','--')})")
    except Exception as e:
        output.append(f"大盘数据获取失败: {e}")

    # 2. 三重共振选股
    try:
        fusion_results = run_fusion_selector(max_stocks=50)
        if fusion_results:
            output.append(f"三重共振通过: {len(fusion_results)} 只")

            # 按等级分组
            level3 = [r for r in fusion_results if '强力共振' in r.get('level', '')]
            level2 = [r for r in fusion_results if '标准共振' in r.get('level', '')]
            level1 = [r for r in fusion_results if '关注' in r.get('level', '')]

            for group_name, group in [('★★★强力', level3), ('★★标准', level2), ('★关注', level1)]:
                if group:
                    names = ' '.join([f"{r['name']}({r['change']:+.1f}%)" for r in group[:5]])
                    output.append(f"  [{group_name}] {names}")

            # 总的详细报告也返回
            report = generate_report(fusion_results)
        else:
            output.append("三重共振: 无符合条件的股票")
            report = None
    except Exception as e:
        output.append(f"选股失败: {e}")
        import traceback
        output.append(traceback.format_exc()[-200:])
        report = None

    result = '\n'.join(output)
    # 附上完整报告供查看
    if report:
        result += '\n\n==详细报告==\n' + report
    return result


if __name__ == '__main__':
    print(run_monitor())
