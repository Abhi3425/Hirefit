import json

from backend.database import get_db_connection


def _plain(row):
    """PostgreSQL returns datetimes; the API sends the same text SQLite does."""
    if row.get("created_at") is not None:
        row["created_at"] = str(row["created_at"])[:19]
    return row


def save_analysis(user_id, resume_name, job_title, result):
    connection = get_db_connection()
    analysis_id = connection.insert(
        """
        INSERT INTO analyses (user_id, resume_name, job_title, match_score, ats_score, result_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, resume_name, job_title, result.get("match_score"),
         result.get("ats_score"), json.dumps(result)),
    )
    connection.commit()
    connection.close()
    return analysis_id


def list_analyses(user_id, limit=100):
    connection = get_db_connection()
    rows = connection.execute(
        """
        SELECT id, resume_name, job_title, match_score, ats_score, created_at
        FROM analyses WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    connection.close()
    return [_plain(dict(r)) for r in rows]


def get_analysis(user_id, analysis_id):
    connection = get_db_connection()
    row = connection.execute(
        "SELECT * FROM analyses WHERE id = ? AND user_id = ?", (analysis_id, user_id)
    ).fetchone()
    connection.close()
    if not row:
        return None
    data = _plain(dict(row))
    data["result"] = json.loads(data.pop("result_json"))
    return data


def delete_analysis(user_id, analysis_id):
    connection = get_db_connection()
    cursor = connection.execute(
        "DELETE FROM analyses WHERE id = ? AND user_id = ?", (analysis_id, user_id)
    )
    connection.commit()
    deleted = cursor.rowcount > 0
    connection.close()
    return deleted


def delete_all_analyses(user_id):
    connection = get_db_connection()
    cursor = connection.execute("DELETE FROM analyses WHERE user_id = ?", (user_id,))
    connection.commit()
    deleted = cursor.rowcount
    connection.close()
    return deleted
