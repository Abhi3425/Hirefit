import os

from flask import Flask, jsonify, redirect, send_from_directory, session
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.config import BASE_DIR, CORS_ORIGINS, IS_PRODUCTION, MAX_UPLOAD_MB, SECRET_KEY
from backend.database import initialize_database
from backend.routes.auth_routes import auth_bp
from backend.routes.demo_routes import demo_bp
from backend.routes.resume_routes import resume_bp


app = Flask(__name__)

# Behind Render's proxy, trust one hop of X-Forwarded-* so request.remote_addr is the real visitor IP
# (otherwise every rate limit would treat all visitors as one person) and HTTPS is detected.
if IS_PRODUCTION:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.config["SECRET_KEY"] = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = IS_PRODUCTION

# Allow the local frontend to use Flask session cookies
CORS(
    app,
    supports_credentials=True,
    resources={r"/api/*": {"origins": CORS_ORIGINS}}
)

initialize_database()

app.register_blueprint(auth_bp)
app.register_blueprint(resume_bp)
app.register_blueprint(demo_bp)


@app.errorhandler(413)
def file_too_large(_error):
    return jsonify({
        "status": "error",
        "message": f"File too large. Maximum size is {MAX_UPLOAD_MB} MB."
    }), 413


# The pages, styles and scripts are served by Flask, so one URL runs the whole app
# and the browser calls /api/... on the same origin.
for _folder in ("frontend", "css", "js", "assets"):
    def _make(folder):
        def serve(filename):
            return send_from_directory(os.path.join(BASE_DIR, folder), filename)
        serve.__name__ = "static_" + folder
        return serve
    app.add_url_rule(f"/{_folder}/<path:filename>", view_func=_make(_folder))


@app.route("/", methods=["GET"])
def index():
    return redirect("/frontend/index.html")


@app.route("/health", methods=["GET"])
def home():
    return jsonify({
        "status": "success",
        "message": "HireFit Backend Running Successfully!"
    })


@app.route("/api/auth/me", methods=["GET"])
def current_user():

    user_id = session.get("user_id")

    if not user_id:
        return jsonify({
            "status": "error",
            "message": "Not logged in."
        }), 401

    return jsonify({
        "status": "success",
        "user": {
            "id": user_id,
            "name": session.get("user_name"),
            "email": session.get("user_email")
        }
    })
