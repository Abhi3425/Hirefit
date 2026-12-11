"""Run:  python -m unittest discover tests   (from the project root)"""
import io, os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import backend.config as config
config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "test.db")
import backend.database as database
database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402

# If another test module imported the app first, the tables were created in its temp database, so create them here too.
database.initialize_database()

RESUME = """Jane Doe
jane@example.com | +91 98765 43210 | github.com/jane
Summary
Data analyst with Python and SQL experience.
Experience
Built dashboards in Power BI that reduced reporting time by 40%.
Developed ML models with scikit-learn and Pandas. Deployed Flask APIs on AWS.
Education
B.Tech Computer Science
Skills
Python, SQL, Pandas, NumPy, Machine Learning, Flask, Git, Docker
Projects
Resume analyzer using Flask and NLP"""
JD = "Looking for Python, SQL, Pandas, Power BI, AWS, Kubernetes and Tableau experience."


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def _register_login(self, email="t@example.com"):
        self.client.post("/api/auth/register", json={"name": "T", "email": email, "password": "secret123"})
        r = self.client.post("/api/auth/login", json={"email": email, "password": "secret123"})
        self.assertEqual(r.status_code, 200)

    def test_analyze_validation(self):
        self.assertEqual(self.client.post("/api/resume/analyze", json={}).status_code, 400)
        self.assertEqual(self.client.post("/api/resume/analyze", json={"resume_text": "x", "job_description": " "}).status_code, 400)

    def test_analyze_scores(self):
        r = self.client.post("/api/resume/analyze", json={"resume_text": RESUME, "job_description": JD})
        d = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertIn("python", d["matched_skills"])
        self.assertIn("kubernetes", d["missing_skills"])
        self.assertTrue(0 < d["match_score"] <= 100)
        self.assertTrue(d["ats_score"] >= 40)
        self.assertTrue(d["sections"]["experience"])
        self.assertNotIn("analysis_id", d)  # anonymous: nothing saved

    def test_history_requires_login_and_is_private(self):
        self.assertEqual(self.client.get("/api/resume/history").status_code, 401)
        self._register_login("a@example.com")
        d = self.client.post("/api/resume/analyze", json={"resume_text": RESUME, "job_description": JD, "resume_name": "a.pdf"}).get_json()
        aid = d["analysis_id"]
        self.assertEqual(len(self.client.get("/api/resume/history").get_json()["history"]), 1)
        self.assertEqual(self.client.get(f"/api/resume/history/{aid}").status_code, 200)
        other = app.test_client()
        other.post("/api/auth/register", json={"name": "B", "email": "b@example.com", "password": "secret123"})
        other.post("/api/auth/login", json={"email": "b@example.com", "password": "secret123"})
        self.assertEqual(other.get(f"/api/resume/history/{aid}").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/resume/history/{aid}").status_code, 200)

    def test_upload_rejects_bad_type_and_deletes_file(self):
        r = self.client.post("/api/resume/upload", data={"resume": (io.BytesIO(b"x"), "a.exe")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        docx_path = os.path.join(ROOT, "uploads", "sree_chaithanya_resume_1.docx")
        if os.path.exists(docx_path):
            before = set(os.listdir(os.path.join(ROOT, "uploads")))
            with open(docx_path, "rb") as f:
                r = self.client.post("/api/resume/upload", data={"resume": (f, "resume.docx")}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.get_json()["text"].strip())
            self.assertEqual(before, set(os.listdir(os.path.join(ROOT, "uploads"))))


class ExtraTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_experience_and_categories(self):
        r = self.client.post("/api/resume/analyze", json={"resume_text": RESUME + " 2 years of experience", "job_description": JD + " 5+ years required"}).get_json()
        self.assertEqual(r["experience"]["status"], "below")
        self.assertIn("Programming Languages", r["resume_skill_categories"])
        self.assertTrue(any(t["skill"] == "kubernetes" for t in r["learning_tips"]))

    def test_report_stats_and_login_throttle(self):
        self.client.post("/api/auth/register", json={"name": "R", "email": "r@example.com", "password": "secret123"})
        self.client.post("/api/auth/login", json={"email": "r@example.com", "password": "secret123"})
        aid = self.client.post("/api/resume/analyze", json={"resume_text": RESUME, "job_description": JD}).get_json()["analysis_id"]
        rep = self.client.get(f"/api/resume/history/{aid}/report")
        self.assertEqual(rep.status_code, 200)
        self.assertIn(b"Resume Analysis Report", rep.data)
        self.assertEqual(self.client.get("/api/resume/stats").get_json()["total"], 1)
        c = app.test_client()
        codes = [c.post("/api/auth/login", json={"email": "r@example.com", "password": "bad"}).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(c.post("/api/auth/register", json={"name": "x", "email": "nope", "password": "secret123"}).status_code, 400)


WORDING_RESUME = """Asha Rao
asha@example.com
Summary
Data analyst with 3 years of experience.
Experience
- Built weekly dashboards in Python and SQL that cut report prep time by 40%.
- Responsible for maintaining the reporting database for the team.
- Worked on various tasks as a hard-working team player.
Skills
Python, SQL, Tableau"""
WORDING_JOB = "Data Analyst. Python, SQL, Tableau and Kubernetes. 2+ years of experience."


class AnalyzerExtrasTests(unittest.TestCase):
    def logged_in(self, uid=1):
        client = app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = uid
        return client

    def test_analyze_returns_wording_check(self):
        r = app.test_client().post("/api/resume/analyze", json={"resume_text": WORDING_RESUME, "job_description": WORDING_JOB})
        w = r.get_json()["wording"]
        self.assertEqual(w["weak_phrases"][0]["phrase"], "responsible for")
        self.assertIn("team player", w["buzzwords"])
        self.assertTrue(w["bullets_without_results"])

    def test_cover_letter_uses_only_resume_facts(self):
        client = self.logged_in()
        r = client.post("/api/resume/cover-letter", json={
            "resume_text": WORDING_RESUME, "job_description": WORDING_JOB, "name": "Asha Rao",
            "company": "Acme", "job_title": "Data Analyst", "tone": "professional"})
        letter = r.get_json()["letter"]
        self.assertIn("Data Analyst position at Acme", letter)
        self.assertIn("3 years", letter)
        self.assertIn("40%", letter)
        self.assertNotIn("Kubernetes", letter)   # a skill the resume does not have
        self.assertTrue(letter.rstrip().endswith("Asha Rao"))
        for tone in ("enthusiastic", "concise", "nonsense"):
            ok = client.post("/api/resume/cover-letter", json={"resume_text": WORDING_RESUME, "job_description": WORDING_JOB, "tone": tone})
            self.assertEqual(ok.status_code, 200)
        self.assertEqual(client.post("/api/resume/cover-letter", json={"resume_text": WORDING_RESUME}).status_code, 400)

    def test_cover_letter_docx(self):
        self.assertEqual(app.test_client().post("/api/resume/cover-letter/docx", json={"text": "Hi"}).status_code, 401)
        r = self.logged_in().post("/api/resume/cover-letter/docx", json={"text": "Dear X,\n\nHello.\n\nSincerely,\nAsha"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data.startswith(b"PK"))

    def test_compare_orders_old_to_new_and_isolates_users(self):
        from backend.database import get_db_connection
        from backend.models.analysis_model import save_analysis
        res_old = {"match_score": 40, "ats_score": 50, "resume_skills": ["python"], "missing_skills": ["sql", "docker"]}
        res_new = {"match_score": 65, "ats_score": 70, "resume_skills": ["python", "sql"], "missing_skills": ["docker"]}
        # Real users, because PostgreSQL (unlike SQLite) enforces the foreign key from analyses to users.
        from backend.models.user_model import create_user
        owner = create_user("Cmp Owner", "cmp.owner@example.com", "x")
        stranger = create_user("Cmp Other", "cmp.other@example.com", "x")
        first = save_analysis(owner, "cv.pdf", "Analyst", res_old)
        second = save_analysis(owner, "cv.pdf", "Analyst", res_new)
        other = save_analysis(stranger, "x.pdf", "Other", res_old)
        client = self.logged_in(owner)
        # picked newest first on purpose: the result must still read old -> new
        c = client.get(f"/api/resume/compare?a={second}&b={first}").get_json()["comparison"]
        self.assertEqual(c["old"]["id"], first)
        self.assertEqual(c["scores"][0]["change"], 25)
        self.assertEqual(c["skills_added"], ["sql"])
        self.assertEqual(c["gaps_closed"], ["sql"])
        self.assertEqual(c["gaps_remaining"], ["docker"])
        self.assertIn("up by 25", c["verdict"])
        self.assertEqual(client.get(f"/api/resume/compare?a={first}&b={other}").status_code, 404)
        self.assertEqual(client.get(f"/api/resume/compare?a={first}&b={first}").status_code, 400)
        self.assertEqual(app.test_client().get(f"/api/resume/compare?a={first}&b={second}").status_code, 401)


class LandingTests(unittest.TestCase):
    def test_root_goes_to_landing_page_which_is_public(self):
        client = app.test_client()
        r = client.get("/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/frontend/index.html"))
        page = client.get("/frontend/index.html")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Match score", page.data)
        self.assertEqual(client.get("/css/landing.css").status_code, 200)
        self.assertEqual(client.get("/js/landing.js").status_code, 200)


class BuilderTests(unittest.TestCase):
    DATA = {
        "template": "modern", "accent": "#112233",
        "personal": {"name": "Asha Rao", "title": "Data Analyst", "email": "asha@example.com"},
        "summary": "Analyst with 3 years of experience.",
        "skills": "Python, SQL",
        "experience": [{"role": "Analyst", "company": "Acme", "dates": "2022 - now", "bullets": "- Built dashboards\n- Cut report time 40%"}],
        "education": [{"degree": "B.Sc.", "school": "State University", "dates": "2021", "details": ""}],
        "projects": [{"name": "Resume Analyzer", "details": "Flask app"}],
    }

    def test_requires_login(self):
        self.assertEqual(app.test_client().post("/api/resume/builder/docx", json=self.DATA).status_code, 401)

    def test_builds_docx_for_logged_in_user(self):
        client = app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = 1
        r = client.post("/api/resume/builder/docx", json=self.DATA)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data.startswith(b"PK"))  # a .docx is a zip file
        # Every template must export.
        for name in ("classic", "modern", "compact", "executive", "minimal", "banner", "elegant"):
            r = client.post("/api/resume/builder/docx", json=dict(self.DATA, template=name))
            self.assertEqual(r.status_code, 200, name)
        # Bad input must not crash the export.
        weird = {"template": "nope", "accent": "red", "experience": "x", "personal": []}
        self.assertEqual(client.post("/api/resume/builder/docx", json=weird).status_code, 200)
        self.assertEqual(client.post("/api/resume/builder/docx", json=[1]).status_code, 400)


class GoogleLoginTests(unittest.TestCase):
    CLAIMS = {"email": "g.user@example.com", "email_verified": True, "name": "G User"}

    def setUp(self):
        from unittest import mock
        self.mock = mock
        self.client = app.test_client()

    def test_not_configured(self):
        with self.mock.patch.object(config, "GOOGLE_CLIENT_ID", ""):
            self.assertEqual(self.client.get("/api/auth/config").get_json()["google_client_id"], "")
            self.assertEqual(self.client.post("/api/auth/google", json={"credential": "x"}).status_code, 503)

    def test_google_login_creates_user_and_session(self):
        with self.mock.patch.object(config, "GOOGLE_CLIENT_ID", "test-id"), \
                self.mock.patch("backend.routes.auth_routes._verify_google_token", return_value=self.CLAIMS):
            r = self.client.post("/api/auth/google", json={"credential": "token"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.get_json()["user"]["email"], "g.user@example.com")
            self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
            # Signing in again reuses the same account.
            again = app.test_client().post("/api/auth/google", json={"credential": "token"})
            self.assertEqual(again.get_json()["user"]["id"], r.get_json()["user"]["id"])

    def test_rejects_bad_token_missing_credential_and_unverified_email(self):
        with self.mock.patch.object(config, "GOOGLE_CLIENT_ID", "test-id"):
            self.assertEqual(self.client.post("/api/auth/google", json={}).status_code, 400)
            with self.mock.patch("backend.routes.auth_routes._verify_google_token", side_effect=ValueError("bad")):
                self.assertEqual(self.client.post("/api/auth/google", json={"credential": "x"}).status_code, 401)
            unverified = dict(self.CLAIMS, email_verified=False)
            with self.mock.patch("backend.routes.auth_routes._verify_google_token", return_value=unverified):
                self.assertEqual(self.client.post("/api/auth/google", json={"credential": "x"}).status_code, 401)


class AiTests(unittest.TestCase):
    def setUp(self):
        for k in ("ANTHROPIC_API_KEY", "AI_PROVIDER"):
            os.environ.pop(k, None)
        os.environ["AI_PROVIDER"] = "local"
        self.client = app.test_client()
        self.client.post("/api/auth/register", json={"name": "A", "email": "ai@example.com", "password": "secret123"})
        self.client.post("/api/auth/login", json={"email": "ai@example.com", "password": "secret123"})

    def tearDown(self):
        os.environ.pop("AI_PROVIDER", None)
        os.environ.pop("ANTHROPIC_API_KEY", None)

    def test_local_model_works_without_any_key(self):
        st = self.client.get("/api/resume/ai-status").get_json()
        self.assertTrue(st["enabled"]); self.assertEqual(st["provider"], "local")
        resume = RESUME + "\nResponsible for maintaining the reporting pipeline for the finance department."
        r = self.client.post("/api/resume/ai-review", json={"resume_text": resume, "job_description": JD})
        d = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(d["provider"], "local")
        rev = d["review"]
        self.assertTrue(rev["summary"] and rev["strengths"] and rev["interview_questions"])
        self.assertTrue(any(b["improved"].startswith("Managed") for b in rev["rewritten_bullets"]))
        self.assertTrue(rev["role_fit"])

    def test_related_skill_gets_partial_credit(self):
        from backend.services.local_ai import semantic_skill_score
        self.assertEqual(semantic_skill_score(["pytorch"], ["tensorflow", "sql"]), 25.0)

    def test_ollama_mocked(self):
        import json as _json
        from unittest import mock
        os.environ["AI_PROVIDER"] = "ollama"
        fake = {"message": {"content": _json.dumps({"summary": "OK", "strengths": ["a"], "improvements": ["b"],
                "rewritten_bullets": [], "tailored_summary": "t", "interview_questions": ["q"]})}}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return _json.dumps(fake).encode()

        with mock.patch("urllib.request.urlopen", return_value=Resp()) as m:
            r = self.client.post("/api/resume/ai-review", json={"resume_text": RESUME, "job_description": JD})
        self.assertEqual(r.get_json()["provider"], "ollama")
        self.assertIn("/api/chat", m.call_args[0][0].full_url)

    def test_anthropic_mocked_and_fallback(self):
        import json as _json
        from unittest import mock
        os.environ["AI_PROVIDER"] = "auto"; os.environ["ANTHROPIC_API_KEY"] = "k"
        fake = {"content": [{"type": "text", "text": _json.dumps({"summary": "Good", "strengths": [], "improvements": [],
                "rewritten_bullets": [], "tailored_summary": "", "interview_questions": []})}]}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return _json.dumps(fake).encode()

        with mock.patch("urllib.request.urlopen", return_value=Resp()):
            self.assertEqual(self.client.post("/api/resume/ai-review", json={"resume_text": RESUME, "job_description": JD}).get_json()["provider"], "anthropic")
        import urllib.error
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            self.assertEqual(self.client.post("/api/resume/ai-review", json={"resume_text": RESUME, "job_description": JD}).get_json()["provider"], "local")

    def test_login_required(self):
        self.assertEqual(app.test_client().post("/api/resume/ai-review", json={}).status_code, 401)


class TailorTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.client.post("/api/auth/register", json={"name": "T", "email": "tailor@example.com", "password": "secret123"})
        self.client.post("/api/auth/login", json={"email": "tailor@example.com", "password": "secret123"})

    def test_tailor_basic(self):
        r = self.client.post("/api/resume/tailor", json={"resume_text": RESUME, "job_description": JD})
        d = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertIn("tailored_text", d)
        self.assertIn("changes", d)
        self.assertGreater(len(d["changes"]), 0)
        self.assertGreater(d["score_after"], 0)
        self.assertEqual(d["provider"], "local")

    def test_tailor_confirmed_skills_only_missing(self):
        r = self.client.post("/api/resume/tailor", json={
            "resume_text": RESUME, "job_description": JD,
            "confirmed_skills": ["kubernetes", "python"]   # python is NOT missing; only k8s is accepted
        })
        d = r.get_json()
        self.assertIn("kubernetes", d["added_skills"])
        self.assertNotIn("python", d["added_skills"])

    def test_tailor_docx_download(self):
        r = self.client.post("/api/resume/tailor/docx", json={"text": RESUME})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content_type, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertGreater(len(r.data), 5000)

    def test_tailor_requires_login(self):
        self.assertEqual(app.test_client().post("/api/resume/tailor", json={"resume_text": RESUME, "job_description": JD}).status_code, 401)

    def test_tailor_validates_input(self):
        self.assertEqual(self.client.post("/api/resume/tailor", json={"resume_text": RESUME, "job_description": "   "}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
