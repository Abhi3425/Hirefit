"""Forgot-password with recovery codes (no email). Run: python -m unittest tests.test_recovery_codes"""
import os, re, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import backend.config as config
import backend.database as database
if "backend.app" not in sys.modules:  # another test module may already have set up the temp database
    config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "recovery.db")
    database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402
from backend.database import get_db_connection, initialize_database  # noqa: E402

initialize_database()

CODE_FORMAT = re.compile(r"^[A-HJ-KM-NP-Z2-9]{4}(-[A-HJ-KM-NP-Z2-9]{4}){3}$")
_next_ip = [0]


def new_client():
    """Each test gets its own client IP so the per-IP rate limit never mixes tests."""
    _next_ip[0] += 1
    client = app.test_client()
    client.environ_base["REMOTE_ADDR"] = f"10.77.0.{_next_ip[0]}"
    return client


def register(client, email, password="oldpass123"):
    response = client.post("/api/auth/register", json={"name": "R", "email": email, "password": password})
    assert response.status_code == 201, response.get_json()
    return response.get_json()["recovery_code"]


def reset(client, email, code, password="newpass123"):
    return client.post("/api/auth/reset-with-code", json={"email": email, "recovery_code": code, "password": password})


class RecoveryCodeTests(unittest.TestCase):

    def test_register_returns_a_code_and_stores_only_a_hash(self):
        client = new_client()
        code = register(client, "rc.store@example.com")
        self.assertRegex(code, CODE_FORMAT)
        connection = get_db_connection()
        row = connection.execute("SELECT recovery_hash FROM users WHERE email = ?", ("rc.store@example.com",)).fetchone()
        connection.close()
        self.assertTrue(row["recovery_hash"])
        self.assertNotIn(code.replace("-", ""), row["recovery_hash"])

    def test_reset_changes_password_and_rotates_the_code(self):
        client = new_client()
        email = "rc.reset@example.com"
        code = register(client, email)

        done = reset(client, email, code)
        self.assertEqual(done.status_code, 200)
        new_code = done.get_json()["recovery_code"]
        self.assertRegex(new_code, CODE_FORMAT)
        self.assertNotEqual(new_code, code)

        self.assertEqual(client.post("/api/auth/login", json={"email": email, "password": "oldpass123"}).status_code, 401)
        self.assertEqual(client.post("/api/auth/login", json={"email": email, "password": "newpass123"}).status_code, 200)

        self.assertEqual(reset(client, email, code, "another123").status_code, 400)       # old code is dead
        self.assertEqual(reset(client, email, new_code, "another123").status_code, 200)   # new code works

    def test_code_ignores_case_spaces_and_dashes(self):
        client = new_client()
        email = "rc.format@example.com"
        code = register(client, email)
        sloppy = code.replace("-", " ").lower()
        self.assertEqual(reset(client, email, sloppy).status_code, 200)

    def test_wrong_code_and_unknown_email_look_the_same(self):
        client = new_client()
        register(client, "rc.same@example.com")
        wrong = reset(client, "rc.same@example.com", "AAAA-BBBB-CCCC-DDDD")
        unknown = reset(client, "rc.nobody@example.com", "AAAA-BBBB-CCCC-DDDD")
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(wrong.get_json(), unknown.get_json())

    def test_validation_errors(self):
        client = new_client()
        code = register(client, "rc.valid@example.com")
        self.assertEqual(reset(client, "not-an-email", code).status_code, 400)
        self.assertEqual(reset(client, "rc.valid@example.com", code, "short").status_code, 400)

    def test_guessing_is_rate_limited(self):
        client = new_client()
        email = "rc.limit@example.com"
        code = register(client, email)
        for _ in range(5):
            self.assertEqual(reset(client, email, "AAAA-BBBB-CCCC-DDDD").status_code, 400)
        self.assertEqual(reset(client, email, "AAAA-BBBB-CCCC-DDDD").status_code, 429)
        self.assertEqual(reset(client, email, code).status_code, 429)   # even the right code waits

    def test_older_accounts_get_a_code_on_first_login_only(self):
        client = new_client()
        email = "rc.legacy@example.com"
        register(client, email)
        connection = get_db_connection()
        connection.execute("UPDATE users SET recovery_hash = NULL WHERE email = ?", (email,))
        connection.commit()
        connection.close()

        first = client.post("/api/auth/login", json={"email": email, "password": "oldpass123"}).get_json()
        self.assertRegex(first["recovery_code"], CODE_FORMAT)
        second = client.post("/api/auth/login", json={"email": email, "password": "oldpass123"}).get_json()
        self.assertNotIn("recovery_code", second)
        self.assertEqual(reset(client, email, first["recovery_code"]).status_code, 200)

    def test_logged_in_user_can_replace_a_lost_code(self):
        client = new_client()
        email = "rc.new@example.com"
        old = register(client, email)

        self.assertEqual(client.post("/api/auth/recovery-code", json={"password": "oldpass123"}).status_code, 401)  # logged out

        client.post("/api/auth/login", json={"email": email, "password": "oldpass123"})
        self.assertEqual(client.post("/api/auth/recovery-code", json={"password": "wrong-password"}).status_code, 403)

        fresh = client.post("/api/auth/recovery-code", json={"password": "oldpass123"}).get_json()["recovery_code"]
        self.assertRegex(fresh, CODE_FORMAT)
        self.assertEqual(reset(new_client(), email, old).status_code, 400)
        self.assertEqual(reset(new_client(), email, fresh).status_code, 200)


if __name__ == "__main__":
    unittest.main()
