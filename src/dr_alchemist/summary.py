import time
import schedule

from . import db
from .globals import REMINDERS_CHANNEL, client

scheduler = schedule.Scheduler()


def message_blocks():
    stats = db.get_daily_ticket_stats()
    if not stats:
        return []

    leaderboard_lines = []
    for i, user in enumerate(stats["leaderboard"], 1):
        leaderboard_lines.append(f"{i}. <@{user['slack_id']}> - {user['count']} closed")
    leaderboard_text = "\n".join(leaderboard_lines) if leaderboard_lines else "No closures today."

    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "Daily ticket summary",
                "emoji": True,
            },
        },
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"Opened (24h): {stats['opened_24h']}\n"
                    f"Closed (24h): {stats['closed_24h']}\n"
                    f"Open total: {stats['total_open']}"
                ),
            },
        },
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Top closers*\n{leaderboard_text}",
            },
        },
    ]


def send_reminder():
    if not REMINDERS_CHANNEL:
        return
    blocks = message_blocks()
    if not blocks:
        return
    client.chat_postMessage(
        channel=REMINDERS_CHANNEL,
        text="Daily summary",
        blocks=blocks,
    )


def reminders_loop():
    scheduler.every().day.at("00:00", "US/Eastern").do(send_reminder)
    while True:
        scheduler.run_pending()
        time.sleep(30)
