import logging
import os
import uuid

from flask import Blueprint, Response, jsonify, request, send_file, session
from werkzeug.utils import secure_filename

from backend.config import UPLOAD_FOLDER
from backend.models.analysis_model import (
    delete_all_analyses, delete_analysis, get_analysis, list_analyses, save_analysis,
)
from backend.services.resume_matcher import cosine_similarity, keyword_coverage, overall_score
from backend.services.resume_parser import ALLOWED_EXTENSIONS, extract_resume_text
from backend.services.skill_extractor import analyze_skills
from backend.services.suggestion_engine import analyze_quality, build_suggestions
from backend.services.ai_service import AIUnavailable, active_provider, ai_available, review_resume
from backend.services.comparison import compare_analyses
from backend.services.cover_letter import build_cover_letter_docx, generate_cover_letter
from backend.services.docx_builder import build_docx
from backend.services.resume_builder import build_builder_docx
from backend.services.experience_checker import check_experience
from backend.services.interview import (
    build_questions, evaluate_answer, mode_info, normalize_mode, summarize,
)
from backend.services.report_builder import build_report_html
from backend.services.local_ai import semantic_skill_score
from backend.services.resume_tailor import tailor_resume
from backend.services.skill_categories import categorize, learning_tips
from backend.services.text_preprocessor import word_count
from backend.services.wording_checker import check_wording, wording_tips
from backend.utils.rate_limit import allow_usage
from backend.utils.validators import clean_input_text

log = logging.getLogger(__name__)

resume_bp = Blueprint("resume", __name__, url_prefix="/api/resume")


def _error(message, status=400, **extra):
    return jsonify({"status": "error", "message": message, **extra}), status


def _login_required():
    return session.get("user_id")


# ---------------------------------------------------------
# UPLOAD - text is extracted, then the file is deleted
# ---------------------------------------------------------
@resume_bp.route("/upload", methods=["POST"])
def upload_resume():
    if "resume" not in request.files:
        return _error("Please upload a resume file.")

    file = request.files["resume"]
    if not file.filename:
        return _error("No file selected.")

    original_name = secure_filename(file.filename)
    extension = os.path.splitext(original_name)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        return _error("Only PDF and DOCX files are allowed.")

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    # Unique name: avoids overwriting other users' files.
    file_path = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4().hex}{extension}")
    file.save(file_path)

    try:
        extracted_text = extract_resume_text(file_path)
    except Exception:
        log.exception("Resume text extraction failed")
        return _error("Unable to extract text from the resume. Please check the file is a valid PDF or DOCX.", 500)
    finally:
        # Resumes are personal data - keep only the extracted text.
        if os.path.exists(file_path):
            os.remove(file_path)

    if not extracted_text.strip():
        return _error("No readable text was found in the resume. Scanned PDFs are not supported yet.")

    return jsonify({
        "status": "success",
        "message": "Resume uploaded successfully.",
        "filename": original_name,
        "text": extracted_text,
    }), 200


