import json
import math
import os
from typing import Any, Dict, Optional

import psycopg
from psycopg.rows import dict_row


SCHEMA_SQL = """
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
"""


def _get_database_url() -> str:
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL environment variable is not set")
    return db_url


def get_conn() -> psycopg.Connection:
    return psycopg.connect(_get_database_url(), row_factory=dict_row)


def init_db() -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            for statement in SCHEMA_SQL.split(";"):
                stmt = statement.strip()
                if stmt:
                    cur.execute(stmt)
        conn.commit()


def _format_seconds(seconds: Optional[int]) -> str:
    if seconds is None or seconds <= 0:
        return "0s"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)


def _period_where_clause(period: str) -> Optional[str]:
    p = (period or "all").lower()
    if p == "all":
        return None
    if p == "day":
        return "closed_at >= (NOW() - INTERVAL '1 day')"
    if p == "week":
        return "closed_at >= (NOW() - INTERVAL '7 day')"
    if p == "month":
        return "closed_at >= (NOW() - INTERVAL '1 month')"
    return None


def save_ticket(
    user_id: str,
    user_name: str,
    user_avatar: Optional[str],
    question: str,
    user_thread: str,
    staff_thread: str,
    user_channel_id: str,
    staff_channel_id: str,
) -> Optional[int]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tickets (
                    user_id,
                    user_name,
                    user_avatar,
                    question,
                    user_channel_id,
                    user_thread_ts,
                    staff_channel_id,
                    staff_thread_ts
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    user_id,
                    user_name,
                    user_avatar,
                    question,
                    user_channel_id,
                    user_thread,
                    staff_channel_id,
                    staff_thread,
                ),
            )
            ticket_id = cur.fetchone()["id"]
        conn.commit()
    return ticket_id


def get_ticket(ticket_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tickets WHERE id = %s", (ticket_id,))
            return cur.fetchone()


def find_ticket(thread_ts: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM tickets
                WHERE staff_thread_ts = %s OR user_thread_ts = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (thread_ts, thread_ts),
            )
            return cur.fetchone()


def save_message(
    ticket_id: int,
    sender_id: str,
    sender_name: str,
    sender_avatar: Optional[str],
    msg: str,
    from_staff: bool,
    files: Optional[list[Dict[str, Any]]] = None,
    user_ts: Optional[str] = None,
    staff_ts: Optional[str] = None,
) -> None:
    files_json = json.dumps(files) if files else None
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ticket_messages (
                    ticket_id,
                    sender_id,
                    sender_name,
                    sender_avatar,
                    body,
                    files,
                    is_staff,
                    user_ts,
                    staff_ts
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    ticket_id,
                    sender_id,
                    sender_name,
                    sender_avatar,
                    msg,
                    files_json,
                    from_staff,
                    user_ts,
                    staff_ts,
                ),
            )
        conn.commit()


def get_staff_ts_for_user_ts(user_ts: str) -> Optional[str]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT staff_ts FROM ticket_messages
                WHERE user_ts = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_ts,),
            )
            row = cur.fetchone()
            return row.get("staff_ts") if row else None


def get_user_ts_for_staff_ts(staff_ts: str) -> Optional[str]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_ts FROM ticket_messages
                WHERE staff_ts = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (staff_ts,),
            )
            row = cur.fetchone()
            return row.get("user_ts") if row else None


def edit_message_by_user_ts(user_ts: str, new_text: str) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE ticket_messages SET body = %s WHERE user_ts = %s",
                (new_text, user_ts),
            )
        conn.commit()


def edit_message_by_staff_ts(staff_ts: str, new_text: str) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE ticket_messages SET body = %s WHERE staff_ts = %s",
                (new_text, staff_ts),
            )
        conn.commit()


def claim_ticket(ticket_id: int, closer: str) -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tickets SET closed_by = %s WHERE id = %s",
                (closer, ticket_id),
            )
        conn.commit()
    return True


def close_ticket(ticket_id: int) -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tickets SET status = 'closed', closed_at = NOW() WHERE id = %s",
                (ticket_id,),
            )
        conn.commit()
    return True


def open_ticket(ticket_id: int) -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tickets SET status = 'open' WHERE id = %s",
                (ticket_id,),
            )
        conn.commit()
    return True


def count_tickets(status: str = "all") -> int:
    s = (status or "all").lower()
    with get_conn() as conn:
        with conn.cursor() as cur:
            if s == "all":
                cur.execute("SELECT COUNT(*) AS count FROM tickets")
            else:
                cur.execute("SELECT COUNT(*) AS count FROM tickets WHERE status = %s", (s,))
            row = cur.fetchone()
            return int(row["count"] or 0)


