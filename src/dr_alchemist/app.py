import json
import logging
import threading

from . import helpers
from . import home
from . import msg_blocks
from . import relay
from .cache import cache
from .globals import (
    ADMINS,
    APP_TOKEN,
    BOT_TOKEN,
    ALREADY_CLAIMED,
    CANNOT_CLOSE_OWN,
    OPEN_TICKET_REACTION,
    RESOLVE_MESSAGES,
    STAFF_CHANNEL,
    TICKET_CLAIMED,
    USER_CLOSED_MESSAGE,
    SIGNING_SECRET,
    CLOSED_TICKET_REACTION,
)
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from . import alerts
from . import api
from . import db
from . import summary

logging.basicConfig(level=logging.INFO)

if not BOT_TOKEN or not APP_TOKEN or not SIGNING_SECRET:
    raise ValueError("Missing Slack credentials in environment")

slack_app = App(
    token=BOT_TOKEN,
    signing_secret=SIGNING_SECRET,
    process_before_response=True,
)

seen = set()
MAX_SEEN = 1000


def seen_already(event_id):
    if not event_id:
        return False
    if event_id in seen:
        return True
    seen.add(event_id)
    if len(seen) > MAX_SEEN:
        seen.pop()
    return False


@slack_app.event("message")
def msg(event):
    if event.get("bot_id"):
        return

    if seen_already(event.get("client_msg_id") or event.get("event_ts")):
        return

    subtype = event.get("subtype")
    if subtype and subtype not in [
        "file_share",
        "message_changed",
        "thread_broadcast",
        "message_deleted",
    ]:
        return

    if subtype == "message_changed" and event.get("channel_type") == "im":
        relay.edit_message(event)
        return

    if event.get("channel_type") == "im":
        if relay.handle_user_reply(event):
            return
        relay.create_ticket(event)
        return

    if event.get("channel") == STAFF_CHANNEL:
        relay.handle_staff_reply(event)


@slack_app.event("app_home_opened")
def render_home(event):
    user_id = event.get("user")
    if not user_id:
        return
    if helpers.is_staff(user_id):
        home.publish_home(user_id, home.show_home())
    else:
        home.publish_home(user_id, home.not_user())


@slack_app.action("delete_message")
def delete_message(ack, body, client, respond):
    ack()
    payload = json.loads(body["actions"][0]["value"])
    message_ts = payload.get("ts")
    channel = payload.get("channel")
    if not channel:
        respond("Missing channel")
        return
    if isinstance(message_ts, list):
        for ts in message_ts:
            if ts:
                client.chat_delete(channel=channel, ts=ts)
        respond("Attachments deleted")
        return
    if message_ts:
        client.chat_delete(channel=channel, ts=message_ts)
        respond("Deleted message")


@slack_app.action("edit_message")
def edit_message(ack, body, client):
    ack()
    payload = json.loads(body["actions"][0]["value"])
    helpers.show_edit_modal(client, body, payload)


