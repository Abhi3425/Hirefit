"""History is private per account. Run: python -m unittest discover tests"""
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import backend.config as config
import backend.database as database
if "backend.app" not in sys.modules:  # another test module may already have set up the temp database
    config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "history.db")
    database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402

RESUME = "Python developer with Flask and SQL experience. Built REST APIs and led a small team."
JOB = "We need a Python developer with Flask and SQL experience to build REST APIs."


def make_client(email):
    client = app.test_client()
    client.post("/api/auth/register", json={"name": email.split("@")[0], "email": email, "password": "password123"})
    assert client.post("/api/auth/login", json={"email": email, "password": "password123"}).status_code == 200
    return client


class HistoryIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alice = make_client("alice-history@example.com")
        cls.bob = make_client("bob-history@example.com")
        body = {"resume_text": RESUME, "job_description": JOB, "resume_name": "alice.pdf", "job_title": "Python developer"}
        response = cls.alice.post("/api/resume/analyze", json=body)
        assert response.status_code == 200, response.get_json()
        cls.alice_id = response.get_json()["analysis_id"]

    def test_owner_sees_their_analysis(self):
        rows = self.alice.get("/api/resume/history").get_json()["history"]
        self.assertIn(self.alice_id, [r["id"] for r in rows])
        self.assertEqual(next(r for r in rows if r["id"] == self.alice_id)["job_title"], "Python developer")

    def test_other_user_sees_nothing(self):
        self.assertEqual(self.bob.get("/api/resume/history").get_json()["history"], [])

    def test_other_user_cannot_open_report_or_delete(self):
        base = f"/api/resume/history/{self.alice_id}"
        self.assertEqual(self.bob.get(base).status_code, 404)
        self.assertEqual(self.bob.get(base + "/report").status_code, 404)
        self.assertEqual(self.bob.delete(base).status_code, 404)

    def test_clear_only_removes_own_history(self):
        carol = make_client("carol-history@example.com")
        carol.post("/api/resume/analyze", json={"resume_text": RESUME, "job_description": JOB})
        self.assertEqual(carol.delete("/api/resume/history").get_json()["deleted"], 1)
        self.assertEqual(carol.get("/api/resume/history").get_json()["history"], [])
        self.assertIn(self.alice_id, [r["id"] for r in self.alice.get("/api/resume/history").get_json()["history"]])

    def test_logged_out_gets_401(self):
        guest = app.test_client()
        self.assertEqual(guest.get("/api/resume/history").status_code, 401)
        self.assertEqual(guest.delete("/api/resume/history").status_code, 401)


if __name__ == "__main__":
    unittest.main()