def avg_close_time(period: str = "all") -> str:
    where = _period_where_clause(period)
    sql = (
        "SELECT AVG(EXTRACT(EPOCH FROM closed_at - created_at)) AS avg_seconds "
        "FROM tickets WHERE status = %s AND closed_at IS NOT NULL"
    )
    params = ["closed"]
    if where:
        sql += f" AND {where}"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            avg_seconds = None
            if row and row.get("avg_seconds") is not None:
                try:
                    avg_seconds = int(math.floor(float(row["avg_seconds"])))
                except Exception:
                    avg_seconds = None
            return _format_seconds(avg_seconds)


def get_daily_ticket_stats() -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "SELECT COUNT(*) AS count FROM tickets WHERE created_at >= (NOW() - INTERVAL '1 day')"
                )
                opened_24h = cur.fetchone()["count"]

                cur.execute(
                    """
                    SELECT COUNT(*) AS count FROM tickets
                    WHERE status = 'closed' AND closed_at >= (NOW() - INTERVAL '1 day')
                    """
                )
                closed_24h = cur.fetchone()["count"]

                cur.execute("SELECT COUNT(*) AS count FROM tickets WHERE status = 'open'")
                total_open = cur.fetchone()["count"]

                cur.execute(
                    """
                    SELECT closed_by AS slack_id, COUNT(*) AS count
                    FROM tickets
                    WHERE status = 'closed'
                      AND closed_at >= (NOW() - INTERVAL '1 day')
                      AND closed_by IS NOT NULL
                    GROUP BY closed_by
                    ORDER BY count DESC
                    LIMIT 3
                    """
                )
                leaderboard = cur.fetchall()

                cur.execute(
                    """
                    SELECT t.id, t.user_id, t.question, t.staff_thread_ts, t.created_at,
                           (SELECT MAX(created_at) FROM ticket_messages WHERE ticket_id = t.id) AS last_reply
                    FROM tickets t
                    WHERE t.status = 'open' AND t.created_at <= (NOW() - INTERVAL '1 day')
                    ORDER BY t.created_at ASC
                    LIMIT 11
                    """
                )
                old_tickets = cur.fetchall()

                return {
                    "opened_24h": opened_24h,
                    "closed_24h": closed_24h,
                    "total_open": total_open,
                    "leaderboard": leaderboard,
                    "old_tickets": old_tickets,
                }
            except Exception:
                return None


def get_unresolved_tickets_past_24h() -> list[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM tickets
                WHERE status = 'open' AND created_at <= (NOW() - INTERVAL '1 day')
                """
            )
            return cur.fetchall()


def get_open_tickets(limit: int = 10) -> list[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, question, staff_thread_ts, created_at
                FROM tickets
                WHERE status = 'open'
                ORDER BY created_at ASC
                LIMIT %s
                """,
                (limit,),
            )
            return cur.fetchall()


def save_feedback(ticket_id: int, rating: int, comment: str) -> Optional[int]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ticket_feedback (ticket_id, rating, comment)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (ticket_id, rating, comment or ""),
            )
            feedback_id = cur.fetchone()["id"]
        conn.commit()
    return feedback_id


def get_feedback(ticket_id: int) -> Optional[list[Dict[str, Any]]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM ticket_feedback
                WHERE ticket_id = %s
                ORDER BY created_at DESC
                """,
                (ticket_id,),
            )
            return cur.fetchall()


def save_meta(text: str, meta_message_ts: str, votes_message_ts: str) -> Optional[int]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO meta_posts (text, meta_message_ts, votes_message_ts)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (text, meta_message_ts, votes_message_ts),
            )
            meta_id = cur.fetchone()["id"]
        conn.commit()
    return meta_id


def update_meta_votes(meta_message_ts: str, delta: int) -> Optional[int]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE meta_posts SET votes = votes + %s WHERE meta_message_ts = %s",
                (delta, meta_message_ts),
            )
            cur.execute(
                "SELECT votes FROM meta_posts WHERE meta_message_ts = %s",
                (meta_message_ts,),
            )
            row = cur.fetchone()
        conn.commit()
    return int(row["votes"]) if row else None


def find_meta_by_meta_ts(meta_message_ts: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM meta_posts WHERE meta_message_ts = %s",
                (meta_message_ts,),
            )
            return cur.fetchone()
