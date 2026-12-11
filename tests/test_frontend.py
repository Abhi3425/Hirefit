"""Browser tests: the pages run against a mocked API, so no server is needed.
Needs `pip install playwright` and `playwright install chromium`; skipped if missing.
Run: python -m unittest tests.test_frontend"""
import json, os, unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

FRONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
RESULT = {
    "status": "success", "match_score": 72, "ats_score": 80, "similarity_score": 60, "keyword_match_score": 50,
    "metrics_found": 3, "resume_skills": ["python", "sql"], "job_skills": ["python", "sql", "kubernetes"],
    "matched_skills": ["python", "sql"], "missing_skills": ["kubernetes"], "matched_keywords": ["data"],
    "missing_keywords": ["cluster"], "recommendations": ["Add Kubernetes if you have used it."],
    "sections": {"experience": True, "skills": False}, "contact": {"email": True},
    "resume_word_count": 120, "job_word_count": 80, "message": "Resume analyzed successfully.",
}


@unittest.skipUnless(sync_playwright, "playwright not installed")
class FrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def page(self, name, session=None, width=1280, reduced=False):
        ctx = self.browser.new_context(viewport={"width": width, "height": 900},
                                       reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page()
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        # Logged-in user for /auth/me, everything else unavailable.
        pg.route("**/api/**", lambda r: r.fulfill(
            status=200 if "/auth/me" in r.request.url else 401, content_type="application/json",
            body=json.dumps({"status": "success", "user": {"name": "Test User", "email": "t@example.com"}})))
        if session:
            pg.add_init_script("".join(f"sessionStorage.setItem({k!r}, {json.dumps(json.dumps(v))});" for k, v in session.items()))
        pg.goto("file://" + os.path.join(FRONT, name))
        return pg

    def test_login_page_renders_and_validates(self):
        pg = self.page("login.html")
        self.assertEqual(pg.inner_text("h1"), "Log in")
        self.assertTrue(pg.locator("#email").is_visible())
        self.assertEqual(pg.locator(".auth-backdrop iframe").count(), 1)
        # The mocked API has no Google client ID, so the Google button stays hidden.
        self.assertFalse(pg.locator("#googleBlock").is_visible())
        self.assertEqual(self.errors, [])

    def test_register_page_has_four_fields(self):
        pg = self.page("register.html")
        self.assertEqual(pg.locator("#registerForm input").count(), 4)
        self.assertEqual(self.errors, [])

    def test_analysis_shows_score_and_skill_marks(self):
        pg = self.page("analysis.html", {"analysisResult": RESULT, "analysisRequest": {"resume_text": "x", "job_description": "y"}})
        pg.wait_for_function("document.getElementById('matchScore').textContent.trim() === '72%'", timeout=4000)
        self.assertEqual(pg.locator("#matchedSkills .keyword.matched").count(), 2)
        self.assertEqual(pg.locator("#missingSkills .keyword.missing").count(), 1)
        self.assertEqual(pg.locator(".score-card").get_attribute("data-tone"), "high")
        self.assertEqual(self.errors, [])

    def test_reduced_motion_shows_final_state_immediately(self):
        pg = self.page("analysis.html", {"analysisResult": RESULT}, reduced=True)
        self.assertEqual(pg.inner_text("#matchScore").strip(), "72%")

    def test_mobile_has_no_horizontal_scroll(self):
        for name, sess in (("analysis.html", {"analysisResult": RESULT}), ("dashboard.html", None), ("login.html", None), ("history.html", None)):
            pg = self.page(name, sess, width=375)
            pg.wait_for_timeout(300)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 376, name)

    def test_dashboard_numbered_steps_and_upload_state(self):
        pg = self.page("dashboard.html")
        self.assertEqual(pg.locator(".dashboard-card.step").count(), 3)
        self.assertEqual(pg.locator("#analyzeButton").is_disabled(), True)


if __name__ == "__main__":
    unittest.main()
