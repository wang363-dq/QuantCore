# cron/monitor.py — 盘中异动监控（cron调用入口）

import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from screening.prescreen import get_prescreener
from screening.deepscreen import get_deep_screener
from screening.pool import get_pool
from data.market import get_market


def run_monitor():
    """执行盘中监控：大盘 → 初筛 → 持仓预警"""
    now = datetime.now()
    is_weekend = now.weekday() >= 5
    if is_weekend:
        return '监控：休市'

    hour = now.hour
    if hour < 9 or (11 < hour < 13) or hour >= 15:
        return f'监控：非交易时段 ({now.strftime("%H:%M")})'

    output = []

    # 1. 大盘概况
    market = get_market()
    index = market.get_index_snapshot()
    if index.get('sh'):
        output.append(f"上证 {index['sh']['price']} ({index['sh']['change_pct']:+.2f}%)")

    # 2. 初筛
    prescreener = get_prescreener()
    prescreen_results = prescreener.prescreen()
    if prescreen_results:
        output.append(f"\n初筛 {len(prescreen_results)}只:")
        for s in prescreen_results[:5]:
            output.append(f"  {s['name']}({s['code']}) 评分{s['score']} {' '.join(s['reasons'][:2])}")
    else:
        output.append("\n初筛：无结果")

    # 3. 精筛（只对前10只）
    if prescreen_results:
        deep = get_deep_screener()
        deep_results = deep.deep_scan(prescreen_results[:10])
        output.append(f"\n精筛TOP5:")
        for r in deep_results[:5]:
            output.append(f"  {r['name']}({r['code']}) 综合{r['score']} [技术{r['tech_score']}/资金{r['fund_score']}]")

    # 4. 持仓预警
    pool = get_pool()
    holdings = pool.get_holdings()
    if holdings:
        output.append(f"\n持仓 {len(holdings)}只:")
        for p in holdings:
            pool.update_price(p['id'], p['current_price'])
            warn = "⚠️" if p['pnl_pct'] < -5 else "✅" if p['pnl_pct'] > 5 else "➖"
            output.append(f"  {warn} {p['name']}({p['code']}) {p['pnl_pct']:+.2f}% [止损{p['stop_loss']}]")

    return '\n'.join(output)


if __name__ == '__main__':
    result = run_monitor()
    print(result)
