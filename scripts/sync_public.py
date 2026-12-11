"""Copy the static site into public/ so Vercel serves it from its CDN instead of waking the Python function for every
page, stylesheet and script. Run after editing anything in frontend/, css/, js/, assets/ or index.html:

    python scripts/sync_public.py

tests/test_public_sync.py fails if public/ is out of date, so a stale copy cannot be deployed by accident.
Only these folders are copied; backend code, tests and .env files never reach public/.
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
FOLDERS = ("frontend", "css", "js", "assets")
FILES = ("index.html",)


def sync():
    if os.path.isdir(PUBLIC):
        shutil.rmtree(PUBLIC)
    os.makedirs(PUBLIC)
    for folder in FOLDERS:
        shutil.copytree(os.path.join(ROOT, folder), os.path.join(PUBLIC, folder),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    for name in FILES:
        shutil.copy2(os.path.join(ROOT, name), os.path.join(PUBLIC, name))
    return PUBLIC


if __name__ == "__main__":
    count = sum(len(files) for _, _, files in os.walk(sync()))
    print(f"public/ updated: {count} files")
