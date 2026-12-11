"""Mock interview: services and API. Run: python -m unittest discover tests"""
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# test_api.py points the app at a temp database when it loads. If the app is already loaded (full run),
# reuse that setup; repointing here would leave the new file without tables.
if "backend.app" not in sys.modules:
    import backend.config as config
    config.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "interview.db")
    import backend.database as database
    database.DATABASE_PATH = config.DATABASE_PATH

from backend.app import app  # noqa: E402
from backend.services.interview import (  # noqa: E402
    MODES, build_questions, evaluate_answer, evaluate_local, normalize_mode, summarize,
)

RESUME = """Asha Rao
asha@example.com
Experience
Built dashboards in Power BI that reduced reporting time by 40%.
Developed ML models with scikit-learn and Pandas. Deployed Flask APIs on AWS.
Skills
Python, SQL, Pandas, Machine Learning, Flask, Git, Docker"""
JOB = "We need Python, SQL, Pandas, Power BI, AWS, Kubernetes and Tableau experience."

STRONG = ("For example, in my last project I built a pandas pipeline in Python that used a dictionary of lookups and a "
          "generator to stream large files, because loading everything into a list ran out of memory. I tested it with "
          "pytest, however the first version was slow, so I switched to vectorized operations instead of loops. The "
          "result was a 40% reduction in run time and we delivered the report two days earlier.")
WEAK = "I don't know, basically I just used it a bit."


class QuestionTests(unittest.TestCase):
    def test_each_mode_has_the_right_number_of_questions(self):
        for mode, cfg in MODES.items():
            qs = build_questions(RESUME, JOB, mode, seed=1)
            self.assertEqual(len(qs), cfg["questions"], mode)
            self.assertEqual([q["id"] for q in qs], list(range(1, len(qs) + 1)))

    def test_unknown_mode_falls_back_to_medium(self):
        self.assertEqual(normalize_mode("nonsense"), "medium")
        self.assertEqual(normalize_mode(None), "medium")
        self.assertEqual(normalize_mode("HARD"), "hard")

    def test_questions_use_resume_skills_and_the_gap(self):
        qs = build_questions(RESUME, JOB, "medium", seed=2)
        text = " ".join(q["text"] for q in qs).lower()
        self.assertTrue(any(s in text for s in ("python", "sql", "pandas")))
        gap = [q for q in qs if q["kind"] == "gap"]
        self.assertEqual(len(gap), 1)
        self.assertIn(gap[0]["skill"], ("kubernetes", "tableau", "aws", "power bi"))

    def test_hints_only_in_easy_and_medium(self):
        self.assertTrue(any(q["hint"] for q in build_questions(RESUME, JOB, "easy", seed=3)))
        self.assertTrue(any(q["hint"] for q in build_questions(RESUME, JOB, "medium", seed=3)))
        self.assertFalse(any(q["hint"] for q in build_questions(RESUME, JOB, "hard", seed=3)))

    def test_hard_questions_differ_from_easy(self):
        easy = {q["text"] for q in build_questions(RESUME, JOB, "easy", seed=4)}
        hard = {q["text"] for q in build_questions(RESUME, JOB, "hard", seed=4)}
        self.assertFalse(easy & hard)

    def test_resume_without_known_skills_still_gives_a_full_session(self):
        qs = build_questions("I am a nurse with ten years of ward experience.", "Hiring a nurse.", "hard", seed=5)
        self.assertEqual(len(qs), MODES["hard"]["questions"])


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.q = {"kind": "skill", "skill": "python", "text": "Tell me about Python.",
                  "concepts": ["list", "dictionary", "generator", "decorator", "pandas"]}

    def test_strong_beats_weak(self):
        for mode in MODES:
            strong = evaluate_local(self.q, STRONG, mode)["score"]
            weak = evaluate_local(self.q, WEAK, mode)["score"]
            self.assertGreater(strong, weak + 3, mode)

    def test_same_answer_is_scored_stricter_on_hard(self):
        middling = "I used Python and pandas in a project to clean data and it worked well for the team in the end."
        easy = evaluate_local(self.q, middling, "easy")["score"]
        medium = evaluate_local(self.q, middling, "medium")["score"]
        hard = evaluate_local(self.q, middling, "hard")["score"]
        self.assertGreater(easy, medium)
        self.assertGreaterEqual(medium, hard)

    def test_empty_answer_scores_zero(self):
        self.assertEqual(evaluate_local(self.q, "", "easy")["score"], 0.0)
        self.assertEqual(evaluate_local(self.q, "ok", "hard")["score"], 0.0)

    def test_score_is_always_between_0_and_10(self):
        for mode in MODES:
            for answer in (STRONG * 5, WEAK, "x " * 500):
                s = evaluate_local(self.q, answer, mode)["score"]
                self.assertTrue(0 <= s <= 10)

    def test_feedback_is_specific(self):
        r = evaluate_local(self.q, WEAK, "medium")
        self.assertTrue(r["improvements"])
        self.assertTrue(r["model_answer"])

    def test_behavioral_asks_for_story_structure(self):
        q = {"kind": "behavioral", "skill": None, "text": "Tell me about a failure.", "concepts": []}
        r = evaluate_local(q, "It was bad and I learned things from it over time while working there each day.", "medium")
        self.assertTrue(any("story" in i.lower() for i in r["improvements"]))

    def test_follow_up_only_for_medium_and_hard_when_answer_is_weak(self):
        okay = "I used Python for some scripting at work and it was fine for what we needed overall there."
        self.assertEqual(evaluate_answer(self.q, okay, "easy")[0]["follow_up"], "")
        self.assertTrue(evaluate_answer(self.q, okay, "hard")[0]["follow_up"])

    def test_unconfigured_llm_falls_back_to_local(self):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        result, used = evaluate_answer(self.q, STRONG, "medium", provider="anthropic")
        self.assertEqual(used, "local")
        self.assertGreater(result["score"], 5)