# ---------------------------------------------------------
# ANALYZE
# ---------------------------------------------------------
@resume_bp.route("/analyze", methods=["POST"])
def analyze_resume():
    try:
        data = request.get_json(silent=True)
        if not data:
            return _error("No analysis data received.")

        resume_text = clean_input_text(data.get("resume_text"))
        job_description = clean_input_text(data.get("job_description"))

        if not resume_text.strip():
            return _error("Resume text is empty.")
        if not job_description.strip():
            return _error("Job description is empty.")

        skills = analyze_skills(resume_text, job_description)
        coverage = keyword_coverage(resume_text, job_description)
        similarity = cosine_similarity(resume_text, job_description)
        quality = analyze_quality(resume_text)

        has_job_skills = bool(skills["job_skills"])
        final_score = overall_score(
            skills["skill_match_score"], similarity, coverage["score"], has_job_skills
        )
        suggestions = build_suggestions(
            quality, skills["skill_match_score"], skills["missing_skills"], coverage["missing"]
        )

        result = {
            "status": "success",
            "message": "Resume analyzed successfully.",

            # main score (blend of skills, keywords and text similarity)
            "match_score": final_score,
            "skill_match_score": skills["skill_match_score"],
            "keyword_match_score": coverage["score"],
            "similarity_score": similarity,
            "ats_score": quality["ats_score"],

            "resume_skills": skills["resume_skills"],
            "job_skills": skills["job_skills"],
            "matched_skills": skills["matched_skills"],
            "missing_skills": skills["missing_skills"],

            # keys the existing frontend already reads
            "matched_keywords": skills["matched_skills"],
            "missing_keywords": skills["missing_skills"],
            "matched_words": coverage["matched"],
            "missing_words": coverage["missing"],
            "recommendations": suggestions,

            "resume_word_count": word_count(resume_text),
            "job_description_word_count": word_count(job_description),

            # new quality details
            "sections": quality["sections"],
            "contact": quality["contact"],
            "action_verbs": quality["action_verbs"],
            "metrics_found": quality["metrics_found"],

            "semantic_skill_score": semantic_skill_score(skills["resume_skills"], skills["job_skills"]),
            "experience": check_experience(resume_text, job_description),
            "resume_skill_categories": categorize(skills["resume_skills"]),
            "missing_skill_categories": categorize(skills["missing_skills"]),
            "learning_tips": learning_tips(skills["missing_skills"]),
        }
        result["wording"] = check_wording(resume_text)
        result["recommendations"].extend(wording_tips(result["wording"]))
        exp = result["experience"]
        if exp["status"] in ("below", "unknown"):
            result["recommendations"].append(exp["message"])

        # Save to server-side history when the user is logged in
        user_id = _login_required()
        if user_id:
            result["analysis_id"] = save_analysis(
                user_id,
                clean_input_text(data.get("resume_name"), 200) or "Resume",
                clean_input_text(data.get("job_title"), 200) or "Job description",
                result,
            )

        return jsonify(result), 200

    except Exception:
        log.exception("Resume analysis failed")
        return _error("Unable to analyze the resume.", 500)


# ---------------------------------------------------------
# HISTORY (server-side, per user)
# ---------------------------------------------------------
@resume_bp.route("/history", methods=["GET"])
def history():
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    return jsonify({"status": "success", "history": list_analyses(user_id)})


@resume_bp.route("/history", methods=["DELETE"])
def history_clear():
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    deleted = delete_all_analyses(user_id)
    return jsonify({"status": "success", "deleted": deleted})


@resume_bp.route("/history/<int:analysis_id>", methods=["GET"])
def history_item(analysis_id):
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    item = get_analysis(user_id, analysis_id)
    if not item:
        return _error("Analysis not found.", 404)
    return jsonify({"status": "success", "analysis": item})


@resume_bp.route("/history/<int:analysis_id>", methods=["DELETE"])
def history_delete(analysis_id):
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    if not delete_analysis(user_id, analysis_id):
        return _error("Analysis not found.", 404)
    return jsonify({"status": "success", "message": "Analysis deleted."})


@resume_bp.route("/history/<int:analysis_id>/report", methods=["GET"])
def history_report(analysis_id):
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    item = get_analysis(user_id, analysis_id)
    if not item:
        return _error("Analysis not found.", 404)
    return Response(
        build_report_html(item), mimetype="text/html",
        headers={"Content-Disposition": f'attachment; filename="resume-report-{analysis_id}.html"'},
    )


@resume_bp.route("/stats", methods=["GET"])
def stats():
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    rows = list_analyses(user_id, limit=1000)
    scores = [r["match_score"] for r in rows if r["match_score"] is not None]
    return jsonify({"status": "success", "total": len(rows),
                    "average_score": round(sum(scores) / len(scores), 2) if scores else 0,
                    "best_score": max(scores) if scores else 0,
                    "latest_score": scores[0] if scores else 0})


# ---------------------------------------------------------
# AI REVIEW - built-in local model by default; Ollama / Claude if configured
# ---------------------------------------------------------
@resume_bp.route("/ai-status", methods=["GET"])
def ai_status():
    return jsonify({"status": "success", "enabled": ai_available(), "provider": active_provider()})


