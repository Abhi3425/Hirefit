"""Pure-python TF-IDF cosine similarity + keyword coverage (no heavy ML dependencies)."""
import math
from collections import Counter

from backend.services.text_preprocessor import tokenize, ngrams


def _features(text):
    tokens = tokenize(text)
    return tokens + ngrams(tokens, 2)


def _tfidf(counter, doc_freq, n_docs):
    return {
        term: (1 + math.log(freq)) * (math.log((1 + n_docs) / (1 + doc_freq[term])) + 1)
        for term, freq in counter.items()
    }


def cosine_similarity(resume_text, job_text):
    """TF-IDF cosine similarity between resume and job description, 0-100."""
    a, b = Counter(_features(resume_text)), Counter(_features(job_text))
    if not a or not b:
        return 0.0
    doc_freq = Counter()
    for c in (a, b):
        doc_freq.update(c.keys())
    va, vb = _tfidf(a, doc_freq, 2), _tfidf(b, doc_freq, 2)
    dot = sum(va[t] * vb[t] for t in va.keys() & vb.keys())
    norm = math.sqrt(sum(v * v for v in va.values())) * math.sqrt(sum(v * v for v in vb.values()))
    return round(100 * dot / norm, 2) if norm else 0.0


def keyword_coverage(resume_text, job_text, top_n=25):
    """Share of the job description's most important terms found in the resume."""
    job_tokens = tokenize(job_text)
    if not job_tokens:
        return {"score": 0.0, "matched": [], "missing": []}
    freq = Counter(job_tokens)
    top = [w for w, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))][:top_n]
    resume_set = set(tokenize(resume_text))
    matched = [w for w in top if w in resume_set]
    missing = [w for w in top if w not in resume_set]
    return {"score": round(100 * len(matched) / len(top), 2), "matched": matched, "missing": missing}


def overall_score(skill_score, similarity, keyword_score, has_job_skills=True):
    """Weighted blend. Falls back to text signals when the JD has no recognised skills."""
    if has_job_skills:
        score = 0.55 * skill_score + 0.25 * keyword_score + 0.20 * min(similarity * 2.5, 100)
    else:
        score = 0.60 * keyword_score + 0.40 * min(similarity * 2.5, 100)
    return round(max(0.0, min(score, 100.0)), 2)
