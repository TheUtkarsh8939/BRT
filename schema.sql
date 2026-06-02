CREATE TABLE IF NOT EXISTS tickets (
  id SERIAL PRIMARY KEY,
  user_id TEXT NOT NULL,
  user_name TEXT NOT NULL,
  user_avatar TEXT,
  question TEXT,
  user_channel_id TEXT NOT NULL,
  user_thread_ts TEXT NOT NULL,
  staff_channel_id TEXT NOT NULL,
  staff_thread_ts TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  closed_at TIMESTAMPTZ,
  closed_by TEXT
);

CREATE INDEX IF NOT EXISTS tickets_user_thread_idx ON tickets (user_thread_ts);
CREATE INDEX IF NOT EXISTS tickets_staff_thread_idx ON tickets (staff_thread_ts);

CREATE TABLE IF NOT EXISTS ticket_messages (
  id SERIAL PRIMARY KEY,
  ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  sender_id TEXT,
  sender_name TEXT,
  sender_avatar TEXT,
  body TEXT,
  files JSONB,
  is_staff BOOLEAN NOT NULL,
  user_ts TEXT,
  staff_ts TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ticket_messages_ticket_idx ON ticket_messages (ticket_id);
CREATE INDEX IF NOT EXISTS ticket_messages_user_ts_idx ON ticket_messages (user_ts);
CREATE INDEX IF NOT EXISTS ticket_messages_staff_ts_idx ON ticket_messages (staff_ts);

CREATE TABLE IF NOT EXISTS ticket_feedback (
  id SERIAL PRIMARY KEY,
  ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL,
  comment TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meta_posts (
  id SERIAL PRIMARY KEY,
  text TEXT NOT NULL,
  meta_message_ts TEXT,
  votes_message_ts TEXT,
  votes INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
