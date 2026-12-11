"""public/ is what Vercel serves from its CDN. It is a copy of frontend/, css/, js/, assets/ and index.html,
so it must never be stale or contain anything else. Fix a failure with:  python scripts/sync_public.py"""
import filecmp
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from sync_public import FILES, FOLDERS, PUBLIC  # noqa: E402


def _files(base):
    found = set()
    for folder, _, names in os.walk(base):
        for name in names:
            if name.endswith(".pyc") or name == ".DS_Store":
                continue
            found.add(os.path.relpath(os.path.join(folder, name), base))
    return found


class PublicSyncTests(unittest.TestCase):
    def test_public_matches_the_sources(self):
        self.assertTrue(os.path.isdir(PUBLIC), "public/ is missing: run python scripts/sync_public.py")
        expected = set(FILES)
        for folder in FOLDERS:
            expected |= {os.path.join(folder, f) for f in _files(os.path.join(ROOT, folder))}
        actual = _files(PUBLIC)
        self.assertEqual(sorted(expected - actual), [], "missing from public/: run python scripts/sync_public.py")
        self.assertEqual(sorted(actual - expected), [], "unexpected files in public/")
        stale = [f for f in sorted(expected) if not filecmp.cmp(os.path.join(ROOT, f), os.path.join(PUBLIC, f), shallow=False)]
        self.assertEqual(stale, [], "public/ is out of date: run python scripts/sync_public.py")

    def test_no_backend_code_secrets_or_tests_are_published(self):
        for path in _files(PUBLIC):
            self.assertFalse(path.endswith((".py", ".env", ".db", ".md", ".yaml", ".json")), path)
            self.assertFalse(path.startswith(("backend", "tests", "database", "uploads", ".")), path)

    def test_vercel_config_is_valid_and_matches_the_entry_point(self):
        import json
        with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as handle:
            config = json.load(handle)
        self.assertIn("app.py", config["functions"])
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "app.py")))
        self.assertGreaterEqual(config["functions"]["app.py"]["maxDuration"], 30)
        self.assertIn("public/**", config["functions"]["app.py"]["excludeFiles"])


if __name__ == "__main__":
    unittest.main()
