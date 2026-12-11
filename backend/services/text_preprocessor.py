"""Text cleaning and tokenising helpers shared by the analysis services."""
import re

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "of", "to", "in", "on", "at", "by", "for",
    "with", "from", "as", "is", "are", "was", "were", "be", "been", "being", "it", "its",
    "this", "that", "these", "those", "we", "you", "your", "our", "their", "they", "he",
    "she", "i", "my", "me", "will", "can", "should", "would", "could", "may", "must",
    "have", "has", "had", "do", "does", "did", "not", "no", "so", "than", "then", "also",
    "into", "about", "over", "per", "via", "etc", "using", "use", "used", "work", "working",
    "job", "role", "required", "requirements", "requirement", "experience", "years", "year",
    "ability", "strong", "good", "excellent", "knowledge", "skills", "skill", "responsible",
    "responsibilities", "candidate", "looking", "team", "company", "preferred", "plus",
    "including", "such", "other", "all", "any", "more", "within", "across", "new",
}

_TOKEN_RE = re.compile(r"[a-z][a-z0-9+#.\-]*[a-z0-9+#]|[a-z]")


def clean_text(text):
    """Lower-case, strip control characters and collapse whitespace."""
    if not text:
        return ""
    text = text.replace("\u2022", " ").replace("\u00a0", " ")
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def tokenize(text, remove_stop_words=True):
    """Return a list of lower-case tokens (keeps c++, c#, node.js, scikit-learn)."""
    tokens = _TOKEN_RE.findall((text or "").lower())
    tokens = [t.strip(".-") for t in tokens]
    if remove_stop_words:
        tokens = [t for t in tokens if t and t not in STOP_WORDS and len(t) > 1]
    return [t for t in tokens if t]


def ngrams(tokens, n=2):
    return [" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def word_count(text):
    return len(re.findall(r"\S+", text or ""))
