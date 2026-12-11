"""Compare two saved analyses (an older one and a newer one)."""

SCORES = (
    ("match_score", "Match score"),
    ("skill_match_score", "Skill match"),
    ("keyword_match_score", "Keyword coverage"),
    ("similarity_score", "Text similarity"),
    ("ats_score", "ATS readiness"),
)


def _set(result, key):
    return {str(x) for x in (result.get(key) or [])}


def _delta(old, new):
    if old is None or new is None:
        return None
    return round(new - old, 1)


def compare_analyses(old, new):
    """old and new are rows from get_analysis(): id, resume_name, job_title, created_at, result."""
    a, b = old["result"], new["result"]

    scores = []
    for key, label in SCORES:
        before, after = a.get(key), b.get(key)
        scores.append({"key": key, "label": label, "before": before, "after": after, "change": _delta(before, after)})

    skills_before, skills_after = _set(a, "resume_skills"), _set(b, "resume_skills")
    missing_before, missing_after = _set(a, "missing_skills"), _set(b, "missing_skills")

    def head(item):
        return {"id": item["id"], "resume_name": item["resume_name"],
                "job_title": item["job_title"], "created_at": item["created_at"]}

    change = _delta(a.get("match_score"), b.get("match_score"))
    if change is None:
        verdict = "These analyses cannot be compared."
    elif change > 0:
        verdict = f"Your match score went up by {change} points."
    elif change < 0:
        verdict = f"Your match score went down by {abs(change)} points."
    else:
        verdict = "Your match score did not change."

    same_job = (old["job_title"] or "").strip().lower() == (new["job_title"] or "").strip().lower()

    return {
        "old": head(old),
        "new": head(new),
        "same_job": same_job,
        "verdict": verdict,
        "scores": scores,
        "skills_added": sorted(skills_after - skills_before),
        "skills_removed": sorted(skills_before - skills_after),
        "gaps_closed": sorted(missing_before - missing_after),
        "gaps_opened": sorted(missing_after - missing_before),
        "gaps_remaining": sorted(missing_before & missing_after),
    }
