"""Things that only matter on Vercel + Neon. The database tests run only when DATABASE_URL points at PostgreSQL:
    DATABASE_URL=postgresql://user:pass@host/db python -m unittest tests.test_vercel_neon"""
import os, subprocess, sys, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend import config  # noqa: E402
from backend.database import USE_POSTGRES  # noqa: E402


class VercelSettingsTests(unittest.TestCase):
    def reload_config(self, **env):
        """Import config in a clean process with the given environment and return selected values."""
        code = ("import json, backend.config as c; print(json.dumps({'mb': c.MAX_UPLOAD_MB, 'base': c.APP_BASE_URL, "
                "'prod': c.IS_PRODUCTION, 'tmp': c.UPLOAD_FOLDER}))")
        base = {k: v for k, v in os.environ.items() if not k.startswith(("VERCEL", "RENDER", "APP_BASE", "DATABASE_URL", "FLASK_ENV", "SECRET_KEY"))}
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**base, **env}, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        import json
        return json.loads(out.stdout)

    def test_upload_limit_stays_under_vercels_4_5_mb_request_cap(self):
        vercel = self.reload_config(VERCEL="1", DATABASE_URL="postgresql://u:p@h/d", SECRET_KEY="k")
        self.assertLess(vercel["mb"], 4.5)
        self.assertEqual(vercel["tmp"], "/tmp/uploads")                       # the only writable place there
        self.assertEqual(self.reload_config()["mb"], 5)                        # unchanged elsewhere

    def test_vercel_needs_a_database_url(self):
        out = subprocess.run([sys.executable, "-c", "import backend.config"], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "VERCEL": "1", "DATABASE_URL": "", "SECRET_KEY": "k"})
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("DATABASE_URL", out.stderr)

    def test_email_link_uses_the_vercel_production_domain(self):
        env = dict(VERCEL="1", DATABASE_URL="postgresql://u:p@h/d", SECRET_KEY="k",
                   VERCEL_PROJECT_PRODUCTION_URL="hirefit.vercel.app", VERCEL_URL="hirefit-abc123.vercel.app")
        self.assertEqual(self.reload_config(**env)["base"], "https://hirefit.vercel.app")
        self.assertEqual(self.reload_config(**{**env, "APP_BASE_URL": "https://hirefit.com/"})["base"], "https://hirefit.com")

    def test_link_is_never_built_from_the_host_header_in_production(self):
        from backend.app import app
        from backend.routes import auth_routes
        with app.test_request_context("/", headers={"Host": "evil.example.net"}):
            with mock.patch.object(config, "APP_BASE_URL", ""), mock.patch.object(config, "IS_PRODUCTION", True):
                self.assertIsNone(auth_routes._site_url())
            with mock.patch.object(config, "APP_BASE_URL", ""), mock.patch.object(config, "IS_PRODUCTION", False):
                self.assertEqual(auth_routes._site_url(), "http://evil.example.net")      # local development only


@unittest.skipUnless(USE_POSTGRES, "needs DATABASE_URL pointing at PostgreSQL")
class PostgresTests(unittest.TestCase):
    def test_simultaneous_cold_starts_do_not_crash(self):
        """Twelve instances starting together on an empty database (a fresh Neon project, or a burst after a deploy)."""
        from backend.database import get_db_connection
        con = get_db_connection()
        for table in ("rate_events", "password_resets", "analyses", "users"):
            con.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
        con.commit(); con.close()
        procs = [subprocess.Popen([sys.executable, "-c", "import backend.app"], cwd=ROOT, stderr=subprocess.PIPE, text=True)
                 for _ in range(12)]
        errors = [p.communicate()[1] for p in procs]
        self.assertEqual([p.returncode for p in procs], [0] * 12, "\n".join(e for e in errors if e)[:600])

    def test_limits_are_shared_and_survive_a_new_process(self):
        from backend.utils import rate_limit
        rate_limit._usage.clear()
        self.assertEqual([rate_limit.allow_usage("t-shared", limit=3, window=60) for _ in range(5)], [True, True, True, False, False])
        out = subprocess.run([sys.executable, "-c", "from backend.utils import rate_limit as r; print(r.allow_usage('t-shared', limit=3, window=60))"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "False")                          # a different "instance" sees the same count

    def test_login_lockout_counts_across_instances_and_resets(self):
        from backend.utils import rate_limit
        rate_limit._attempts.clear()
        for _ in range(5):
            rate_limit.record_failure("1.2.3.4", "a@b.co")
        self.assertTrue(rate_limit.is_blocked("1.2.3.4", "a@b.co"))
        self.assertFalse(rate_limit.is_blocked("1.2.3.4", "other@b.co"))
        rate_limit.reset("1.2.3.4", "a@b.co")
        self.assertFalse(rate_limit.is_blocked("1.2.3.4", "a@b.co"))


if __name__ == "__main__":
    unittest.main()
