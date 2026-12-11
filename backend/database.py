"""SQLite locally, PostgreSQL when DATABASE_URL is set (Render)."""
import os
import sqlite3

from backend.config import DATABASE_PATH, DATABASE_URL

USE_POSTGRES = bool(DATABASE_URL)


class Connection:
    """Small wrapper so the models can use one SQL style (`?` placeholders) on both databases."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        if USE_POSTGRES:
            cursor = self.raw.cursor()
            cursor.execute(sql.replace("?", "%s"), params)
            return cursor
        return self.raw.execute(sql, params)

    def insert(self, sql, params=()):
        """Run an INSERT and return the new row id."""
        if USE_POSTGRES:
            return self.execute(sql + " RETURNING id", params).fetchone()["id"]
        return self.execute(sql, params).lastrowid

    def commit(self):
        self.raw.commit()

    def close(self):
        self.raw.close()


def get_db_connection():
    if USE_POSTGRES:
        import psycopg2
        from psycopg2.extras import RealDictCursor
        # connect_timeout: a sleeping Neon database wakes in about a second; never hang a request for longer than this.
        return Connection(psycopg2.connect(DATABASE_URL, connect_timeout=10, cursor_factory=RealDictCursor))
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    raw = sqlite3.connect(DATABASE_PATH)
    raw.row_factory = sqlite3.Row
    return Connection(raw)


def _postgres_schema_ready(connection):
    """True when every table and the newest column exist, so a cold start costs one query instead of a dozen."""
    row = connection.execute(
        """SELECT to_regclass('public.users') IS NOT NULL
                  AND to_regclass('public.analyses') IS NOT NULL
                  AND to_regclass('public.password_resets') IS NOT NULL
                  AND to_regclass('public.rate_events') IS NOT NULL
                  AND EXISTS (SELECT 1 FROM information_schema.columns
                              WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'recovery_hash')
                  AS ready"""
    ).fetchone()
    return bool(row["ready"])


def initialize_database():
    connection = get_db_connection()

    if USE_POSTGRES:
        # On serverless several instances start at the same moment. Without this, two of them can run CREATE TABLE
        # together and one crashes with "duplicate key value violates unique constraint pg_type_typname_nsp_index".
        if _postgres_schema_ready(connection):
            connection.close()
            return
        # A transaction-level advisory lock: one instance creates the tables, the others wait, then find them there.
        # (Transaction-level, so it also works through Neon's pooled connection, which is pgbouncer.)
        connection.execute("SELECT pg_advisory_xact_lock(727274)")

    pk = "SERIAL PRIMARY KEY" if USE_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"

    connection.execute(f"""
        CREATE TABLE IF NOT EXISTS users (
            id {pk},
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute(f"""
        CREATE TABLE IF NOT EXISTS analyses (
            id {pk},
            user_id INTEGER NOT NULL,
            resume_name TEXT,
            job_title TEXT,
            match_score REAL,
            ats_score REAL,
            result_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_analyses_user ON analyses (user_id, created_at DESC)"
    )

    connection.execute(f"""
        CREATE TABLE IF NOT EXISTS password_resets (
            id {pk},
            user_id INTEGER NOT NULL,
            token_hash TEXT UNIQUE NOT NULL,
            expires_at BIGINT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # Login and usage limits shared by every serverless instance (see utils/rate_limit.py).
    connection.execute(f"""
        CREATE TABLE IF NOT EXISTS rate_events (
            id {pk},
            key TEXT NOT NULL,
            ts BIGINT NOT NULL
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS idx_rate_events_key ON rate_events (key, ts)")

    # Recovery codes (added later): add the column to databases created before this feature.
    if USE_POSTGRES:
        connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS recovery_hash TEXT")
    else:
        columns = [row["name"] for row in connection.execute("PRAGMA table_info(users)").fetchall()]
        if "recovery_hash" not in columns:
            connection.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT")

    connection.commit()
    connection.close()
