# The Great Alchemizer API

This API powers the optional dashboard bridge and websocket notifications.

## Base URL
Default local: http://127.0.0.1:45100

## Auth
All endpoints require an API key in the header:

- Header: `X-API-Key: <API_KEY>`

Exceptions: `/health`, `/macros`, `/ticket/assigned` (no key required).

## Endpoints

## Curl Examples

```bash
# Health
curl -s http://127.0.0.1:45100/health
```

```bash
# Macros (no auth required)
curl -s http://127.0.0.1:45100/macros
```

```bash
# Notify websocket listeners
curl -s -X POST http://127.0.0.1:45100/ws/notify \
  -H "Content-Type: application/json" \
  -H "X-API-Key: API_KEY" \
  -d '{"ticketId":123}'
```

```bash
# Send reply from dashboard
curl -s -X POST http://127.0.0.1:45100/bridge/send-reply \
  -H "Content-Type: application/json" \
  -H "X-API-Key: API_KEY" \
  -d '{
    "ticketId":123,
    "staffName":"Ada",
    "staffAvatar":"https://example.com/avatar.png",
    "message":"Update from dashboard",
    "sendToUser":true,
    "userThreadTs":"1716480000.000100",
    "staffThreadTs":"1716480000.000200",
    "userChannelId":"D1234567890"
  }'
```

```bash
# Close ticket from dashboard
curl -s -X POST http://127.0.0.1:45100/bridge/close-ticket \
  -H "Content-Type: application/json" \
  -H "X-API-Key: API_KEY" \
  -d '{
    "ticketId":123,
    "staffName":"Ada",
    "userThreadTs":"1716480000.000100",
    "staffThreadTs":"1716480000.000200",
    "userChannelId":"D1234567890"
  }'
```

```bash
# Assignment updates
curl -s -X POST http://127.0.0.1:45100/ticket/assigned \
  -H "Content-Type: application/json" \
  -d '{
    "ticketId":123,
    "staffThreadTs":"1716480000.000200",
    "assignees":["U123","U456"],
    "removed":["U789"]
  }'
```

### GET /health
Health check.

Response:
```json
{ "ok": true, "bot": "alive" }
```

### GET /macros
Returns configured macros.

Response (example):
```json
{
  "faq": "Please check the FAQ at https://example.com/faq",
  "hours": "Support hours are 9am-5pm PT on weekdays."
}
```

### POST /ws/notify
Notify websocket clients that a ticket has a new message.

Request:
```json
{ "ticketId": 123 }
```

Response:
```json
{ "ok": true }
```

### POST /bridge/send-reply
Send a reply from a dashboard into Slack.

Request:
```json
{
  "ticketId": 123,
  "staffName": "Ada",
  "staffAvatar": "https://example.com/avatar.png",
  "message": "Here is an update",
  "sendToUser": true,
  "userThreadTs": "1716480000.000100",
  "staffThreadTs": "1716480000.000200",
  "userChannelId": "D1234567890",
  "files": [
    {
      "name": "image.png",
      "url": "https://example.com/image.png",
      "mimetype": "image/png"
    }
  ]
}
```

Notes:
- `ticketId` and `staffThreadTs` are required.
- If `sendToUser` is true, the reply posts to the DM thread.
- `files` are optional and rendered in the staff thread and DM as blocks.

Response:
```json
{ "ok": true }
```

### POST /bridge/close-ticket
Close a ticket from the dashboard.

Request:
```json
{
  "ticketId": 123,
  "staffName": "Ada",
  "userThreadTs": "1716480000.000100",
  "staffThreadTs": "1716480000.000200",
  "userChannelId": "D1234567890"
}
```

Response:
```json
{ "ok": true }
```

### POST /ticket/assigned
Post assignment updates to the staff thread.

Request:
```json
{
  "ticketId": 123,
  "staffThreadTs": "1716480000.000200",
  "assignees": ["U123", "U456"],
  "removed": ["U789"]
}
```

Response:
```json
{ "ok": true }
```

## Websocket
Socket.IO is served at `/ws/socket.io`.

Events:
- `join_ticket` (client -> server): `{ "ticketId": 123 }`
- `new_message` (server -> client): `{ "ticketId": 123 }`
- `ticket_updated` (server -> client): `{ "ticketId": 123 }`
