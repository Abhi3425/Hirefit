import re


# =========================================================
# SKILL DATABASE
# =========================================================

SKILLS = [

    # Programming Languages
    "python",
    "java",
    "javascript",
    "typescript",
    "c++",
    "c#",
    "php",
    "ruby",
    "kotlin",
    "swift",

    # Web Development
    "html",
    "css",
    "react",
    "angular",
    "vue",
    "node.js",
    "express",
    "django",
    "flask",
    "next.js",

    # Databases
    "sql",
    "mysql",
    "postgresql",
    "mongodb",
    "oracle",
    "sqlite",

    # Data Analysis
    "excel",
    "power bi",
    "tableau",
    "pandas",
    "numpy",
    "matplotlib",
    "seaborn",

    # Machine Learning / AI
    "machine learning",
    "deep learning",
    "artificial intelligence",
    "natural language processing",
    "nlp",
    "computer vision",
    "scikit-learn",
    "tensorflow",
    "keras",
    "pytorch",

    # Data Science
    "data science",
    "data analysis",
    "data visualization",
    "statistics",
    "feature engineering",
    "data preprocessing",

    # Cloud
    "aws",
    "azure",
    "google cloud",
    "gcp",

    # DevOps
    "docker",
    "kubernetes",
    "git",
    "github",
    "gitlab",
    "jenkins",

    # Big Data
    "spark",
    "hadoop",
    "kafka",

    # SAP
    "sap",
    "sap abap",
    "sap hana",

    # Other
    "rest api",
    "linux",
    "agile",
    "scrum",
    "ci/cd",
    "microservices",
    "graphql",
    "redis",
    "fastapi",
    "spring boot",
    "bootstrap",
    "tailwind",
    "jira",
    "figma",
    "etl",
    "data warehousing",
    "snowflake",
    "bigquery",
    "airflow",
    "xgboost",
    "opencv",
    "generative ai",
    "llm",
    "langchain",
    "unit testing",
    "oop",
    "golang",
    "c programming",
    "problem solving",
    "communication",
    "leadership"
]

# Aliases are rewritten to their canonical skill before matching,
# so "JS", "ReactJS" or "Postgres" all count as the real skill.
SKILL_ALIASES = {
    "js": "javascript",
    "ts": "typescript",
    "reactjs": "react",
    "react.js": "react",
    "vuejs": "vue",
    "vue.js": "vue",
    "angularjs": "angular",
    "nodejs": "node.js",
    "node": "node.js",
    "expressjs": "express",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "ml": "machine learning",
    "dl": "deep learning",
    "k8s": "kubernetes",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "powerbi": "power bi",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "amazon web services": "aws",
    "google cloud platform": "gcp",
    "restful api": "rest api",
    "restful apis": "rest api",
    "rest apis": "rest api",
    "apis": "rest api",
    "c sharp": "c#",
    "cicd": "ci/cd",
    "object oriented programming": "oop",
    "large language model": "llm",
    "large language models": "llm",
    "golang": "go",
}


# =========================================================
# NORMALIZE TEXT
# =========================================================

def normalize_text(text):

    if not text:
        return ""

    text = text.lower()

    # Keep letters, numbers and common programming symbols
    text = re.sub(
        r"[^a-z0-9+#./\- ]",
        " ",
        text
    )

    # Remove multiple spaces
    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# =========================================================
# EXTRACT SKILLS
# =========================================================

def _compile(term):
    return re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])")


_ALL_TERMS = {s.lower(): s.lower() for s in SKILLS}
_ALL_TERMS.update({a: c for a, c in SKILL_ALIASES.items()})
_PATTERNS = [(_compile(term), canon) for term, canon in _ALL_TERMS.items()]


def extract_skills(text):

    text = normalize_text(text)

    found = set()

    for pattern, canonical in _PATTERNS:

        if pattern.search(text):

            found.add(canonical)

    # "go" is only accepted through its unambiguous alias "golang"
    return sorted(found)


# =========================================================
# FIND MATCHED SKILLS
# =========================================================

def find_matched_skills(
    resume_text,
    job_description
):

    resume_skills = set(
        extract_skills(resume_text)
    )

    job_skills = set(
        extract_skills(job_description)
    )

    matched = resume_skills.intersection(
        job_skills
    )

    return sorted(matched)


# =========================================================
# FIND MISSING SKILLS
# =========================================================

def find_missing_skills(
    resume_text,
    job_description
):

    resume_skills = set(
        extract_skills(resume_text)
    )

    job_skills = set(
        extract_skills(job_description)
    )

    missing = job_skills - resume_skills

    return sorted(missing)


# =========================================================
# CALCULATE SKILL MATCH SCORE
# =========================================================

def calculate_skill_match(
    resume_text,
    job_description
):

    resume_skills = set(
        extract_skills(resume_text)
    )

    job_skills = set(
        extract_skills(job_description)
    )

    # No skills found in job description
    if not job_skills:
        return 0

    matched_skills = resume_skills.intersection(
        job_skills
    )

    score = (
        len(matched_skills)
        / len(job_skills)
    ) * 100

    return round(score, 2)


# =========================================================
# COMPLETE SKILL ANALYSIS
# =========================================================

def analyze_skills(
    resume_text,
    job_description
):

    resume_skills = extract_skills(
        resume_text
    )

    job_skills = extract_skills(
        job_description
    )

    matched_skills = sorted(
        set(resume_skills)
        .intersection(job_skills)
    )

    missing_skills = sorted(
        set(job_skills)
        - set(resume_skills)
    )

    score = calculate_skill_match(
        resume_text,
        job_description
    )

    return {

        "resume_skills": resume_skills,

        "job_skills": job_skills,

        "matched_skills": matched_skills,

        "missing_skills": missing_skills,

        "skill_match_score": score

    }


# =========================================================
# TEST
# =========================================================

if __name__ == "__main__":

    resume = """
    I have experience in Python, Pandas,
    NumPy, Machine Learning and Flask.
    """

    job = """
    We are looking for Python, SQL,
    Pandas, NumPy, Machine Learning,
    Power BI and AWS.
    """

    result = analyze_skills(
        resume,
        job
    )

    print("Resume Skills:")
    print(result["resume_skills"])

    print()

    print("Job Skills:")
    print(result["job_skills"])

    print()

    print("Matched Skills:")
    print(result["matched_skills"])

    print()

    print("Missing Skills:")
    print(result["missing_skills"])

    print()

    print("Skill Match Score:")
    print(
        result["skill_match_score"],
        "%"
    )