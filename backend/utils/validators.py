import re

MAX_TEXT_CHARS = 60000
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email):
    return bool(email and _EMAIL.match(email))


def clean_input_text(value, limit=MAX_TEXT_CHARS):
    """Coerce to str and cap length so oversized payloads cannot hurt the server."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return value[:limit]