@resume_bp.route("/ai-review", methods=["POST"])
def ai_review():
    user_id = _login_required()
    if not user_id:
        return _error("Please log in to use AI review.", 401)

    data = request.get_json(silent=True) or {}
    resume_text = clean_input_text(data.get("resume_text"))
    job_description = clean_input_text(data.get("job_description"))
    if not resume_text.strip() or not job_description.strip():
        return _error("Resume text and job description are required.")

    provider = active_provider()
    # Only paid / heavy providers are rate limited; the built-in model is free to run.
    if provider != "local" and not allow_usage(f"ai:{user_id}", limit=10, window=3600):
        return _error("AI review limit reached (10 per hour). Please try again later.", 429)

    analysis = analyze_skills(resume_text, job_description)
    analysis["match_score"] = analysis["skill_match_score"]
    quality = analyze_quality(resume_text)
    coverage = keyword_coverage(resume_text, job_description)
    analysis["recommendations"] = build_suggestions(
        quality, analysis["skill_match_score"], analysis["missing_skills"], coverage["missing"]
    )
    try:
        review, used = review_resume(resume_text, job_description, analysis, quality)
    except AIUnavailable as error:
        return _error(str(error), 503)
    return jsonify({"status": "success", "provider": used, "review": review})


# ---------------------------------------------------------
# TAILOR RESUME TO A JOB DESCRIPTION
# ---------------------------------------------------------
@resume_bp.route("/tailor", methods=["POST"])
def tailor():
    user_id = _login_required()
    if not user_id:
        return _error("Please log in to tailor your resume.", 401)

    data = request.get_json(silent=True) or {}
    resume_text = clean_input_text(data.get("resume_text"))
    job_description = clean_input_text(data.get("job_description"))
    if not resume_text.strip() or not job_description.strip():
        return _error("Resume text and job description are required.")

    analysis = analyze_skills(resume_text, job_description)
    # Only skills the job asks for AND the resume lacks can be confirmed by the user.
    wanted = data.get("confirmed_skills") if isinstance(data.get("confirmed_skills"), list) else []
    confirmed = [str(s).lower().strip() for s in wanted if str(s).lower().strip() in analysis["missing_skills"]]

    use_llm = active_provider() != "local" and allow_usage(f"ai:{user_id}", limit=10, window=3600)
    result = tailor_resume(resume_text, job_description, analysis, confirmed, use_llm=use_llm)

    after = analyze_skills(result["tailored_text"], job_description)
    result.update({
        "status": "success",
        "score_before": analysis["skill_match_score"],
        "score_after": after["skill_match_score"],
        "added_skills": confirmed,
        "still_missing": [s for s in analysis["missing_skills"] if s not in confirmed],
    })
    return jsonify(result)


