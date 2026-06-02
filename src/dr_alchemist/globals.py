import os
from slack_sdk import WebClient
from dotenv import load_dotenv

from .config import load_config

load_dotenv()

config = load_config()

client = WebClient(token=os.getenv("SLACK_BOT_TOKEN"))

BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
APP_TOKEN = os.getenv("SLACK_APP_TOKEN")
SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET")

STAFF_CHANNEL = config.staff_channel_id
REMINDERS_CHANNEL = config.reminder_channel_id
META_CHANNEL = config.meta_channel_id
ANNOUNCE_META = config.announce_meta
MACROS = config.macros

ADMINS = set(config.admins)
ALCHEMIZERS = set(config.alchemizers)

ACK_MESSAGE = config.dm_ack_message
CLOSED_MESSAGE = config.closed_message
MESSAGE_NOT_RECEIVED = config.message_not_received
FEEDBACK_MESSAGE = config.feedback_message
RESOLVE_MESSAGES = {
    "user": config.resolve_message_user,
    "staff": config.resolve_message_staff,
}

USER_CLOSED_MESSAGE = (
    "The user closed this ticket. Claim it if you handled the request."
)
ALREADY_CLAIMED = "This ticket is already claimed by <@(user_id)>!"
TICKET_CLAIMED = "This ticket has been claimed by <@(user_id)>!"
CANNOT_CLOSE_OWN = "You cannot close your own ticket as staff."

REPLY_DISPLAY_PREFIX = "Alchemizer "

DASH_URL = os.getenv("DASHBOARD_URL", "http://localhost:3000")
API_KEY = os.getenv("API_KEY", "")
PORT = int(os.getenv("PORT", "45100"))
BOT_URL = os.getenv("BOT_URL", f"http://127.0.0.1:{PORT}")
ENVIRONMENT = os.getenv("ENVIRONMENT", "PRODUCTION")
OPEN_TICKET_REACTION = os.getenv(
    "OPEN_TICKET_REACTION", config.open_ticket_reaction
)
CLOSED_TICKET_REACTION = os.getenv(
    "CLOSED_TICKET_REACTION", config.closed_ticket_reaction
)
RELAY_USER_REACTION = config.relay_user_reaction
RELAY_STAFF_REACTION = config.relay_staff_reaction
