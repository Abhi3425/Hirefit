"""Public one-time demo of the mock interview. No account needed.

One run per visitor is remembered in the signed session cookie. That is a friendly limit, not a security
boundary (clearing cookies resets it), so starts are also capped per IP address per day.
"""
from flask import Blueprint, jsonify, request, session

from backend.services.demo import (
    SAMPLE_JOB, SAMPLE_JOB_TITLE, SAMPLE_RESUME, public_questions, question_by_id,
)
from backend.services.interview import evaluate_local, summarize
from backend.utils.rate_limit import allow_usage
from backend.utils.validators import clean_input_text

demo_bp = Blueprint("demo", __name__, url_prefix="/api/demo")

MAX_STARTS_PER_IP_PER_DAY = 5
MAX_ANSWER_CHARS = 1500


def _error(message, status=400, **extra):
    return jsonify({"status": "error", "message": message, **extra}), status


def _client_ip():
    # Behind Render's proxy the real address is the first X-Forwarded-For entry.
    forwarded = request.headers.get("X-Forwarded-For", "")
    return (forwarded.split(",")[0].strip() if forwarded else request.remote_addr) or "unknown"


@demo_bp.route("/status", methods=["GET"])
def demo_status():
    return jsonify({"status": "success", "used": bool(session.get("demo_done"))})


@demo_bp.route("/start", methods=["POST"])
def demo_start():
    if session.get("demo_done"):
        return _error("You have already tried the demo. Create a free account to run unlimited interviews.",
                      403, used=True)
    if not allow_usage(f"demo:{_client_ip()}", limit=MAX_STARTS_PER_IP_PER_DAY, window=86400):
        return _error("The demo has been used a lot from this network today. Create a free account to continue.",
                      429)
    session["demo_started"] = True
    session["demo_scores"] = {}
    return jsonify({
        "status": "success",
        "job_title": SAMPLE_JOB_TITLE,
        "job_description": SAMPLE_JOB,
        "resume_text": SAMPLE_RESUME,
        "questions": public_questions(),
    })


@demo_bp.route("/answer", methods=["POST"])
def demo_answer():
    if session.get("demo_done"):
        return _error("The demo is finished. Create a free account to continue.", 403, used=True)
    if not session.get("demo_started"):
        return _error("Start the demo first.", 400)

    data = request.get_json(silent=True) or {}
    try:
        question = question_by_id(int(data.get("question_id")))
    except (TypeError, ValueError):
        question = None
    if not question:
        return _error("Unknown question.")

    scores = session.get("demo_scores") or {}
    if str(question["id"]) in scores:
        return _error("You already answered this question in the demo.", 409)

    answer = clean_input_text(data.get("answer"), MAX_ANSWER_CHARS)
    if not answer.strip():
        return _error("Type an answer, or use the sample answer.")

    # Always the free offline scorer: the public demo never calls a paid AI provider.
    evaluation = evaluate_local(question, answer, question["mode"])
    if question["mode"] != "easy" and evaluation["score"] < 7 and evaluation["word_count"] >= 5:
        evaluation["follow_up"] = "Push further: what was the weakest point of your approach?"
    evaluation.setdefault("follow_up", "")

    scores[str(question["id"])] = evaluation["score"]
    session["demo_scores"] = scores
    return jsonify({"status": "success", "provider": "local", "evaluation": evaluation})


@demo_bp.route("/finish", methods=["POST"])
def demo_finish():
    if not session.get("demo_started"):
        return _error("Start the demo first.", 400)
    scores = session.get("demo_scores") or {}
    results = []
    for key, score in scores.items():
        question = question_by_id(int(key))
        if question:
            results.append({"kind": question["kind"], "skill": question["skill"], "score": score})
    if not results:
        return _error("Answer at least one question to see your results.")
    session["demo_done"] = True      # one time: further starts are refused
    session.pop("demo_started", None)
    return jsonify({"status": "success", "summary": summarize(results, "medium"), "scores": scores})
