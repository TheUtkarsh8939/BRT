import json
import os
import tempfile
import time

import requests

from . import db
from . import msg_blocks
from .cache import cache
from .globals import (
    ACK_MESSAGE,
    API_KEY,
    BOT_TOKEN,
    BOT_URL,
    CLOSED_MESSAGE,
    CLOSED_TICKET_REACTION,
    MACROS,
    MESSAGE_NOT_RECEIVED,
    OPEN_TICKET_REACTION,
    RELAY_STAFF_REACTION,
    RELAY_USER_REACTION,
    RESOLVE_MESSAGES,
    STAFF_CHANNEL,
    client,
)
from .helpers import format_display_name, get_user_info


def _add_reaction(channel, timestamp, reaction_name):
    if not reaction_name or not channel or not timestamp:
        return
    try:
        client.reactions_add(
            channel=channel,
            timestamp=timestamp,
            name=reaction_name,
        )
    except Exception:
        pass


def send_files(event, dest_channel, dest_ts):
    files = event.get("files") or []
    results = []

    for file in files:
        url = file.get("url_private_download") or file.get("url_private")
        if not url:
            continue

        name = file.get("name") or "file"
        suffix = f".{name.split('.')[-1]}" if "." in name else ""
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(suffix=suffix)
            with requests.get(
                url,
                headers={"Authorization": f"Bearer {BOT_TOKEN}"},
                stream=True,
                timeout=30,
            ) as resp:
                resp.raise_for_status()
                with os.fdopen(fd, "wb") as handle:
                    for chunk in resp.iter_content(chunk_size=8192):
                        handle.write(chunk)

            up = client.files_upload_v2(
                channel=dest_channel,
                thread_ts=dest_ts,
                filename=name,
                file=tmp_path,
            )
            new_ts = None
            file_id = up.get("file", {}).get("id")
            if file_id:
                time.sleep(2)
                info = client.files_info(file=file_id)
                shares = info.get("file", {}).get("shares", {})
                for visibility in ("public", "private"):
                    chan_dict = shares.get(visibility, {})
                    if dest_channel in chan_dict:
                        new_ts = chan_dict[dest_channel][0]["ts"]
                        break
            results.append(new_ts)
        except Exception as exc:
            print(f"file upload failed: {exc}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception as exc:
                    print(f"file cleanup failed: {exc}")

    return results


def _file_info_list(event):
    files = event.get("files") or []
    file_info = []
    for file in files:
        file_info.append(
            {
                "name": file.get("name"),
                "url": file.get("url_private"),
                "mimetype": file.get("mimetype"),
                "size": file.get("size"),
            }
        )
    return file_info


def handle_staff_reply(event):
    thread = event.get("thread_ts")
    if not thread:
        return

    ticket = cache.find_ticket_by_ts(thread)
    if not ticket:
        return

    text = event.get("text", "")
    files = event.get("files", [])
    if not text and not files:
        return

    user_id = event["user"]
    user_info = get_user_info(client, user_id)
    staff_name = user_info["username"] if user_info else "Staff"
    staff_avatar = user_info["pfp"] if user_info else None
    reply_name = format_display_name(user_id, staff_name)

    if text.startswith("?"):
        if ticket.get("status") == "closed":
            client.chat_postEphemeral(
                channel=STAFF_CHANNEL,
                thread_ts=ticket["staffThreadTs"],
                user=user_id,
                text=MESSAGE_NOT_RECEIVED,
            )
            return

        clean_text = text[1:].strip()
        file_info = []
        dest_ts = ticket["userThreadTs"]

        uploaded = []
        if files:
            uploaded = send_files(event, ticket["userChannelId"], dest_ts)

        if clean_text:
            resp = client.chat_postMessage(
                channel=ticket["userChannelId"],
                thread_ts=ticket["userThreadTs"],
                text=clean_text,
                username=reply_name,
                icon_url=staff_avatar,
            )
            dest_ts = resp["ts"]

        if files:
            file_info = _file_info_list(event)

        db.save_message(
            ticket["id"],
            user_id,
            reply_name,
            staff_avatar,
            clean_text,
            True,
            file_info if file_info else None,
            user_ts=dest_ts,
            staff_ts=event.get("ts"),
        )
        ping_ws(ticket["id"])
        _add_reaction(STAFF_CHANNEL, event.get("ts"), RELAY_STAFF_REACTION)

        if not files:
            client.chat_postEphemeral(
                channel=STAFF_CHANNEL,
                user=user_id,
                thread_ts=thread,
                text="Message sent.",
                blocks=[
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": "Message sent."},
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Delete message"},
                                "style": "danger",
                                "value": json.dumps(
                                    {"ts": dest_ts, "channel": ticket["userChannelId"]}
                                ),
                                "action_id": "delete_message",
                            },
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Edit message"},
                                "value": json.dumps(
                                    {"ts": dest_ts, "channel": ticket["userChannelId"]}
                                ),
                                "action_id": "edit_message",
                            },
                        ],
                    },
                ],
            )
        else:
            filtered = [ts for ts in uploaded if ts]
            client.chat_postEphemeral(
                channel=STAFF_CHANNEL,
                user=user_id,
                thread_ts=thread,
                text="Attachments sent.",
                blocks=[
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": "Attachments sent."},
                        "accessory": {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Delete Attachments"},
                            "style": "danger",
                            "value": json.dumps(
                                {"ts": filtered, "channel": ticket["userChannelId"]}
                            ),
                            "action_id": "delete_message",
                        },
                    }
                ],
            )
        return

    if text.strip().lower().startswith("!"):
        clean_text = text.strip()[1:].strip().lower()

        if clean_text in ("resolve", "close"):
            if ticket.get("status") != "open":
                return
            cache.close_ticket(ticket["id"])
            cache.claim_ticket(ticket["id"], user_id)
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
            client.chat_postMessage(
                channel=ticket["userChannelId"],
                thread_ts=ticket["userThreadTs"],
                text="Feedback form!",
                blocks=msg_blocks.feedback_message(json.dumps(ticket["id"])),
                username="Beest Review Team Feedback",
            )
            db.save_message(
                ticket["id"],
                "BOT",
                "Beest Review Team",
                None,
                f"ticket closed by <@{user_id}>",
                True,
                None,
                staff_ts=event.get("ts"),
            )
            ping_ws(ticket["id"])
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
            except Exception as exc:
                print(f"Failed to remove open ticket reaction: {exc}")
            return

        if clean_text == "reopen":
            cache.open_ticket(ticket["id"])
            client.chat_postMessage(
                channel=ticket["userChannelId"],
                thread_ts=ticket["userThreadTs"],
                text=f"This ticket was reopened by <@{user_id}>.",
            )
            client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=ticket["staffThreadTs"],
                text=f"<@{user_id}> reopened this ticket.",
            )
            client.reactions_add(
                channel=STAFF_CHANNEL,
                timestamp=ticket["staffThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
            client.reactions_add(
                channel=ticket["userChannelId"],
                timestamp=ticket["userThreadTs"],
                name=OPEN_TICKET_REACTION,
            )
            try:
                client.reactions_remove(
                    channel=STAFF_CHANNEL,
                    timestamp=ticket["staffThreadTs"],
                    name=CLOSED_TICKET_REACTION,
                )
                client.reactions_remove(
                    channel=ticket["userChannelId"],
                    timestamp=ticket["userThreadTs"],
                    name=CLOSED_TICKET_REACTION,
                )
            except Exception as exc:
                print(f"Failed to remove closed ticket reaction: {exc}")
            return

        if clean_text in MACROS:
            if ticket.get("status") == "closed":
                client.chat_postEphemeral(
                    channel=STAFF_CHANNEL,
                    thread_ts=ticket["staffThreadTs"],
                    user=user_id,
                    text=MESSAGE_NOT_RECEIVED,
                )
                return

            resp = client.chat_postMessage(
                channel=ticket["userChannelId"],
                thread_ts=ticket["userThreadTs"],
                text=MACROS[clean_text],
                username=reply_name,
                icon_url=staff_avatar,
            )
            db.save_message(
                ticket["id"],
                user_id,
                reply_name,
                staff_avatar,
                MACROS[clean_text],
                True,
                None,
                user_ts=resp["ts"],
                staff_ts=event.get("ts"),
            )
            ping_ws(ticket["id"])
            _add_reaction(STAFF_CHANNEL, event.get("ts"), RELAY_STAFF_REACTION)
        return

    file_info = _file_info_list(event) if files else None
    db.save_message(
        ticket["id"],
        user_id,
        staff_name,
        staff_avatar,
        text,
        True,
        file_info,
        staff_ts=event.get("ts"),
    )
    ping_ws(ticket["id"])


def handle_user_reply(event):
    if not event.get("thread_ts"):
        return False

    text = event.get("text", "")
    files = event.get("files", [])
    if not text and not files:
        return True

    ticket = cache.find_ticket_by_ts(event["thread_ts"])
    if not ticket:
        return False

    if ticket.get("status") == "closed":
        client.chat_postMessage(
            channel=ticket["userChannelId"],
            thread_ts=ticket["userThreadTs"],
            text=CLOSED_MESSAGE,
        )
        return True

    user_id = event["user"]
    user_info = get_user_info(client, user_id)
    user_name = user_info["username"] if user_info else "User"
    user_avatar = user_info["pfp"] if user_info else None

    staff_resp = None
    if text:
        staff_resp = client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=ticket["staffThreadTs"],
            text=text,
            username=user_name,
            icon_url=user_avatar,
        )

    if files:
        send_files(event, STAFF_CHANNEL, ticket["staffThreadTs"])

    file_info = _file_info_list(event) if files else None
    db.save_message(
        ticket["id"],
        user_id,
        user_name,
        user_avatar,
        text or "",
        False,
        file_info,
        user_ts=event.get("ts"),
        staff_ts=staff_resp["ts"] if staff_resp else None,
    )
    ping_ws(ticket["id"])
    _add_reaction(event.get("channel"), event.get("ts"), RELAY_USER_REACTION)
    return True

def escape_pings(text):
    return text.replace("@", "@\u200b")
def create_ticket(event):
    user_id = event["user"]
    text = event.get("text", "")
    text = escape_pings(text)
    files = event.get("files", [])

    if not text and not files:
        return

    user_info = get_user_info(client, user_id)
    user_name = user_info["username"] if user_info else "User"
    user_avatar = user_info["pfp"] if user_info else None

    user_thread_link = ""
    try:
        link_resp = client.chat_getPermalink(
            channel=event["channel"], message_ts=event["ts"]
        )
        user_thread_link = link_resp.get("permalink")
    except Exception as exc:
        print(f"Failed to get DM link: {exc}")

    staff_msg = client.chat_postMessage(
        channel=STAFF_CHANNEL,
        text=text or "Attachment",
        username=user_name,
        icon_url=user_avatar,
        blocks=[
            {"type": "section", "text": {"type": "mrkdwn", "text": text or "_(attachment only)_"}},
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"<@{user_id}> | <{user_thread_link}|dm thread>"
                        if user_thread_link
                        else f"<@{user_id}>",
                    }
                ],
            },
        ],
    )

    if files:
        send_files(event, STAFF_CHANNEL, staff_msg["ts"])

    ticket_id = db.save_ticket(
        user_id,
        user_name,
        user_avatar,
        text or "attachment",
        event["ts"],
        staff_msg["ts"],
        event["channel"],
        STAFF_CHANNEL,
    )

    if ticket_id:
        client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=staff_msg["ts"],
            text="New ticket!",
            blocks=[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"New ticket!"},
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Resolve Ticket"},
                        "style": "primary",
                        "value": str(ticket_id),
                        "action_id": "resolve_ticket",
                    },
                },
            ],
        )

        client.chat_postMessage(
            channel=event["channel"],
            thread_ts=event["ts"],
            text=ACK_MESSAGE,
            blocks=[
                {"type": "section", "text": {"type": "mrkdwn", "text": ACK_MESSAGE}},
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Resolve Ticket"},
                            "style": "primary",
                            "value": str(ticket_id),
                            "action_id": "resolve_ticket",
                        }
                    ],
                },
            ],
        )

        client.reactions_add(
            channel=STAFF_CHANNEL,
            timestamp=staff_msg["ts"],
            name=OPEN_TICKET_REACTION,
        )
        client.reactions_add(
            channel=event["channel"],
            timestamp=event["ts"],
            name=OPEN_TICKET_REACTION,
        )

        db.save_message(
            ticket_id,
            user_id,
            user_name,
            user_avatar,
            text or "",
            False,
            _file_info_list(event) if files else None,
            user_ts=event["ts"],
            staff_ts=staff_msg["ts"],
        )
        ping_ws(ticket_id)


