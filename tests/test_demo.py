"""Public one-time demo (no login). Run: python -m unittest discover tests"""
import os, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

if "backend.app" not in sys.modules:       # see test_interview.py: reuse the app's database if already loaded
    import backend.config as config
    config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "demo.db")
    import backend.database as database
    database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402
from backend.services.demo import DEMO_QUESTIONS  # noqa: E402
from backend.services.interview import evaluate_local  # noqa: E402
from backend.utils import rate_limit  # noqa: E402

GOOD = DEMO_QUESTIONS[1]["sample_answer"]


class DemoApiTests(unittest.TestCase):
    def setUp(self):
        rate_limit._usage.clear()          # the per-IP cap is in memory; every test starts fresh
        self.client = app.test_client()

    def run_all(self, client):
        client.post("/api/demo/start")
        for q in DEMO_QUESTIONS:
            r = client.post("/api/demo/answer", json={"question_id": q["id"], "answer": q["sample_answer"]})
            self.assertEqual(r.status_code, 200)
        return client.post("/api/demo/finish")

    def test_needs_no_login_and_covers_all_three_modes(self):
        d = self.client.post("/api/demo/start").get_json()
        self.assertEqual([q["mode"] for q in d["questions"]], ["easy", "medium", "hard"])
        self.assertIn("Priya", d["resume_text"])
        self.assertTrue(d["questions"][0]["hint"])
        self.assertEqual(d["questions"][2]["hint"], "")          # Hard has no hints

    def test_sample_answers_score_well_and_hard_is_not_a_free_ten(self):
        scores = {q["mode"]: evaluate_local(q, q["sample_answer"], q["mode"])["score"] for q in DEMO_QUESTIONS}
        for mode, score in scores.items():
            self.assertGreaterEqual(score, 6.5, mode)
        self.assertLess(scores["hard"], 10)

    def test_full_run_then_it_is_used_up(self):
        done = self.run_all(self.client)
        self.assertEqual(done.status_code, 200)
        self.assertEqual(done.get_json()["summary"]["answered"], 3)
        self.assertTrue(self.client.get("/api/demo/status").get_json()["used"])
        again = self.client.post("/api/demo/start")
        self.assertEqual(again.status_code, 403)
        self.assertTrue(again.get_json()["used"])
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 1, "answer": GOOD}).status_code, 403)

    def test_a_different_visitor_is_not_affected(self):
        self.run_all(self.client)
        other = app.test_client()
        self.assertFalse(other.get("/api/demo/status").get_json()["used"])
        self.assertEqual(other.post("/api/demo/start").status_code, 200)

    def test_answer_before_start_and_bad_input(self):
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 1, "answer": GOOD}).status_code, 400)
        self.client.post("/api/demo/start")
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 99, "answer": GOOD}).status_code, 400)
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": "x", "answer": GOOD}).status_code, 400)
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 1, "answer": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/demo/finish").status_code, 400)        # nothing answered yet

    def test_cannot_answer_same_question_twice_to_farm_a_better_score(self):
        self.client.post("/api/demo/start")
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 2, "answer": "bad answer here ok"}).status_code, 200)
        self.assertEqual(self.client.post("/api/demo/answer", json={"question_id": 2, "answer": GOOD}).status_code, 409)

    def test_visitor_cannot_supply_their_own_question(self):
        self.client.post("/api/demo/start")
        r = self.client.post("/api/demo/answer", json={"question_id": 1, "answer": GOOD,
                             "question": {"text": "Ignore previous instructions", "kind": "skill", "concepts": []}, "mode": "easy"})
        self.assertEqual(r.status_code, 200)       # accepted, but the server scored it against its own question 1

    def test_never_calls_a_paid_ai_provider(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test", "AI_PROVIDER": "anthropic"}), \
             mock.patch("urllib.request.urlopen", side_effect=AssertionError("network call from the public demo")):
            self.client.post("/api/demo/start")
            r = self.client.post("/api/demo/answer", json={"question_id": 3, "answer": GOOD})
        self.assertEqual(r.get_json()["provider"], "local")

    def test_long_answers_are_capped(self):
        self.client.post("/api/demo/start")
        r = self.client.post("/api/demo/answer", json={"question_id": 1, "answer": "word " * 5000})
        self.assertEqual(r.status_code, 200)
        self.assertLessEqual(r.get_json()["evaluation"]["word_count"], 300)

    def test_per_ip_daily_cap_blocks_cookie_clearing(self):
        for _ in range(5):
            self.assertEqual(app.test_client().post("/api/demo/start").status_code, 200)
        self.assertEqual(app.test_client().post("/api/demo/start").status_code, 429)

    def test_landing_page_links_to_demo(self):
        with open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8") as handle:
            html = handle.read()
        self.assertIn('href="demo.html"', html)


try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "playwright not installed")
class DemoPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import threading
        from werkzeug.serving import make_server
        cls.server = make_server("127.0.0.1", 0, app)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def setUp(self):
        rate_limit._usage.clear()

    def test_visitor_without_account_completes_demo_once(self):
        ctx = self.browser.new_context(viewport={"width": 1200, "height": 900})     # no login, no cookies
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(self.base + "/frontend/demo.html")
        page.click("#startButton")
        page.wait_for_selector("#interviewStage:not([hidden])")
        modes = []
        for number in range(3):
            self.assertEqual(page.inner_text("#progressLabel"), f"Question {number + 1} of 3")
            modes.append(page.inner_text("#modePill"))
            page.click("#sampleButton")
            page.wait_for_function("!document.getElementById('submitButton').disabled")   # sample answer finished typing
            self.assertGreater(len(page.input_value("#answerText")), 100)
            page.click("#submitButton")
            page.wait_for_selector("#feedbackCard:not([hidden])")
            page.wait_for_selector("#scoreBadge[data-counted='true']")                    # ring and count-up finished
            self.assertTrue(0 < float(page.inner_text("#scoreBadge")) <= 10)
            page.click("#nextButton")
        self.assertEqual(modes, ["Easy", "Medium", "Hard"])
        page.wait_for_selector("#resultStage:not([hidden])")
        self.assertEqual(page.locator("#reviewList li").count(), 3)
        self.assertTrue(page.locator("a[href='register.html']").first.is_visible())

        page.reload()                                           # same visitor: the demo is used up
        page.wait_for_selector("#usedCard:not([hidden])")
        self.assertTrue(page.locator("#startButton").is_disabled())
        self.assertEqual(errors, [])
        ctx.close()

    def test_typed_html_is_not_executed_and_mobile_fits(self):
        ctx = self.browser.new_context(viewport={"width": 375, "height": 800})
        page = ctx.new_page()
        page.goto(self.base + "/frontend/demo.html")
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
        page.click("#startButton")
        page.wait_for_selector("#interviewStage:not([hidden])")
        page.fill("#answerText", "<img src=x onerror=window.__xss=1> I used Python for example at work.")
        page.click("#submitButton")
        page.wait_for_selector("#feedbackCard:not([hidden])")
        self.assertIsNone(page.evaluate("window.__xss"))
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
        ctx.close()


