# cron/daily.py — 盘前/盘后汇总（cron调用入口）

import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.market import get_market
from data.moneyflow import get_moneyflow
from data.board import get_board
from screening.pool import get_pool


def run_close():
    """收盘简报"""
    now = datetime.now()
    market = get_market()
    mf = get_moneyflow()
    board = get_board()
    pool = get_pool()

    sections = []

    # 大盘
    index = market.get_index_snapshot()
    sh = index.get('sh', {})
    sections.append(('大盘', f"上证 {sh.get('price', '-')} 点 ({sh.get('change_pct', 0):+.2f}%)"))

    # 板块排行
    hot = board.get_hot_boards(5)
    if hot:
        lines = []
        for b in hot:
            lines.append(f"{b['name']} 净流入{b['main_net']:.0f}万 ({b['change_pct']:+.2f}%)")
        sections.append(('热门板块', '\n'.join(lines)))

    # 持仓概况
    holdings = pool.get_holdings()
    if holdings:
        wins = sum(1 for p in holdings if p['pnl'] > 0)
        losses = sum(1 for p in holdings if p['pnl'] <= 0)
        total_pnl = sum(p['pnl'] for p in holdings)
        lines = [f"持仓{len(holdings)}只 盈利{wins}只 亏损{losses}只 总盈亏{total_pnl:+.2f}"]
        for p in holdings:
            lines.append(f"  {p['name']}({p['code']}) {p['pnl_pct']:+.2f}% 来源:{p['strategy_source']}")
        sections.append(('持仓概况', '\n'.join(lines)))

    stats = pool.get_statistics()
    sections.append(('累计统计', f"总交易{stats['total_trades']}笔 胜率{stats['win_rate']}% 总盈亏{stats['total_pnl']:+.2f}"))

    report_lines = [f"[QuantCore 收盘简报] ({now.strftime('%Y-%m-%d')})"]
    for title, content in sections:
        report_lines.append(f"\n【{title}】\n{content}")

    return '\n'.join(report_lines)


if __name__ == '__main__':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    print(run_close())
