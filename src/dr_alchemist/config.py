from dataclasses import dataclass
import json
import os
from typing import Dict, List, Optional


@dataclass(frozen=True)
class AppConfig:
    staff_channel_id: str
    reminder_channel_id: Optional[str]
    meta_channel_id: Optional[str]
    admins: List[str]
    alchemizers: List[str]
    open_ticket_reaction: str
    closed_ticket_reaction: str
    relay_user_reaction: str
    relay_staff_reaction: str
    announce_meta: bool
    macros: Dict[str, str]
    dm_ack_message: str
    closed_message: str
    resolve_message_user: str
    resolve_message_staff: str
    message_not_received: str
    feedback_message: str


def _parse_list(value: object) -> List[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def load_config() -> AppConfig:
    path = os.getenv("ALCHEMIST_CONFIG_PATH", "config.json")
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)

    staff_channel_id = (raw.get("staff_channel_id") or "").strip()
    if not staff_channel_id:
        raise ValueError("staff_channel_id is required in config")

    reminder_channel_id = (raw.get("reminder_channel_id") or "").strip() or None
    meta_channel_id = (raw.get("meta_channel_id") or "").strip() or None

    admins = _parse_list(raw.get("admins"))

    alchemizers = _parse_list(raw.get("alchemizers"))

    open_ticket_reaction = (
        (raw.get("open_ticket_reaction") or "").strip() or "large_green_circle"
    )
    closed_ticket_reaction = (
        (raw.get("closed_ticket_reaction") or "").strip()
        or "checks-passed-octicon"
    )
    relay_user_reaction_raw = raw.get("relay_user_reaction")
    relay_user_reaction = (
        "white_check_mark"
        if relay_user_reaction_raw is None
        else str(relay_user_reaction_raw).strip()
    )
    relay_staff_reaction_raw = raw.get("relay_staff_reaction")
    relay_staff_reaction = (
        "white_check_mark"
        if relay_staff_reaction_raw is None
        else str(relay_staff_reaction_raw).strip()
    )

    announce_meta = bool(raw.get("announce_meta", False))
    macros_raw = raw.get("macros") or {}
    macros = {str(key).lower(): str(value) for key, value in macros_raw.items()}

    dm_ack_message = raw.get(
        "dm_ack_message",
        "Thanks for contacting The Great Alchemizer! A team member will reply here.",
    )
    closed_message = raw.get(
        "closed_message",
        "This ticket is closed. If you need more help, start a new DM with The Great Alchemizer.",
    )
    resolve_message_user = raw.get(
        "resolve_message_user",
        "This ticket was marked as resolved. If you still have a question, please start a new DM.",
    )
    resolve_message_staff = raw.get(
        "resolve_message_staff",
        "This ticket was marked as resolved by <@(user_id)>.",
    )
    message_not_received = raw.get(
        "message_not_received",
        "This ticket was resolved. The user did not receive your response.",
    )
    feedback_message = raw.get(
        "feedback_message",
        "If you could give us a moment, we would love to know how we did in this ticket!",
    )

    return AppConfig(
        staff_channel_id=staff_channel_id,
        reminder_channel_id=reminder_channel_id,
        meta_channel_id=meta_channel_id,
        admins=admins,
        alchemizers=alchemizers,
        open_ticket_reaction=open_ticket_reaction,
        closed_ticket_reaction=closed_ticket_reaction,
        relay_user_reaction=relay_user_reaction,
        relay_staff_reaction=relay_staff_reaction,
        announce_meta=announce_meta,
        macros=macros,
        dm_ack_message=dm_ack_message,
        closed_message=closed_message,
        resolve_message_user=resolve_message_user,
        resolve_message_staff=resolve_message_staff,
        message_not_received=message_not_received,
        feedback_message=feedback_message,
    )
