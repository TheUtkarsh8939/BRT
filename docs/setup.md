# The Great Alchemizer Setup

## 1) Create the Slack App
1. Go to https://api.slack.com/apps and click Create New App.
2. Choose From an app manifest and select your workspace.
3. Paste the contents of manifest.json and create the app.
4. Enable Socket Mode and generate an App-Level Token with the connections:write scope.
5. Install the app to your workspace and note the Bot User OAuth Token and Signing Secret.
6. Invite the bot to your staff channel.
7. If you want meta posts, add the /metaalchemizer command when installing the app.

## 2) Configure the Bot
1. Copy .env.example to .env and fill in values.
2. Copy config.example.json to config.json and set staff_channel_id.
3. Optionally set reminder_channel_id and meta_channel_id.
4. Optionally set admins and the role user group IDs to restrict staff-only actions.
5. Set API_KEY if you plan to use the dashboard bridge endpoints.

## 3) Database (PostgreSQL)
This bot uses PostgreSQL, the same database choice used by hackclub/nephthys.

Create a local database with Docker:

```
docker run --name dr-alchemist-postgres -e POSTGRES_PASSWORD=postgres -p 5432:5432 -d postgres
```

Create tables:

```
psql "$DATABASE_URL" -f schema.sql
```

## 4) Run Locally
```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m dr_alchemist
```

## Staff Reply Conventions
- Prefix messages with `?` to send to the user.
- Use `!resolve` or `!close` to close a ticket.
- Use `!reopen` to reopen a ticket.
- Use `!<macro>` to send a configured macro (see config.json).
- Messages without a prefix stay internal in the staff thread.

## 5) Deploy on Coolify
1. Create a new service from this repository.
2. Use the provided Dockerfile for the build.
3. Add a PostgreSQL database in Coolify and set DATABASE_URL.
4. Add SLACK_BOT_TOKEN, SLACK_APP_TOKEN, SLACK_SIGNING_SECRET, and ALCHEMIST_CONFIG_PATH.
5. Upload a config.json file (based on config.example.json) to the container and point ALCHEMIST_CONFIG_PATH at it.
6. Deploy.