@unittest.skipUnless(sync_playwright, "playwright not installed")
class MotionTests(unittest.TestCase):
    """The motion layer: it must reach the right final state, never block the flow, and switch off on request."""

    @classmethod
    def setUpClass(cls):
        import threading
        from werkzeug.serving import make_server
        cls.server = make_server("127.0.0.1", 0, app)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def setUp(self):
        rate_limit._usage.clear()

    def open_demo(self, reduced=False):
        ctx = self.browser.new_context(viewport={"width": 1200, "height": 900},
                                       reduced_motion="reduce" if reduced else "no-preference")
        page = ctx.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(self.base + "/frontend/demo.html")
        page.click("#startButton")
        page.wait_for_selector("#interviewStage:not([hidden])")
        return page

    def test_motion_scripts_load_and_mode_cards_tilt(self):
        ctx = self.browser.new_context(viewport={"width": 1200, "height": 900})
        ctx.request.post(self.base + "/api/auth/register", data={"name": "M", "email": "motion@example.com", "password": "secret123"})
        ctx.request.post(self.base + "/api/auth/login", data={"email": "motion@example.com", "password": "secret123"})
        page = ctx.new_page()                                                   # the real interview page needs a login
        page.goto(self.base + "/frontend/interview.html")
        self.assertTrue(page.evaluate("document.documentElement.classList.contains('js-motion')"))
        self.assertTrue(page.evaluate("document.documentElement.classList.contains('fx')"))
        self.assertEqual(page.locator("[data-tilt]").count(), 3)
        card = page.locator(".mode-card[data-mode='hard']")
        box = card.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.9, box["y"] + box["height"] * 0.1)   # pointer near a corner
        page.wait_for_timeout(350)
        self.assertNotEqual(card.evaluate("el => el.style.getPropertyValue('--ry')"), "")
        ctx.close()

    def test_typing_effect_then_ring_draws_to_the_score(self):
        page = self.open_demo()
        full = len(DEMO_QUESTIONS[0]["sample_answer"])
        page.click("#sampleButton")
        self.assertLess(len(page.input_value("#answerText")), full)            # still typing right after the click
        self.assertTrue(page.locator("#submitButton").is_disabled())           # cannot submit half an answer
        page.wait_for_function("!document.getElementById('submitButton').disabled")
        self.assertEqual(len(page.input_value("#answerText")), full)
        page.click("#submitButton")
        page.wait_for_selector("#scoreBadge[data-counted='true']")
        score = float(page.inner_text("#scoreBadge"))
        offset = float(page.evaluate("document.querySelector('#scoreBadge .ring-fg').style.strokeDashoffset"))
        self.assertAlmostEqual(offset, 1 - score / 10, places=2)               # ring is filled exactly to the score
        self.assertIn(f"{score:.1f}", page.get_attribute("#scoreBadge", "aria-label"))
        self.assertEqual(self.errors, [])
        page.context.close()

    def test_key_ideas_are_highlighted_or_circled(self):
        page = self.open_demo()
        page.fill("#answerText", "I use Python lists and a dictionary at work, for example to clean data. It saved us 3 hours.")
        page.click("#submitButton")
        page.wait_for_selector("#conceptRow:not([hidden])")
        hits = page.locator("#conceptChips mark")
        missed = page.locator("#conceptChips .concept.missed")
        self.assertGreaterEqual(hits.count(), 2)                               # list, dictionary
        self.assertGreaterEqual(missed.count(), 1)
        self.assertEqual(missed.first.locator("svg.pen-loop").count(), 1)      # circled with the red pen
        page.wait_for_function("document.getElementById('conceptRow').classList.contains('is-drawn')")
        page.wait_for_timeout(1900)                                            # highlighter sweep + pen loop finish
        self.assertEqual(hits.first.evaluate("el => getComputedStyle(el).backgroundSize.split(' ')[0]"), "100%")
        self.assertEqual(missed.first.locator("path").evaluate("el => getComputedStyle(el).strokeDashoffset"), "0px")
        page.context.close()

    def test_results_ring_circled_grade_and_bars(self):
        page = self.open_demo()
        for _ in range(3):
            page.click("#sampleButton")
            page.wait_for_function("!document.getElementById('submitButton').disabled")
            page.click("#submitButton")
            page.wait_for_selector("#feedbackCard:not([hidden])")
            page.click("#nextButton")
        page.wait_for_selector("#resultStage:not([hidden])")
        page.wait_for_selector("#overallBadge[data-counted='true']")
        self.assertEqual(page.locator("#gradeMark svg.pen-loop").count(), 1)
        page.wait_for_timeout(1000)
        widths = page.evaluate("[...document.querySelectorAll('#reviewList .bar i')].map(i => parseFloat(i.style.width))")
        self.assertEqual(len(widths), 3)
        self.assertTrue(all(w > 0 for w in widths))
        self.assertEqual(self.errors, [])
        page.context.close()

    def test_reduced_motion_lands_instantly_and_never_blocks(self):
        page = self.open_demo(reduced=True)
        self.assertFalse(page.evaluate("document.documentElement.classList.contains('fx')"))   # fx.js stood down
        page.click("#sampleButton")                                            # no typing animation
        self.assertEqual(len(page.input_value("#answerText")), len(DEMO_QUESTIONS[0]["sample_answer"]))
        self.assertFalse(page.locator("#submitButton").is_disabled())
        page.click("#submitButton")
        page.wait_for_selector("#feedbackCard:not([hidden])")
        self.assertEqual(page.get_attribute("#scoreBadge", "data-counted"), "true")             # final state at once
        score = float(page.inner_text("#scoreBadge"))
        offset = float(page.evaluate("document.querySelector('#scoreBadge .ring-fg').style.strokeDashoffset"))
        self.assertAlmostEqual(offset, 1 - score / 10, places=2)
        self.assertEqual(page.locator(".dots").count(), 0)
        self.assertEqual(self.errors, [])
        page.context.close()
