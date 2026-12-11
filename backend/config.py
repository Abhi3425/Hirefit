import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

DATABASE_PATH = os.path.join(
    BASE_DIR,
    "database",
    "resume_analyzer.db"
)

ON_VERCEL = bool(os.getenv("VERCEL"))

# Vercel's filesystem is read-only except /tmp, so resumes are staged there (and deleted right after text extraction).
UPLOAD_FOLDER = "/tmp/uploads" if ON_VERCEL else os.path.join(
    BASE_DIR,
    "uploads"
)

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
IS_PRODUCTION = os.getenv("FLASK_ENV", "").lower() == "production" or bool(os.getenv("RENDER")) or ON_VERCEL

if ON_VERCEL and not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be set on Vercel (use a free Neon Postgres): the SQLite file cannot be written there.")

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

if not SECRET_KEY:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY must be set in production.")
    SECRET_KEY = "resume-analyzer-development-key"  # local development only

# "Continue with Google" is shown only when this is set (Google Cloud Console > OAuth client ID, type Web).
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

# Vercel rejects any request body over 4.5 MB with its own error page (before the app can answer), so stay under it there.
MAX_UPLOAD_MB = 4 if ON_VERCEL else 5
FLASK_PORT = int(os.getenv("PORT", "5000"))

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500",
    ).split(",")
    if o.strip()
]

# AI review (optional): set ANTHROPIC_API_KEY in .env to enable. AI_MODEL overrides the default model.

# Password-reset emails. Two ways to send, checked in this order:
#   1. BREVO_API_KEY  - Brevo's HTTPS API (works on Render's free plan, which blocks SMTP ports).
#   2. SMTP_HOST      - plain SMTP (local use, or a paid Render plan).
# With neither set, the reset link is printed in the server console instead (handy locally).
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
# Must be an address you verified as a sender in Brevo, e.g. "HireFit <you@gmail.com>".
MAIL_FROM = os.getenv("MAIL_FROM", "").strip() or SMTP_USER or "HireFit <no-reply@localhost>"
# Public address of the site, used inside the email link. Render sets RENDER_EXTERNAL_URL itself.
def _vercel_url():
    """Vercel's own system variables hold a bare domain (no https://). The production domain is preferred."""
    host = os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL") or ""
    return f"https://{host.strip()}" if host.strip() else ""


APP_BASE_URL = (os.getenv("APP_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or _vercel_url()).strip().rstrip("/")
