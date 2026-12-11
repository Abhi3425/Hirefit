"""Login throttle and usage limits.

Local (SQLite): kept in memory, fine for one process.
PostgreSQL (Vercel + Neon, Render): kept in the `rate_events` table. On serverless every request may land on a
different short-lived instance, so counters held in memory would reset constantly and limit nothing.
The limits are deliberately soft (two simultaneous requests can both slip under the line); they exist to slow
guessing and abuse, not to be a precise meter.
"""
import random
import time
from collections import defaultdict, deque

from backend.database import USE_POSTGRES, get_db_connection

MAX_ATTEMPTS, WINDOW = 5, 300
KEEP_SECONDS = 2 * 86400      # events older than this are deleted (the longest window used anywhere is one day)


class _Counters(defaultdict):
    """The in-memory counters. clear() also empties the shared table, which is what the tests rely on between cases."""

    def clear(self):
        super().clear()
        if USE_POSTGRES:
            connection = get_db_connection()
            connection.execute("DELETE FROM rate_events")
            connection.commit()
            connection.close()


_attempts = _Counters(deque)
_usage = _Counters(deque)


# ---------------- PostgreSQL-backed versions ----------------
def _db_count(key, window):
    connection = get_db_connection()
    row = connection.execute(
        "SELECT COUNT(*) AS n FROM rate_events WHERE key = ? AND ts > ?", (key, int(time.time()) - window)
    ).fetchone()
    connection.close()
    return row["n"]


def _db_add(key):
    connection = get_db_connection()
    connection.execute("INSERT INTO rate_events (key, ts) VALUES (?, ?)", (key, int(time.time())))
    if random.random() < 0.02:      # occasional housekeeping, so the table cannot grow forever
        connection.execute("DELETE FROM rate_events WHERE ts < ?", (int(time.time()) - KEEP_SECONDS,))
    connection.commit()
    connection.close()


def _db_add_if_under(key, limit, window):
    """One statement: insert only while fewer than `limit` events exist in the window. True if it was inserted."""
    now = int(time.time())
    connection = get_db_connection()
    row = connection.execute(
        "INSERT INTO rate_events (key, ts) SELECT ?, ? "
        "WHERE (SELECT COUNT(*) FROM rate_events WHERE key = ? AND ts > ?) < ? RETURNING id",
        (key, now, key, now - window, limit),
    ).fetchone()
    if random.random() < 0.02:
        connection.execute("DELETE FROM rate_events WHERE ts < ?", (now - KEEP_SECONDS,))
    connection.commit()
    connection.close()
    return row is not None


# ---------------- public API (unchanged) ----------------
def _key(ip, email):
    return f"{ip}|{email}"


def is_blocked(ip, email):
    if USE_POSTGRES:
        return _db_count("login-fail:" + _key(ip, email), WINDOW) >= MAX_ATTEMPTS
    q, now = _attempts[_key(ip, email)], time.time()
    while q and now - q[0] > WINDOW:
        q.popleft()
    return len(q) >= MAX_ATTEMPTS


def record_failure(ip, email):
    if USE_POSTGRES:
        _db_add("login-fail:" + _key(ip, email))
        return
    _attempts[_key(ip, email)].append(time.time())


def reset(ip, email):
    if USE_POSTGRES:
        connection = get_db_connection()
        connection.execute("DELETE FROM rate_events WHERE key = ?", ("login-fail:" + _key(ip, email),))
        connection.commit()
        connection.close()
        return
    _attempts.pop(_key(ip, email), None)


def allow_usage(key, limit=10, window=3600):
    """Sliding-window counter; returns False once `limit` calls happened in `window` seconds."""
    if USE_POSTGRES:
        return _db_add_if_under("usage:" + key, limit, window)
    q, now = _usage[key], time.time()
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True