@slack_app.action("resolve_ticket")
def resolve_ticket(ack, body, client):
    ack()
    ticket_id = int(json.loads(body["actions"][0]["value"]))
    ticket = cache.get_ticket_by_id(ticket_id)
    if not ticket:
        return
    user_id = body["user"]["id"]
    is_admin = helpers.is_admin(user_id)
    is_staff = helpers.is_staff(user_id)

    if is_staff and ticket["status"] == "open" and (user_id != ticket["userId"] or is_admin):
        cache.close_ticket(ticket_id)
        cache.claim_ticket(ticket_id, user_id)
        client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            text=RESOLVE_MESSAGES["staff"].replace("(user_id)", user_id),
        )
        client.chat_postMessage(
            channel=ticket["userChannelId"],
            thread_ts=ticket["userThreadTs"],
            text=RESOLVE_MESSAGES["user"],
        )
        client.reactions_add(
            channel=STAFF_CHANNEL,
            timestamp=ticket["staffThreadTs"],
              name=CLOSED_TICKET_REACTION,
        )
        client.reactions_add(
            channel=ticket["userChannelId"],
            timestamp=ticket["userThreadTs"],
              name=CLOSED_TICKET_REACTION,
        )
        try:
            client.reactions_remove(
                channel=STAFF_CHANNEL,
                timestamp=ticket["staffThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
            client.reactions_remove(
                channel=ticket["userChannelId"],
                timestamp=ticket["userThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
        except Exception:
            pass
        client.chat_postMessage(
            channel=ticket["userChannelId"],
            thread_ts=ticket["userThreadTs"],
            text="Feedback form!",
            blocks=msg_blocks.feedback_message(json.dumps(ticket_id)),
            username="The Great Alchemizer Feedback",
        )
        db.save_message(
            ticket_id,
            "BOT",
            "The Great Alchemizer",
            None,
            f"ticket closed by <@{user_id}>",
            True,
            None,
            staff_ts=body.get("message", {}).get("ts"),
        )
        return

    if user_id == ticket["userId"] and ticket["status"] == "open" and not is_staff:
        cache.close_ticket(ticket_id)
        client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            text=RESOLVE_MESSAGES["staff"].replace("(user_id)", user_id),
        )
        client.chat_postMessage(
            channel=ticket["userChannelId"],
            thread_ts=ticket["userThreadTs"],
            text=RESOLVE_MESSAGES["user"],
        )
        client.reactions_add(
            channel=STAFF_CHANNEL,
            timestamp=ticket["staffThreadTs"],
              name=CLOSED_TICKET_REACTION,
        )
        client.reactions_add(
            channel=ticket["userChannelId"],
            timestamp=ticket["userThreadTs"],
              name=CLOSED_TICKET_REACTION,
        )
        try:
            client.reactions_remove(
                channel=STAFF_CHANNEL,
                timestamp=ticket["staffThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
            client.reactions_remove(
                channel=ticket["userChannelId"],
                timestamp=ticket["userThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
        except Exception:
            pass
        client.chat_postMessage(
            channel=ticket["userChannelId"],
            thread_ts=ticket["userThreadTs"],
            text="Feedback form!",
            blocks=msg_blocks.feedback_message(json.dumps(ticket_id)),
            username="The Great Alchemizer Feedback",
        )
        db.save_message(
            ticket_id,
            "BOT",
            "The Great Alchemizer",
            None,
            f"ticket closed by <@{user_id}>",
            True,
            None,
            staff_ts=body.get("message", {}).get("ts"),
        )
        client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            text=USER_CLOSED_MESSAGE,
            blocks=[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": USER_CLOSED_MESSAGE},
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Claim Ticket"},
                        "style": "primary",
                        "value": str(ticket_id),
                        "action_id": "claim_ticket",
                    },
                },
            ],
        )
        return

    if is_staff and user_id == ticket["userId"] and not is_admin:
        client.chat_postEphemeral(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            user=user_id,
            text=CANNOT_CLOSE_OWN,
        )
        return

    helpers.show_unauthorized_close(client, body, "closing")


@slack_app.action("submit_feedback")
def submit_feedback(ack, body, client):
    ack()
    ticket_id = int(json.loads(body["actions"][0]["value"]))
    ticket = cache.get_ticket_by_id(ticket_id)
    if not ticket:
        return
    user_id = body["user"]["id"]
    if ticket["userId"] != user_id or cache.get_feedback(ticket_id):
        helpers.show_unauthorized_close(client, body, "feedback")
    else:
        helpers.show_feedback_modal(client, body, ticket_id)


@slack_app.action("claim_ticket")
def claim_ticket(ack, body, client):
    ack()
    ticket_id = int(json.loads(body["actions"][0]["value"]))
    ticket = cache.get_ticket_by_id(ticket_id)
    if not ticket:
        return
    user_id = body["user"]["id"]
    if cache.is_ticket_claimed(ticket_id):
        client.chat_postEphemeral(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            user=user_id,
            text=ALREADY_CLAIMED.replace("(user_id)", ticket["closedBy"] or "unknown"),
        )
        return
    cache.claim_ticket(ticket_id, user_id)
    client.chat_postMessage(
        channel=STAFF_CHANNEL,
        thread_ts=ticket["staffThreadTs"],
        text=TICKET_CLAIMED.replace("(user_id)", user_id),
    )


@slack_app.action("modify_votes")
def modify_votes(ack, body, client):
    ack()
    user_id = body["user"]["id"]
    payload = json.loads(body["actions"][0]["value"])
    meta_message_ts = payload["meta_ts"]
    delta = payload["direction"]
    result = cache.add_vote(meta_message_ts, user_id, delta)
    if result is False or result is None:
        return
    meta = cache.get_meta_by_meta_ts(meta_message_ts)
    if not meta:
        return
    client.chat_update(
        channel=helpers.get_meta_channel(),
        ts=meta["votes_message_ts"],
        blocks=msg_blocks.meta_votes_message(result, meta_message_ts),
        text="Vote on this meta",
    )


@slack_app.action("delete_meta")
def delete_meta(ack, body, client):
    ack()
    user_id = body["user"]["id"]
    if user_id not in ADMINS:
        return
    meta_message_ts = body["actions"][0]["value"]
    meta = cache.get_meta_by_meta_ts(meta_message_ts)
    if meta:
        client.chat_delete(channel=helpers.get_meta_channel(), ts=meta["votes_message_ts"])
    client.chat_delete(channel=helpers.get_meta_channel(), ts=meta_message_ts)


@slack_app.view("edited_message")
def edited_message(ack, client, view):
    ack()
    payload = json.loads(view["private_metadata"])
    message_ts = payload["ts"]
    channel = payload["channel"]
    user_input = view["state"]["values"]["input_block"]["user_input"]["value"]
    client.chat_update(channel=channel, ts=message_ts, text=user_input)
    db.edit_message_by_user_ts(message_ts, user_input)


@slack_app.view("rating_form")
def rating_form(ack, view):
    ack()
    ticket_id = int(view["private_metadata"])
    rating = view["state"]["values"]["rating_block"]["number_input-action"]["value"]
    comment = view["state"]["values"]["comment_block"]["plain_text_input-action"]["value"]
    cache.save_feedback(ticket_id, rating, comment)


@slack_app.command("/metaalchemizer")
def meta_us(ack, client, respond, body):
    ack()
    user_id = body["user_id"]
    if helpers.is_meta_allowed(user_id):
        text = body["text"]
        meta_resp = client.chat_postMessage(
            channel=helpers.get_meta_channel(),
            blocks=msg_blocks.meta_message_blocks(text, user_id),
            text="The Great Alchemizer Meta",
            username="The Great Alchemizer Meta",
        )
        meta_ts = meta_resp["ts"]
        vote_resp = client.chat_postMessage(
            channel=helpers.get_meta_channel(),
            blocks=msg_blocks.meta_votes_message(0, meta_ts),
            text="Vote on this meta",
            username="The Great Alchemizer Meta",
            thread_ts=meta_ts,
        )
        cache.save_meta(text, meta_ts, vote_resp["ts"])
    else:
        respond("You are not staff.")


@slack_app.command("/alchemizer-status")
def alchemist_status(ack, respond, client):
    ack()
    open_count = db.count_tickets("open")
    closed_count = db.count_tickets("closed")
    open_tickets = db.get_open_tickets(5)

    lines = []
    for ticket in open_tickets:
        ticket_id = ticket["id"]
        preview = (ticket.get("question") or "attachment").replace("\n", " ")
        if len(preview) > 60:
            preview = preview[:57] + "..."

        link = None
        thread_ts = ticket.get("staff_thread_ts")
        if thread_ts:
            try:
                link_resp = client.chat_getPermalink(
                    channel=STAFF_CHANNEL,
                    message_ts=thread_ts,
                )
                link = link_resp.get("permalink")
            except Exception:
                link = None

        if link:
            lines.append(f"- <{link}|#{ticket_id}> {preview}")
        else:
            lines.append(f"- #{ticket_id} {preview}")

    summary = f"Open tickets: {open_count}\nClosed tickets: {closed_count}"
    if lines:
        summary += "\n\nOpen threads:\n" + "\n".join(lines)
    respond(summary)


@slack_app.command("/alchemizer-help")
def alchemist_help(ack, respond):
    ack()
    respond(
        """The Great Alchemizer usage:
- DM the bot to open a ticket.
- Staff replies: prefix with ? to send to the user.
- !resolve or !close to close a ticket.
- !reopen to reopen a ticket.
- !<macro> to send a configured macro.
- /alchemizer-status for open ticket summary.
- /metaalchemizer to post a meta thread (staff/admin only)."""
    )


def run_bot():
    handler = SocketModeHandler(slack_app, APP_TOKEN)
    handler.start()


def run():
    db.init_db()
    reminder_thread = threading.Thread(target=summary.reminders_loop, daemon=True)
    alerts_thread = threading.Thread(target=alerts.alerts_loop, daemon=True)
    api_thread = threading.Thread(target=api.run_server, daemon=True)

    reminder_thread.start()
    alerts_thread.start()
    api_thread.start()
    run_bot()


if __name__ == "__main__":
    run()
