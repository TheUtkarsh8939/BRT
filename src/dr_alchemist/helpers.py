import time

from slack_sdk.errors import SlackApiError

from . import views
from .globals import (
    ADMINS,
    ALCHEMIZERS,
    META_CHANNEL,
    STAFF_CHANNEL,
    client,
)

_USERGROUP_CACHE = {}
_USERGROUP_TTL_SECONDS = 300


def show_edit_modal(client, body, payload):
    client.views_open(trigger_id=body["trigger_id"], view=views.edit_message(payload))


def show_unauthorized_close(client, body, access):
    try:
        client.views_open(trigger_id=body["trigger_id"], view=views.show_unauthorized(access))
        return
    except SlackApiError:
        pass
    except Exception:
        pass

    channel_id = (body.get("channel") or {}).get("id")
    user_id = (body.get("user") or {}).get("id")
    thread_ts = (body.get("message") or {}).get("ts")
    if not thread_ts:
        thread_ts = (body.get("container") or {}).get("message_ts")

    if channel_id and user_id:
        text = (
            "You cannot close this ticket."
            if access == "closing"
            else "You cannot send feedback for this ticket."
        )
        client.chat_postEphemeral(
            channel=channel_id,
            user=user_id,
            thread_ts=thread_ts,
            text=text,
        )


def show_feedback_modal(client, body, ticket_id):
    client.views_open(trigger_id=body["trigger_id"], view=views.show_rating_form(ticket_id))


def get_user_info(client, user_id):
    result = client.users_info(user=user_id)
    if result.get("ok"):
        user = result["user"]
        profile = user["profile"]
        username = profile.get("display_name") or profile.get("real_name") or user.get("name")
        pfp = profile.get("image_192") or profile.get("image_72") or profile.get("image_48")
        return {"username": username, "pfp": pfp}
    return None


def is_staff(user_id):
    alchemizers = _resolve_groups()
    configured = any(
        [
            ADMINS,
            ALCHEMIZERS,
        ]
    )
    if not configured:
        return True
    return (
        is_admin(user_id)
        or user_id in alchemizers
    )


def is_admin(user_id):
    return user_id in ADMINS


def is_meta_allowed(user_id):
    return is_admin(user_id) or is_staff(user_id)


def get_role_label(user_id):
    if is_admin(user_id):
        return "Alchemizer"
    alchemizers = _resolve_groups()
    if user_id in alchemizers:
        return "Alchemizer"
    return "Alchemist"


def format_display_name(user_id, display_name):
    label = get_role_label(user_id)
    return f"{label} {display_name}".strip()


def _get_usergroup_users(group_id):
    if not group_id:
        return set()
    now = time.time()
    cached = _USERGROUP_CACHE.get(group_id)
    if cached and now - cached["ts"] < _USERGROUP_TTL_SECONDS:
        return cached["users"]

    users = set()
    try:
        resp = client.usergroups_users_list(usergroup=group_id)
        users = set(resp.get("users") or [])
    except SlackApiError:
        users = set()
    except Exception:
        users = set()

    _USERGROUP_CACHE[group_id] = {"ts": now, "users": users}
    return users


def _get_usergroup_members(group_ids):
    users = set()
    for group_id in group_ids:
        users |= _get_usergroup_users(group_id)
    return users


def _resolve_groups():
    return _get_usergroup_members(ALCHEMIZERS)


def get_meta_channel():
    return META_CHANNEL or STAFF_CHANNEL
