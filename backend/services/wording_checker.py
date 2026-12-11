"""Wording check: weak phrases, buzzwords, first-person pronouns and bullets without results.

Everything here is rule based and works offline. It points at the exact lines to fix.
"""
import re

from backend.services.suggestion_engine import ACTION_VERBS, METRIC_RE

BULLET_START = re.compile(r"^\s*[-*\u2022\u25cf\u25aa\u2013]\s*")

WEAK_PHRASES = {
    "responsible for": "Say what you did, not what you were responsible for (for example 'Managed', 'Led').",
    "worked on": "'Worked on' is vague. Use a specific verb such as 'built' or 'tested'.",
    "helped with": "Say how you helped and what changed as a result.",
    "helped to": "Say how you helped and what changed as a result.",
    "duties included": "Replace the duty with the result it produced.",
    "tasked with": "Start with the action you took instead.",
    "assisted in": "Say what you personally did.",
    "involved in": "Say what your part was.",
}

BUZZWORDS = (
    "team player", "hard-working", "hardworking", "hard working", "results-driven", "results driven",
    "detail-oriented", "detail oriented", "self-motivated", "go-getter", "synergy", "think outside the box",
    "fast learner", "passionate", "dynamic",
)

FIRST_PERSON = re.compile(r"\b(i|my|me|myself)\b", re.I)


def _lines(text):
    return [l.strip() for l in text.splitlines() if l.strip()]


def _is_bullet(line):
    """A bullet is a marked line, or a sentence-like line that starts with a verb."""
    if BULLET_START.match(line):
        return True
    first = re.sub(r"[^a-z]", "", line.split(" ", 1)[0].lower())
    return len(line.split()) >= 6 and first in ACTION_VERBS


def _clip(line, size=140):
    line = BULLET_START.sub("", line)
    return line if len(line) <= size else line[:size].rstrip() + "..."


def check_wording(resume_text):
    lines = _lines(resume_text)
    lowered_lines = [(l, l.lower()) for l in lines]

    weak = []
    for line, low in lowered_lines:
        for phrase, tip in WEAK_PHRASES.items():
            if re.search(rf"\b{re.escape(phrase)}\b", low):
                weak.append({"phrase": phrase, "line": _clip(line), "tip": tip})
                break

    low_text = resume_text.lower()
    buzz = sorted({w for w in BUZZWORDS if w in low_text})

    bullets = [l for l in lines if _is_bullet(l)]
    without_results = [_clip(l) for l in bullets if not METRIC_RE.search(l)]
    first_person = sum(len(FIRST_PERSON.findall(l)) for l in lines if len(l.split()) > 3)
    long_bullets = [_clip(l, 100) for l in bullets if len(l.split()) > 35]

    return {
        "weak_phrases": weak[:8],
        "buzzwords": buzz,
        "bullet_count": len(bullets),
        "bullets_without_results": without_results[:6],
        "bullets_without_results_count": len(without_results),
        "first_person_count": first_person,
        "long_bullets": long_bullets[:3],
    }


def wording_tips(wording):
    tips = []
    if wording["weak_phrases"]:
        tips.append("Replace weak phrases like '" + wording["weak_phrases"][0]["phrase"]
                    + "' with a strong action verb (see the Wording check).")
    if wording["buzzwords"]:
        tips.append("Cut buzzwords (" + ", ".join(wording["buzzwords"][:3])
                    + "). Show the skill with a result instead of claiming it.")
    count, total = wording["bullets_without_results_count"], wording["bullet_count"]
    if total >= 3 and count / total > 0.6:
        tips.append(f"{count} of {total} bullet points have no number. Add a size, a percentage or a time saved.")
    if wording["first_person_count"] >= 3:
        tips.append("Remove 'I' and 'my'. Resumes read better in short, verb-first phrases.")
    return tips
