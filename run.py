"""Local dev:  python run.py  ->  http://127.0.0.1:5000  (production runs gunicorn, see render.yaml)"""
from backend.app import app
from backend.config import FLASK_PORT, IS_PRODUCTION

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=FLASK_PORT, debug=not IS_PRODUCTION, use_reloader=False)
