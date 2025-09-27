from datetime import datetime

from .storage import MessageRepository


def build_daily_summary(repo: MessageRepository, hours: int = 24) -> str:
    rows = repo.recent_summary(hours=hours)
    if not rows:
        return "过去 24 小时无命中消息。"

    lines = ["过去 24 小时命中统计:"]
    for conversation, count in rows:
        lines.append(f"- {conversation}: {count} 条")
    lines.append(f"\n生成时间: {datetime.now():%Y-%m-%d %H:%M}")
    return "\n".join(lines)