@resume_bp.route("/tailor/docx", methods=["POST"])
def tailor_docx():
    if not _login_required():
        return _error("Please log in to download your resume.", 401)
    text = clean_input_text((request.get_json(silent=True) or {}).get("text"))
    if not text.strip():
        return _error("No resume text to export.")
    return send_file(
        build_docx(text), as_attachment=True, download_name="tailored-resume.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


# ---------------------------------------------------------
# RESUME BUILDER - structured form data -> DOCX
# ---------------------------------------------------------
@resume_bp.route("/builder/docx", methods=["POST"])
def builder_docx():
    if not _login_required():
        return _error("Please log in to download your resume.", 401)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("No resume data to export.")
    return send_file(
        build_builder_docx(data), as_attachment=True, download_name="resume.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


# ---------------------------------------------------------
# COMPARE two saved analyses (older -> newer)
# ---------------------------------------------------------
@resume_bp.route("/compare", methods=["GET"])
def compare():
    user_id = _login_required()
    if not user_id:
        return _error("Not logged in.", 401)
    try:
        first, second = int(request.args.get("a", "")), int(request.args.get("b", ""))
    except ValueError:
        return _error("Choose two analyses to compare.")
    if first == second:
        return _error("Choose two different analyses.")
    one, two = get_analysis(user_id, first), get_analysis(user_id, second)
    if not one or not two:
        return _error("Analysis not found.", 404)
    # Always compare older -> newer, whatever order the person picked them in.
    old, new = sorted((one, two), key=lambda item: (item["created_at"], item["id"]))
    return jsonify({"status": "success", "comparison": compare_analyses(old, new)})


# ---------------------------------------------------------
# COVER LETTER - draft from resume + job description, then DOCX
# ---------------------------------------------------------
@resume_bp.route("/cover-letter", methods=["POST"])
def cover_letter():
    data = request.get_json(silent=True) or {}
    resume_text = clean_input_text(data.get("resume_text"))
    job_description = clean_input_text(data.get("job_description"))
    if not resume_text.strip():
        return _error("Add your resume text first.")
    if not job_description.strip():
        return _error("Add the job description first.")
    letter = generate_cover_letter(
        resume_text, job_description,
        name=data.get("name"), company=data.get("company"), job_title=data.get("job_title"),
        manager=data.get("manager"), tone=data.get("tone"), why_company=data.get("why_company"),
        contact=data.get("contact"),
    )
    return jsonify({"status": "success", "letter": letter})


@resume_bp.route("/cover-letter/docx", methods=["POST"])
def cover_letter_docx():
    if not _login_required():
        return _error("Please log in to download your letter.", 401)
    text = clean_input_text((request.get_json(silent=True) or {}).get("text"), 8000)
    if not text.strip():
        return _error("No letter to export.")
    return send_file(
        build_cover_letter_docx(text), as_attachment=True, download_name="cover-letter.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


# ---------------------------------------------------------
# MOCK INTERVIEW - Easy / Medium / Hard. Stateless: the page keeps the session.
# ---------------------------------------------------------
@resume_bp.route("/interview/modes", methods=["GET"])
def interview_modes():
    return jsonify({"status": "success", "modes": mode_info(), "provider": active_provider()})


@resume_bp.route("/interview/start", methods=["POST"])
def interview_start():
    if not _login_required():
        return _error("Please log in to start an interview.", 401)
    data = request.get_json(silent=True) or {}
    resume_text = clean_input_text(data.get("resume_text"))
    job_description = clean_input_text(data.get("job_description"))
    if not resume_text.strip():
        return _error("Add your resume text first.")
    if not job_description.strip():
        return _error("Add the job description first.")
    mode = normalize_mode(data.get("mode"))
    questions = build_questions(resume_text, job_description, mode, job_title=clean_input_text(data.get("job_title"), 80))
    info = next(m for m in mode_info() if m["id"] == mode)
    return jsonify({"status": "success", "mode": info, "questions": questions, "provider": active_provider()})


@resume_bp.route("/interview/answer", methods=["POST"])
def interview_answer():
    user_id = _login_required()
    if not user_id:
        return _error("Please log in to continue the interview.", 401)
    data = request.get_json(silent=True) or {}
    question = data.get("question")
    if not isinstance(question, dict) or not str(question.get("text", "")).strip():
        return _error("Question is missing.")
    answer = clean_input_text(data.get("answer"), 4000)
    if not answer.strip():
        return _error("Type or speak an answer first.")

    # Only a paid or heavy provider is rate limited; the offline evaluator is free to run.
    provider = active_provider()
    if provider != "local" and not allow_usage(f"interview:{user_id}", limit=60, window=3600):
        provider = "local"

    safe_question = {
        "kind": str(question.get("kind", "skill"))[:20],
        "skill": (str(question["skill"])[:60] if question.get("skill") else None),
        "text": str(question["text"])[:600],
        "concepts": [str(c)[:40] for c in (question.get("concepts") or [])[:10]] if isinstance(question.get("concepts"), list) else [],
    }
    evaluation, used = evaluate_answer(safe_question, answer, data.get("mode"), provider)
    return jsonify({"status": "success", "provider": used, "evaluation": evaluation})


@resume_bp.route("/interview/summary", methods=["POST"])
def interview_summary():
    if not _login_required():
        return _error("Please log in to see your results.", 401)
    data = request.get_json(silent=True) or {}
    results = data.get("results") if isinstance(data.get("results"), list) else []
    return jsonify({"status": "success", "summary": summarize(results, data.get("mode"))})
