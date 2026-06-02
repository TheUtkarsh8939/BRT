import time
import schedule

from . import db
from .globals import REMINDERS_CHANNEL, STAFF_CHANNEL, client

scheduler = schedule.Scheduler()


def _format_date(dt, fallback="Unknown"):
    if not dt:
        return fallback
    try:
        return dt.strftime("%b %-d")
    except Exception:
        return dt.strftime("%b %d").replace(" 0", " ")


def _ticket_blocks(stats):
    leaderboard_lines = []
    for i, user in enumerate(stats["leaderboard"], 1):
        leaderboard_lines.append(f"{i}. <@{user['slack_id']}> - {user['count']} closed")
    leaderboard_text = "\n".join(leaderboard_lines) if leaderboard_lines else "No closures today."

    display_tickets = stats["old_tickets"][:7]
    ticket_lines = []
    for i, ticket in enumerate(display_tickets, 1):
        created_str = _format_date(ticket.get("created_at"))
        last_reply_str = _format_date(ticket.get("last_reply"), fallback=created_str)
        preview = (ticket.get("question") or "").replace("\n", " ")
        preview = preview[:50] + "..." if len(preview) > 50 else preview
        thread_ts = ticket.get("staff_thread_ts") or ""
        ts_str = thread_ts.replace(".", "") if thread_ts else ""
        ticket_url = f"https://slack.com/archives/{STAFF_CHANNEL}/p{ts_str}" if ts_str else "No link"
        ticket_lines.append(
            f"{i}. <{ticket_url}|{preview}> (created {created_str}, last reply {last_reply_str})"
        )

    remaining = len(stats["old_tickets"]) - len(display_tickets)
    if remaining > 0:
        ticket_lines.append(f"_(plus {remaining} more)_")
    tickets_text = "\n".join(ticket_lines) if ticket_lines else "No old tickets right now."

    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "Tickets check-in",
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
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Old tickets*\n{tickets_text}",
            },
        },
    ]


def check_unresolved_tickets():
    if not REMINDERS_CHANNEL:
        return
    stats = db.get_daily_ticket_stats()
    if not stats:
        return
    client.chat_postMessage(
        channel=REMINDERS_CHANNEL,
        text="Daily ticket check-in",
        blocks=_ticket_blocks(stats),
        unfurl_links=False,
        unfurl_media=False,
    )


def alerts_loop():
    scheduler.every().day.at("11:00", "UTC").do(check_unresolved_tickets)
    while True:
        scheduler.run_pending()
        time.sleep(30)
