# push/wechat.py — 微信推送适配层

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PUSH


class WechatPusher:
    """微信消息推送"""

    def send_text(self, text):
        """发送纯文本消息到微信
        实际通过cron job的delivery announce机制推送
        这个类提供消息格式化
        """
        return {'ok': True, 'message': text}

    def format_alert(self, title, content):
        """格式化预警消息"""
        return f"【{title}】\n{content}"

    def format_report(self, title, sections):
        """格式化报告（多段落）"""
        lines = [f"📊 {title}"]
        for section_name, section_content in sections:
            lines.append(f"\n📌 {section_name}")
            lines.append(section_content)
        return '\n'.join(lines)


_pusher = None
def get_pusher():
    global _pusher
    if _pusher is None:
        _pusher = WechatPusher()
    return _pusher
