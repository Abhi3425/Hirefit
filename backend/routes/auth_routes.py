import secrets

from flask import Blueprint, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash

from backend import config
from backend.models.user_model import (
    create_reset_token, create_user, get_user_by_email, get_valid_reset, set_password_after_reset,
    set_password_and_recovery, set_recovery_hash,
)
from backend.services.mailer import send_email
from backend.utils.rate_limit import allow_usage, is_blocked, record_failure, reset
from backend.utils.recovery import generate_code, hash_code, verify_code
from backend.utils.validators import is_valid_email


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json() or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({
            "status": "error",
            "message": "Name, email and password are required."
        }), 400

    if len(password) < 8:
        return jsonify({
            "status": "error",
            "message": "Password must contain at least 8 characters."
        }), 400

    if not is_valid_email(email):
        return jsonify({
            "status": "error",
            "message": "Please enter a valid email address."
        }), 400

    existing_user = get_user_by_email(email)

    if existing_user:
        return jsonify({
            "status": "error",
            "message": "Email is already registered."
        }), 409

    password_hash = generate_password_hash(password)

    # Shown to the person once; only its hash is stored. It is how they reset a forgotten password.
    recovery_code = generate_code()

    user_id = create_user(
        name,
        email,
        password_hash,
        hash_code(recovery_code)
    )

    return jsonify({
        "status": "success",
        "message": "Registration successful.",
        "user_id": user_id,
        "recovery_code": recovery_code
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "status": "error",
            "message": "Email and password are required."
        }), 400

    ip = request.remote_addr or "unknown"

    if is_blocked(ip, email):
        return jsonify({
            "status": "error",
            "message": "Too many failed attempts. Try again in a few minutes."
        }), 429

    user = get_user_by_email(email)

    if not user:
        record_failure(ip, email)
        return jsonify({
            "status": "error",
            "message": "Invalid email or password."
        }), 401

    if not check_password_hash(
        user["password_hash"],
        password
    ):
        record_failure(ip, email)
        return jsonify({
            "status": "error",
            "message": "Invalid email or password."
        }), 401

    reset(ip, email)

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]

    reply = {
        "status": "success",
        "message": "Login successful.",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }

    # Accounts made before recovery codes existed get one the first time they log in (shown once).
    if not user["recovery_hash"]:
        recovery_code = generate_code()
        set_recovery_hash(user["id"], hash_code(recovery_code))
        reply["recovery_code"] = recovery_code

    return jsonify(reply)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "status": "success",
        "message": "Logout successful."
    })