def edit_message(event):
    previous = event.get("previous_message") or {}
    message = event.get("message") or {}
    message_ts = previous.get("ts")
    new_text = message.get("text") or ""
    if not message_ts:
        return

    ticket = cache.find_ticket_by_ts(message_ts)
    if new_text == "This message was deleted.":
        if ticket:
            resp = client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=ticket["staffThreadTs"],
                text="User deleted the ticket header message. Avoid replying to this thread.",
            )
            db.save_message(
                ticket["id"],
                "BOT",
                "Beest Review Team",
                None,
                "User deleted the ticket header message.",
                True,
                None,
                staff_ts=resp["ts"],
            )
        return

    if message.get("thread_ts") == message.get("ts") and ticket:
        user_thread_link = ""
        try:
            user_thread_link_resp = client.chat_getPermalink(
                channel=ticket["userChannelId"], message_ts=message_ts
            )
            user_thread_link = user_thread_link_resp.get("permalink")
        except Exception:
            user_thread_link = ""
        try:
            context = (
                f"<@{ticket['userId']}> | <{user_thread_link}|dm thread>"
                if user_thread_link
                else f"<@{ticket['userId']}>"
            )
            client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=ticket["staffThreadTs"],
                text=f"Message updated to: {new_text}",
                blocks=[
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": f"Message updated to: {new_text}"},
                    },
                    {
                        "type": "context",
                        "elements": [
                            {"type": "mrkdwn", "text": context}
                        ],
                    },
                ],
            )
        except Exception as exc:
            print(f"Failed to post update notice: {exc}")
        db.edit_message_by_user_ts(message_ts, new_text)
        return

    dest_message_ts = db.get_staff_ts_for_user_ts(message_ts)
    if dest_message_ts:
        try:
            client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=dest_message_ts,
                text=f"Message updated to: {new_text}",
            )
        except Exception as exc:
            print(f"Failed to post update notice: {exc}")
        db.edit_message_by_user_ts(message_ts, new_text)


def ping_ws(ticket_id):
    if not API_KEY:
        return
    try:
        requests.post(
            f"{BOT_URL}/ws/notify",
            json={"ticketId": ticket_id},
            headers={"X-API-Key": API_KEY},
            timeout=0.5,
        )
    except Exception as exc:
        print(f"Failed to ping ws ticket: {exc}")
