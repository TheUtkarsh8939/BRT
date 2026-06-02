import os

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, join_room

from .cache import cache
from .globals import (
    API_KEY,
    CLOSED_TICKET_REACTION,
    MACROS,
    REPLY_DISPLAY_PREFIX,
    STAFF_CHANNEL,
    client,
)
from . import db

app = Flask(__name__)
CORS(app, origins="*", supports_credentials=True)

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    path="/ws/socket.io",
    async_mode="threading",
    engineio_logger=False,
    logger=False,
)


@app.before_request
def require_api_key():
    if request.headers.get("X-API-Key") != API_KEY and request.path not in [
        "/health",
        "/ticket/assigned",
        "/macros",
    ]:
        return jsonify({"error": "Unauthed"}), 401


@app.get("/health")
def health():
    return jsonify({"ok": True, "bot": "alive"})


@app.get("/macros")
def get_macros():
    return jsonify(MACROS)


@app.post("/ws/notify")
def ws_notify():
    data = request.json or {}
    ticket_id = data.get("ticketId")
    if ticket_id:
        socketio.emit("new_message", {"ticketId": ticket_id}, room=f"ticket-{ticket_id}")
    return jsonify({"ok": True})


@app.post("/bridge/send-reply")
def bridge_send_reply():
    data = request.json or {}
    ticket_id = data.get("ticketId")
    staff_name = data.get("staffName", "Staff")
    staff_avatar = data.get("staffAvatar")
    message = data.get("message", "")
    send_to_user = data.get("sendToUser", False)
    user_thread_ts = data.get("userThreadTs")
    staff_thread_ts = data.get("staffThreadTs")
    user_channel_id = data.get("userChannelId")
    files = data.get("files", [])

    if not ticket_id or not staff_thread_ts:
        return jsonify({"ok": False, "error": "missing fields"}), 400

    ticket = db.get_ticket(ticket_id)
    if ticket:
        user_thread_ts = user_thread_ts or ticket.get("user_thread_ts")
        staff_thread_ts = staff_thread_ts or ticket.get("staff_thread_ts")
        user_channel_id = user_channel_id or ticket.get("user_channel_id")

    try:
        blocks = []
        if message:
            blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": message}})
        for file in files:
            if file.get("mimetype", "").startswith("image/"):
                blocks.append(
                    {"type": "image", "image_url": file["url"], "alt_text": file.get("name", "file")}
                )
            else:
                blocks.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"<{file['url']}|{file.get('name', 'file')}>",
                        },
                    }
                )

        fallback = message or (files[0]["name"] if files else "attachment")

        if send_to_user and user_thread_ts and user_channel_id:
            client.chat_postMessage(
                channel=user_channel_id,
                thread_ts=user_thread_ts,
                blocks=blocks,
                text=fallback,
                username=f"{REPLY_DISPLAY_PREFIX}{staff_name}",
                icon_url=staff_avatar,
            )

        prefix = "[→user] " if send_to_user else ""
        client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=staff_thread_ts,
            blocks=blocks,
            text=f"{prefix}{fallback}",
            username=staff_name,
            icon_url=staff_avatar,
        )

        socketio.emit("new_message", {"ticketId": ticket_id}, room=f"ticket-{ticket_id}")
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    return jsonify({"ok": True})


@app.post("/bridge/close-ticket")
def bridge_close_ticket():
    data = request.json or {}
    ticket_id = data.get("ticketId")
    user_thread_ts = data.get("userThreadTs")
    staff_thread_ts = data.get("staffThreadTs")
    user_channel_id = data.get("userChannelId")
    staff_name = data.get("staffName", "Staff")

    if not ticket_id or not staff_thread_ts:
        return jsonify({"ok": False, "error": "missing fields"}), 400

    ticket = db.get_ticket(ticket_id)
    if ticket:
        user_thread_ts = user_thread_ts or ticket.get("user_thread_ts")
        staff_thread_ts = staff_thread_ts or ticket.get("staff_thread_ts")
        user_channel_id = user_channel_id or ticket.get("user_channel_id")

    try:
        cache.close_ticket(ticket_id)
    except Exception:
        pass

    try:
        resp = client.chat_postMessage(
            channel=STAFF_CHANNEL,
            thread_ts=staff_thread_ts,
            text=f"ticket #{ticket_id} was closed by {staff_name} from the dashboard",
        )
        db.save_message(
            ticket_id,
            "BOT",
            "The Great Alchemizer",
            None,
            f"ticket #{ticket_id} closed by {staff_name}",
            True,
            None,
            staff_ts=resp["ts"],
        )
        if user_thread_ts and user_channel_id:
            client.chat_postMessage(
                channel=user_channel_id,
                thread_ts=user_thread_ts,
                text="This ticket was marked as resolved. If you still have a question, please start a new DM.",
            )
        client.reactions_add(
            channel=STAFF_CHANNEL,
            timestamp=staff_thread_ts,
            name=CLOSED_TICKET_REACTION,
        )
        if user_thread_ts and user_channel_id:
            client.reactions_add(
                channel=user_channel_id,
                timestamp=user_thread_ts,
                name=CLOSED_TICKET_REACTION,
            )
    except Exception:
        pass

    socketio.emit("ticket_updated", {"ticketId": ticket_id}, room=f"ticket-{ticket_id}")
    return jsonify({"ok": True})


@app.post("/ticket/assigned")
def ticket_assigned():
    data = request.json or {}
    ticket_id = data.get("ticketId")
    staff_thread_ts = data.get("staffThreadTs")
    assigned_to = data.get("assignees", [])
    removed = data.get("removed", [])

    if not ticket_id or not staff_thread_ts:
        return jsonify({"ok": True})

    try:
        if assigned_to:
            names = ", ".join(f"<@{uid}>" for uid in assigned_to)
            resp = client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=staff_thread_ts,
                text=f"ticket #{ticket_id} assigned to {names}",
            )
            db.save_message(
                ticket_id,
                "BOT",
                "The Great Alchemizer",
                None,
                f"ticket #{ticket_id} assigned to {names}",
                True,
                None,
                staff_ts=resp["ts"],
            )
        if removed:
            names = ", ".join(f"<@{uid}>" for uid in removed)
            resp = client.chat_postMessage(
                channel=STAFF_CHANNEL,
                thread_ts=staff_thread_ts,
                text=f"{names} unassigned from ticket #{ticket_id}",
            )
            db.save_message(
                ticket_id,
                "BOT",
                "The Great Alchemizer",
                None,
                f"{names} unassigned from ticket #{ticket_id}",
                True,
                None,
                staff_ts=resp["ts"],
            )
    except Exception:
        pass

    socketio.emit("ticket_updated", {"ticketId": ticket_id}, room=f"ticket-{ticket_id}")
    return jsonify({"ok": True})


@socketio.on("join_ticket")
def on_join(data):
    ticket_id = data.get("ticketId")
    if ticket_id:
        tid = str(ticket_id).replace("sw-", "")
        join_room(f"ticket-{tid}")


def run_server():
    socketio.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "45100")),
        debug=False,
        use_reloader=False,
        allow_unsafe_werkzeug=True,
    )