def _verify_google_token(credential):
    """Check a Google ID token's signature, expiry and audience; returns its claims.
    Raises ValueError if the token is invalid."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(
        credential,
        google_requests.Request(),
        config.GOOGLE_CLIENT_ID
    )


@auth_bp.route("/config", methods=["GET"])
def auth_config():
    """Lets the pages know whether to show the Google button, without hard-coding the client ID."""
    return jsonify({
        "status": "success",
        "google_client_id": config.GOOGLE_CLIENT_ID
    })


@auth_bp.route("/google", methods=["POST"])
def google_login():
    if not config.GOOGLE_CLIENT_ID:
        return jsonify({
            "status": "error",
            "message": "Google sign-in is not configured."
        }), 503

    data = request.get_json() or {}
    credential = data.get("credential", "")

    if not credential:
        return jsonify({
            "status": "error",
            "message": "Missing Google credential."
        }), 400

    try:
        claims = _verify_google_token(credential)
    except ValueError:
        return jsonify({
            "status": "error",
            "message": "Google sign-in failed. Please try again."
        }), 401

    email = (claims.get("email") or "").strip().lower()

    if not email or not claims.get("email_verified"):
        return jsonify({
            "status": "error",
            "message": "Your Google account email is not verified."
        }), 401

    user = get_user_by_email(email)

    if not user:
        name = (claims.get("name") or email.split("@")[0]).strip()

        # Google users have no password; store a random hash nobody can know.
        user_id = create_user(
            name,
            email,
            generate_password_hash(secrets.token_urlsafe(32))
        )
        user = get_user_by_email(email)

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]

    return jsonify({
        "status": "success",
        "message": "Login successful.",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    })


def _site_url():
    """Where the reset link points: APP_BASE_URL (or the address Render / Vercel provide). Only on your own computer is the
    request's host used, because a forged Host header could otherwise aim a victim's reset link at another site."""
    if config.APP_BASE_URL:
        return config.APP_BASE_URL
    return None if config.IS_PRODUCTION else request.host_url.rstrip("/")


def _is_local_dev():
    """True only on your own computer with no email set up: then the reset link is also shown on the page."""
    if config.BREVO_API_KEY or config.SMTP_HOST or config.IS_PRODUCTION:
        return False
    host = request.host.split(":")[0].strip("[]")
    return request.remote_addr in ("127.0.0.1", "::1") and host in ("127.0.0.1", "localhost", "::1")


@auth_bp.route("/forgot", methods=["POST"])
def forgot_password():
    data = request.get_json() or {}
    email = str(data.get("email", "")).strip().lower()

    if not is_valid_email(email):
        return jsonify({"status": "error", "message": "Please enter a valid email address."}), 400

    ip = request.remote_addr or "unknown"
    if not allow_usage(f"forgot-ip:{ip}", limit=8, window=3600):
        return jsonify({"status": "error", "message": "Too many requests. Try again later."}), 429

    # Same answer whether or not the email exists, so this cannot be used to find who has an account.
    dev_link = None
    if allow_usage(f"forgot-mail:{email}", limit=3, window=3600):
        user = get_user_by_email(email)
        base = _site_url()
        if user and base is None:
            print("[reset] not sent: set APP_BASE_URL to the public address of the site.", flush=True)
        elif user:
            token = create_reset_token(user["id"])
            link = f"{base}/frontend/reset_password.html?token={token}"
            send_email(
                email,
                "Reset your HireFit password",
                f"Hi {user['name']},\n\nSomeone asked to reset the password for your HireFit account.\n"
                f"Open this link within 1 hour to choose a new password:\n\n{link}\n\n"
                "If this was not you, ignore this email and your password stays the same.\n",
            )
            if _is_local_dev():
                dev_link = link

    reply = {
        "status": "success",
        "message": "If an account exists for that email, we have sent a reset link. It works for 1 hour."
    }
    if dev_link:
        reply["dev_reset_link"] = dev_link
    return jsonify(reply)


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json() or {}
    token = str(data.get("token", "")).strip()
    password = data.get("password", "")

    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"status": "error", "message": "Password must contain at least 8 characters."}), 400

    row = get_valid_reset(token) if token else None
    if not row:
        return jsonify({
            "status": "error",
            "message": "This reset link is invalid or has expired. Please request a new one."
        }), 400

    set_password_after_reset(row["user_id"], generate_password_hash(password))
    return jsonify({"status": "success", "message": "Password changed. You can log in now."})



def _bad_recovery():
    return jsonify({"status": "error", "message": "The email or recovery code is not correct."}), 400


@auth_bp.route("/reset-with-code", methods=["POST"])
def reset_with_code():
    """Forgot-password without email: the recovery code shown at sign-up proves it is the account owner."""
    data = request.get_json() or {}
    email = str(data.get("email", "")).strip().lower()
    code = str(data.get("recovery_code", ""))
    password = data.get("password", "")

    if not is_valid_email(email):
        return jsonify({"status": "error", "message": "Please enter a valid email address."}), 400

    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"status": "error", "message": "Password must contain at least 8 characters."}), 400

    # Every attempt counts, right or wrong, so guessing codes is not practical.
    ip = request.remote_addr or "unknown"
    if not allow_usage(f"recovery-ip:{ip}", limit=20, window=3600) or not allow_usage(f"recovery-mail:{email}", limit=5, window=3600):
        return jsonify({"status": "error", "message": "Too many attempts. Please try again in an hour."}), 429

    user = get_user_by_email(email)
    if not verify_code(code, user["recovery_hash"] if user else None) or not user:
        return _bad_recovery()

    new_code = generate_code()
    set_password_and_recovery(user["id"], generate_password_hash(password), hash_code(new_code))
    return jsonify({
        "status": "success",
        "message": "Password changed. Your old recovery code no longer works, so save the new one.",
        "recovery_code": new_code
    })


@auth_bp.route("/recovery-code", methods=["POST"])
def new_recovery_code():
    """A logged-in person can replace a lost recovery code (needs their password)."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"status": "error", "message": "Not logged in."}), 401

    email = session.get("user_email", "")
    user = get_user_by_email(email)
    if not user or user["id"] != user_id:
        return jsonify({"status": "error", "message": "Not logged in."}), 401

    if not allow_usage(f"recovery-new:{user_id}", limit=5, window=3600):
        return jsonify({"status": "error", "message": "Too many attempts. Please try again later."}), 429

    password = (request.get_json() or {}).get("password", "")
    if not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
        return jsonify({"status": "error", "message": "That password is not correct."}), 403

    code = generate_code()
    set_recovery_hash(user_id, hash_code(code))
    return jsonify({"status": "success", "recovery_code": code})
