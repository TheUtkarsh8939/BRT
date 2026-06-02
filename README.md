# The Great Alchemizer

The Great Alchemizer is a DM-first Slack support relay bot. Users DM the bot, it opens a thread in a staff channel, and replies are forwarded both ways. AI features are intentionally removed.

## Features
- DM-based ticket creation with staff-thread relay
- Staff replies forwarded with role-based display names (e.g., "Alchemizer {display name}")
- Ticket resolve and reopen actions
- Feedback collection
- Meta posts with voting
- Daily summaries and ticket check-ins
- Optional dashboard bridge API via Flask-SocketIO

## How It Works
- User sends a DM to The Great Alchemizer.
- The bot creates a staff-threaded ticket in the staff channel.
- Staff replies with `?` to forward a response back to the DM thread.
- Staff actions like `!resolve`, `!reopen`, and macros are handled in the staff thread.

## Requirements
- Python 3.12+
- PostgreSQL
- Slack App (Socket Mode)

## Quick Start
1. Copy [.env.example](.env.example) to `.env` and fill values.
2. Copy [config.example.json](config.example.json) to `config.json` and set `staff_channel_id`.
3. Create tables using [schema.sql](schema.sql).
4. Run the bot:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m dr_alchemist
```

## Slack App Setup
Use the JSON manifest in [manifest.json](manifest.json) when creating the app.

Required steps:
- Enable Socket Mode and generate an App-Level Token (`connections:write`).
- Install the app to your workspace and save the Bot Token and Signing Secret.
- Invite the bot to the staff channel.
- If the staff channel is private, ensure the bot is explicitly invited and `message.groups` is in the manifest.

## Staff Reply Conventions
- Prefix messages with `?` to send to the user.
- Use `!resolve` or `!close` to close a ticket.
- Use `!reopen` to reopen a ticket.
- Use `!<macro>` to send a configured macro (see [config.example.json](config.example.json)).
- Messages without a prefix stay internal in the staff thread.

## Slash Commands
- `/metaalchemizer` - post a meta thread (staff/admin only)
- `/alchemizer-status` - show open/closed counts and recent open threads
- `/alchemizer-help` - show quick usage info

## Configuration
Copy [config.example.json](config.example.json) to `config.json` and edit:

- `staff_channel_id`: required staff channel
- `reminder_channel_id`: optional daily summary channel
- `meta_channel_id`: optional meta channel (defaults to staff)
- `admins`: list of admin Slack IDs (treated as Alchemizers; can close own tickets)
- `alchemizers`: alchemizer Slack user group IDs (start with `S`)
- `open_ticket_reaction`: emoji name for open tickets (default: `large_green_circle`)
- `closed_ticket_reaction`: emoji name for closed tickets (default: `checks-passed-octicon`)
- `relay_user_reaction`: emoji name to react on user messages after relay (default: `white_check_mark`)
- `relay_staff_reaction`: emoji name to react on staff messages after relay (default: `white_check_mark`)

Role precedence: Alchemizer (admins and alchemizers)
- `announce_meta`: whether to mention meta updates
- `macros`: map of macro keys to canned responses (add as many as needed)
- message strings: `dm_ack_message`, `closed_message`, `resolve_message_user`, `resolve_message_staff`, `message_not_received`, `feedback_message`

## Environment Variables
Defined in [.env.example](.env.example):

- `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `SLACK_SIGNING_SECRET`
- `DATABASE_URL`
- `ALCHEMIST_CONFIG_PATH` (defaults to `config.json`)
- Optional: `API_KEY`, `PORT`, `BOT_URL`, `DASHBOARD_URL`, `ENVIRONMENT`, `OPEN_TICKET_REACTION`
- Optional: `CLOSED_TICKET_REACTION` (overrides `closed_ticket_reaction` in config)

## Database
This bot uses PostgreSQL via `DATABASE_URL`, matching the database choice in hackclub/nephthys.

Create a local Postgres instance with Docker:

```bash
docker run --name dr-alchemist-postgres -e POSTGRES_PASSWORD=postgres -p 5432:5432 -d postgres
```

Initialize schema:

```bash
psql "$DATABASE_URL" -f schema.sql
```

Feedback data is stored in `ticket_feedback`:

```sql
SELECT id, ticket_id, rating, comment, created_at
FROM ticket_feedback
ORDER BY created_at DESC
LIMIT 50;
```

## Troubleshooting
- Staff relay not working in a private channel: ensure the bot is invited and `message.groups` is in the manifest.
- Meta command denied: add your Slack ID to `admins` in `config.json` or add your user to one of the role user groups.
- DM replies not visible: check the DM thread (replies are threaded).

## Docs
See [docs/setup.md](docs/setup.md) for Slack app setup and local or Coolify hosting.
See [docs/api.md](docs/api.md) for the dashboard bridge API.