class SummaryTests(unittest.TestCase):
    def test_summary_averages_and_finds_weak_skills(self):
        s = summarize([{"kind": "skill", "skill": "sql", "score": 3},
                       {"kind": "skill", "skill": "python", "score": 9},
                       {"kind": "behavioral", "skill": None, "score": 6}], "medium")
        self.assertEqual(s["overall"], 6.0)
        self.assertEqual(s["practise"][0]["skill"], "sql")
        self.assertEqual(s["by_kind"]["skill"], 6.0)

    def test_summary_survives_bad_input(self):
        s = summarize([{"score": "abc"}, None, {"kind": "skill", "score": 99}], "hard")
        self.assertEqual(s["overall"], 10.0)
        self.assertEqual(summarize([], "easy")["overall"], 0.0)


class InterviewApiTests(unittest.TestCase):
    def logged_in(self):
        client = app.test_client()
        client.post("/api/auth/register", json={"name": "I", "email": "iv@example.com", "password": "secret123"})
        self.assertEqual(client.post("/api/auth/login", json={"email": "iv@example.com", "password": "secret123"}).status_code, 200)
        return client

    def test_modes_endpoint_is_public(self):
        d = app.test_client().get("/api/resume/interview/modes").get_json()
        self.assertEqual([m["id"] for m in d["modes"]], ["easy", "medium", "hard"])

    def test_login_required(self):
        c = app.test_client()
        self.assertEqual(c.post("/api/resume/interview/start", json={"resume_text": RESUME, "job_description": JOB}).status_code, 401)
        self.assertEqual(c.post("/api/resume/interview/answer", json={"question": {"text": "x"}, "answer": "y"}).status_code, 401)
        self.assertEqual(c.post("/api/resume/interview/summary", json={}).status_code, 401)

    def test_validation(self):
        c = self.logged_in()
        self.assertEqual(c.post("/api/resume/interview/start", json={"job_description": JOB}).status_code, 400)
        self.assertEqual(c.post("/api/resume/interview/start", json={"resume_text": RESUME}).status_code, 400)
        self.assertEqual(c.post("/api/resume/interview/answer", json={"answer": "hi"}).status_code, 400)
        self.assertEqual(c.post("/api/resume/interview/answer", json={"question": {"text": "q"}, "answer": "  "}).status_code, 400)

    def test_full_session_for_every_mode(self):
        c = self.logged_in()
        for mode in ("easy", "medium", "hard"):
            start = c.post("/api/resume/interview/start", json={"resume_text": RESUME, "job_description": JOB, "mode": mode, "job_title": "Data Analyst"})
            self.assertEqual(start.status_code, 200)
            d = start.get_json()
            self.assertEqual(d["mode"]["id"], mode)
            results = []
            for q in d["questions"]:
                r = c.post("/api/resume/interview/answer", json={"mode": mode, "question": q, "answer": STRONG})
                self.assertEqual(r.status_code, 200)
                ev = r.get_json()["evaluation"]
                self.assertTrue(0 <= ev["score"] <= 10)
                results.append({"kind": q["kind"], "skill": q["skill"], "score": ev["score"]})
            s = c.post("/api/resume/interview/summary", json={"mode": mode, "results": results}).get_json()["summary"]
            self.assertEqual(s["answered"], len(d["questions"]))

    def test_oversized_and_malformed_question_is_handled(self):
        c = self.logged_in()
        r = c.post("/api/resume/interview/answer", json={"mode": "hard", "answer": "word " * 3000,
                   "question": {"text": "q" * 5000, "kind": 5, "concepts": "not-a-list", "skill": ""}})
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# Browser test: real Flask server + real Chromium, no mocks.
# ---------------------------------------------------------------------------
try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "playwright not installed")
class InterviewPageTests(unittest.TestCase):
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

    def open_page(self, email):
        ctx = self.browser.new_context(viewport={"width": 1200, "height": 900})
        ctx.request.post(self.base + "/api/auth/register", data={"name": "B", "email": email, "password": "secret123"})
        ctx.request.post(self.base + "/api/auth/login", data={"email": email, "password": "secret123"})
        page = ctx.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(self.base + "/frontend/interview.html")
        page.fill("#resumeText", RESUME)
        page.fill("#jobDescription", JOB)
        return page

    def run_mode(self, mode, total, timer_visible, hint_visible, email):
        page = self.open_page(email)
        page.check(f"input[value='{mode}']", force=True)
        page.click("#startButton")
        page.wait_for_selector("#interviewStage:not([hidden])")
        self.assertEqual(page.inner_text("#progressLabel"), f"Question 1 of {total}")
        self.assertEqual(page.locator("#timer").is_visible(), timer_visible)
        self.assertEqual(page.locator("#hintButton").is_visible(), hint_visible)
        for number in range(total):
            page.fill("#answerText", STRONG + ("<img src=x onerror=window.__xss=1>" if number == 0 else ""))
            page.click("#submitButton")
            page.wait_for_selector("#feedbackCard:not([hidden])")
            self.assertTrue(0 <= float(page.inner_text("#scoreBadge")) <= 10)
            page.click("#nextButton")
        page.wait_for_selector("#resultStage:not([hidden])")
        self.assertEqual(page.locator("#reviewList li").count(), total)
        self.assertIsNone(page.evaluate("window.__xss"))                  # typed HTML was not executed
        self.assertEqual(page.locator("#reviewList img").count(), 0)
        self.assertEqual(self.errors, [])
        page.context.close()

    def test_easy_mode_full_flow(self):
        self.run_mode("easy", 5, timer_visible=False, hint_visible=True, email="e@example.com")

    def test_medium_mode_full_flow(self):
        self.run_mode("medium", 6, timer_visible=True, hint_visible=True, email="m@example.com")

    def test_hard_mode_full_flow(self):
        self.run_mode("hard", 7, timer_visible=True, hint_visible=False, email="h@example.com")

    def test_skip_and_empty_submit(self):
        page = self.open_page("s@example.com")
        page.click("#startButton")
        page.wait_for_selector("#interviewStage:not([hidden])")
        page.click("#submitButton")                                        # nothing typed
        self.assertIn("answer", page.inner_text("#interviewMessage").lower())
        page.click("#skipButton")
        self.assertEqual(page.inner_text("#progressLabel"), "Question 2 of 6")
        page.context.close()

    def test_setup_validation_and_mobile_layout(self):
        page = self.open_page("v@example.com")
        page.fill("#jobDescription", "")
        page.click("#startButton")
        self.assertIn("both", page.inner_text("#setupMessage").lower())
        page.set_viewport_size({"width": 375, "height": 800})
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
        page.context.close()
