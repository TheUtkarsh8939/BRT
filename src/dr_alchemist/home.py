from . import db
from .globals import client


def publish_home(user_id, view):
    client.views_publish(user_id=user_id, view=view)


def not_user():
    return {
        "type": "home",
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "The Great Alchemizer",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "DM *The Great Alchemizer* to open a support ticket.",
                },
            },
        ],
    }


def show_home():
    return {
        "type": "home",
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "The Great Alchemizer Home",
                    "emoji": True,
                },
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*Tickets*"},
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"Open: {db.count_tickets('open')}\n"
                        f"Closed: {db.count_tickets('closed')}\n"
                        f"Avg Close Time: {db.avg_close_time('all')}"
                    ),
                },
            },
        ],
    }
