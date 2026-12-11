import hashlib
import secrets
import time

from backend.database import get_db_connection

RESET_TTL_SECONDS = 3600


def create_user(name, email, password_hash, recovery_hash=None):
    connection = get_db_connection()
    user_id = connection.insert(
        "INSERT INTO users (name, email, password_hash, recovery_hash) VALUES (?, ?, ?, ?)",
        (name, email, password_hash, recovery_hash),
    )
    connection.commit()
    connection.close()
    return user_id


def get_user_by_email(email):
    connection = get_db_connection()
    user = connection.execute(
        "SELECT id, name, email, password_hash, recovery_hash, created_at FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    connection.close()
    return user


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_reset_token(user_id):
    """Make a one-time token (only its hash is stored). Older unused links stop working."""
    token = secrets.token_urlsafe(32)
    connection = get_db_connection()
    connection.execute("UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0", (user_id,))
    connection.execute(
        "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
        (user_id, _hash_token(token), int(time.time()) + RESET_TTL_SECONDS),
    )
    connection.commit()
    connection.close()
    return token


def get_valid_reset(token):
    connection = get_db_connection()
    row = connection.execute(
        "SELECT id, user_id, expires_at, used FROM password_resets WHERE token_hash = ?",
        (_hash_token(token),),
    ).fetchone()
    connection.close()
    if not row or row["used"] or row["expires_at"] < time.time():
        return None
    return row


def set_password_after_reset(user_id, password_hash):
    connection = get_db_connection()
    connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
    connection.execute("UPDATE password_resets SET used = 1 WHERE user_id = ?", (user_id,))
    connection.commit()
    connection.close()


def set_recovery_hash(user_id, recovery_hash):
    connection = get_db_connection()
    connection.execute("UPDATE users SET recovery_hash = ? WHERE id = ?", (recovery_hash, user_id))
    connection.commit()
    connection.close()


def set_password_and_recovery(user_id, password_hash, recovery_hash):
    """Used after a successful recovery-code reset: new password, fresh recovery code, old email links dead."""
    connection = get_db_connection()
    connection.execute(
        "UPDATE users SET password_hash = ?, recovery_hash = ? WHERE id = ?",
        (password_hash, recovery_hash, user_id),
    )
    connection.execute("UPDATE password_resets SET used = 1 WHERE user_id = ?", (user_id,))
    connection.commit()
    connection.close()
