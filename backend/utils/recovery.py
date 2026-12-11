"""Recovery codes: a one-time-shown secret that lets a user reset a forgotten password without email.

Format XXXX-XXXX-XXXX-XXXX from 31 unambiguous characters (about 79 bits). Only a salted hash is stored.
"""
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I/L, so codes are easy to copy by hand
GROUPS, GROUP_LENGTH = 4, 4
CODE_LENGTH = GROUPS * GROUP_LENGTH

_dummy_hash = None


def generate_code():
    chars = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    return "-".join(chars[i:i + GROUP_LENGTH] for i in range(0, CODE_LENGTH, GROUP_LENGTH))


def normalize(code):
    """Ignore case, spaces and dashes so 'abcd efgh...' and 'ABCD-EFGH-...' are the same code."""
    return "".join(c for c in str(code or "").upper() if c.isalnum())


def hash_code(code):
    return generate_password_hash(normalize(code))


def verify_code(code, code_hash):
    """True if `code` matches. Always does one hash check so a missing account takes similar time."""
    global _dummy_hash
    candidate = normalize(code)
    if not code_hash:
        if _dummy_hash is None:
            _dummy_hash = generate_password_hash("0" * CODE_LENGTH)
        check_password_hash(_dummy_hash, candidate)
        return False
    if len(candidate) != CODE_LENGTH:
        check_password_hash(code_hash, candidate)
        return False
    return check_password_hash(code_hash, candidate)
