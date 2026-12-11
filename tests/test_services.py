"""Unit tests for the scoring services and helpers. Run: python -m unittest discover tests"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services.skill_extractor import extract_skills
from backend.services.resume_matcher import cosine_similarity
from backend.services.experience_checker import required_years, stated_years
from backend.services.text_preprocessor import word_count
from backend.utils import rate_limit
from backend.utils.validators import is_valid_email


class SkillTests(unittest.TestCase):
    def test_aliases_resolve_to_one_name(self):
        skills = extract_skills("Worked with JS, ReactJS and Postgres on k8s")
        for s in ("javascript", "react", "postgresql", "kubernetes"):
            self.assertIn(s, skills)

    def test_no_false_positive_inside_words(self):
        self.assertNotIn("java", extract_skills("I enjoy javascript"))

    def test_empty_text(self):
        self.assertEqual(list(extract_skills("")), [])


class MatcherTests(unittest.TestCase):
    def test_identical_text_scores_higher_than_unrelated(self):
        same = cosine_similarity("python sql data pipelines", "python sql data pipelines")
        diff = cosine_similarity("python sql data pipelines", "nursing patient care ward")
        self.assertGreater(same, diff)
        self.assertGreaterEqual(diff, 0)

    def test_empty_input_is_safe(self):
        self.assertEqual(cosine_similarity("", "python"), 0)


class ExperienceTests(unittest.TestCase):
    def test_required_years_takes_smallest(self):
        self.assertEqual(required_years("3-5 years of Python, 2+ years of SQL"), 2)

    def test_none_when_absent(self):
        self.assertIsNone(required_years("Great team player"))

    def test_stated_years(self):
        self.assertEqual(stated_years("I have 4 years of experience"), 4)


class HelperTests(unittest.TestCase):
    def test_word_count(self):
        self.assertEqual(word_count("one two  three"), 3)

    def test_email_validation(self):
        self.assertTrue(is_valid_email("a@b.co"))
        self.assertFalse(is_valid_email("not-an-email"))

    def test_login_throttle_blocks_after_five_failures(self):
        ip, email = "9.9.9.9", "throttle@example.com"
        rate_limit.reset(ip, email)
        for _ in range(5):
            rate_limit.record_failure(ip, email)
        self.assertTrue(rate_limit.is_blocked(ip, email))
        rate_limit.reset(ip, email)
        self.assertFalse(rate_limit.is_blocked(ip, email))


if __name__ == "__main__":
    unittest.main()
