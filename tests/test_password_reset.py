"""Password reset flow. Run: python -m unittest discover tests"""
import os, re, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import backend.config as config
import backend.database as database
if "backend.app" not in sys.modules:  # another test module may already have set up the temp database
    config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "reset.db")
    database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402
from backend.utils import rate_limit  # noqa: E402


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        rate_limit._usage.clear()
        self.client.post("/api/auth/register", json={"name": "R", "email": "reset.user@example.com", "password": "oldpass123"})

    def _forgot(self, email="reset.user@example.com"):
        with mock.patch("backend.routes.auth_routes.send_email") as sent:
            r = self.client.post("/api/auth/forgot", json={"email": email})
        return r, sent

    @staticmethod
    def _token(sent):
        return re.search(r"token=([\w-]+)", sent.call_args[0][2]).group(1)

    def test_unknown_email_gets_same_answer_and_no_mail(self):
        known, _ = self._forgot()
        unknown, sent = self._forgot("nobody@example.com")
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(known.get_json()["message"], unknown.get_json()["message"])
        self.assertNotIn("dev_reset_link", unknown.get_json())
        sent.assert_not_called()

    def test_dev_link_only_on_local_machine_without_email(self):
        local = self.client.post("/api/auth/forgot", json={"email": "reset.user@example.com"}).get_json()
        self.assertIn("reset_password.html?token=", local.get("dev_reset_link", ""))
        rate_limit._usage.clear()
        with mock.patch.object(config, "IS_PRODUCTION", True):
            self.assertNotIn("dev_reset_link", self.client.post("/api/auth/forgot", json={"email": "reset.user@example.com"}).get_json())
        rate_limit._usage.clear()
        with mock.patch.object(config, "SMTP_HOST", "smtp.example.com"), mock.patch("backend.routes.auth_routes.send_email"):
            self.assertNotIn("dev_reset_link", self.client.post("/api/auth/forgot", json={"email": "reset.user@example.com"}).get_json())
        rate_limit._usage.clear()
        remote = self.client.post("/api/auth/forgot", json={"email": "reset.user@example.com"}, headers={"Host": "hirefit.example.com"})
        self.assertNotIn("dev_reset_link", remote.get_json())

    def test_invalid_email_rejected(self):
        self.assertEqual(self.client.post("/api/auth/forgot", json={"email": "nope"}).status_code, 400)

    def test_full_flow_and_single_use(self):
        _, sent = self._forgot()
        token = self._token(sent)
        self.assertEqual(self.client.post("/api/auth/reset-password", json={"token": token, "password": "short"}).status_code, 400)
        ok = self.client.post("/api/auth/reset-password", json={"token": token, "password": "newpass123"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "reset.user@example.com", "password": "newpass123"}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "reset.user@example.com", "password": "oldpass123"}).status_code, 401)
        again = self.client.post("/api/auth/reset-password", json={"token": token, "password": "another123"})
        self.assertEqual(again.status_code, 400)

    def test_newer_link_replaces_older_and_bad_token_fails(self):
        _, first = self._forgot()
        _, second = self._forgot()
        old, new = self._token(first), self._token(second)
        self.assertEqual(self.client.post("/api/auth/reset-password", json={"token": old, "password": "newpass123"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/reset-password", json={"token": "garbage", "password": "newpass123"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/reset-password", json={"token": new, "password": "newpass123"}).status_code, 200)

    def test_expired_token_rejected(self):
        _, sent = self._forgot()
        token = self._token(sent)
        with mock.patch("backend.models.user_model.time.time", return_value=10 ** 11):
            r = self.client.post("/api/auth/reset-password", json={"token": token, "password": "newpass123"})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
