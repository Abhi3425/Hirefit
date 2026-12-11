"""Group skills into categories and suggest where to learn missing ones."""

CATEGORIES = {
    "Programming Languages": {"python", "java", "javascript", "typescript", "c++", "c#", "php", "ruby", "go", "kotlin", "swift", "c programming"},
    "Web Development": {"html", "css", "react", "angular", "vue", "node.js", "express", "django", "flask", "next.js", "fastapi", "spring boot", "bootstrap", "tailwind", "graphql", "rest api"},
    "Databases": {"sql", "mysql", "postgresql", "mongodb", "oracle", "sqlite", "redis", "snowflake", "bigquery"},
    "Data & Analytics": {"excel", "power bi", "tableau", "pandas", "numpy", "matplotlib", "seaborn", "statistics", "data analysis", "data visualization", "data science", "etl", "data warehousing", "airflow"},
    "Machine Learning & AI": {"machine learning", "deep learning", "nlp", "natural language processing", "computer vision", "scikit-learn", "tensorflow", "keras", "pytorch", "xgboost", "opencv", "generative ai", "llm", "langchain", "artificial intelligence", "feature engineering", "data preprocessing"},
    "Cloud & DevOps": {"aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "git", "github", "gitlab", "jenkins", "ci/cd", "linux", "microservices"},
    "Big Data": {"spark", "hadoop", "kafka"},
    "Enterprise (SAP)": {"sap", "sap abap", "sap hana"},
    "Practices & Soft Skills": {"agile", "scrum", "jira", "figma", "unit testing", "oop", "problem solving", "communication", "leadership"},
}

LEARN = {
    "python": "Official Python tutorial + a small automation or data project",
    "sql": "Practise joins, window functions and aggregation on a sample database",
    "aws": "AWS Cloud Practitioner learning path, then deploy a small app",
    "docker": "Containerise one of your existing projects with a Dockerfile",
    "kubernetes": "Learn pods/deployments locally with minikube after Docker basics",
    "power bi": "Build a dashboard from a public dataset and publish it",
    "tableau": "Recreate a public dashboard in Tableau Public",
    "react": "Build a small CRUD app with hooks",
    "git": "Practise branching and pull requests on a personal repo",
    "machine learning": "Do a full pipeline project: clean data, train, evaluate, explain",
}


def categorize(skills):
    out = {}
    for skill in skills:
        for cat, members in CATEGORIES.items():
            if skill in members:
                out.setdefault(cat, []).append(skill)
                break
        else:
            out.setdefault("Other", []).append(skill)
    return {k: sorted(v) for k, v in out.items()}


def learning_tips(missing):
    return [{"skill": s, "tip": LEARN[s]} for s in missing if s in LEARN][:6]
