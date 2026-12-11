"""One-time public demo of the mock interview (no login).

Fixed sample resume and job, three questions (one each from Easy, Medium and Hard). Questions are looked up
on the server, so a visitor cannot send their own text through this endpoint, and scoring always uses the
free built-in evaluator, so the demo can never spend an AI provider's credits.
"""
from backend.services.interview import HINTS, MODES, SKILL_CONCEPTS

SAMPLE_JOB_TITLE = "Data Analyst"

SAMPLE_JOB = (
    "Data Analyst. We are looking for someone with Python, SQL, Pandas and Power BI experience to build "
    "reports and dashboards. Experience with AWS and Tableau is a plus."
)

SAMPLE_RESUME = """Priya Sharma
priya.sharma@example.com | +91 90000 00000

Summary
Data analyst with two years of experience turning raw data into reports people use.

Experience
Junior Data Analyst, BrightRetail (2023 - present)
- Built weekly dashboards in Power BI that reduced report preparation time by 40%.
- Wrote Python and Pandas scripts to clean sales data from 12 stores.
- Optimised SQL queries that cut a daily report from 9 minutes to 2 minutes.

Education
B.Sc. Computer Science

Skills
Python, SQL, Pandas, Power BI, Excel, Git
"""

# Three curated questions, one per mode, on different skills from the sample resume.
# Sample answers are written for these exact questions so a visitor sees what a good answer scores.
_CURATED = [
    ("easy", "python", "In your own words, what is Python and where have you used it?",
     "I use Python every week at work. It is a general purpose language, and I mostly use its list and dictionary "
     "types to reshape data, plus pandas for tables. For example, I wrote a script that cleans sales files from 12 "
     "stores and merges them into one report, which saved the team hours of manual work each week."),
    ("medium", "sql", "Walk me through a real problem you solved with SQL. What was the situation, your approach and the result?",
     "A daily SQL report took 9 minutes because it joined two large tables without an index. I looked at the query "
     "plan, added an index on the join column and removed a subquery, because the plan showed a full scan. The result "
     "was a drop from 9 minutes to 2 minutes, and I tested the new query against the old numbers to make sure they "
     "matched."),
    ("hard", "pandas", "How would you make a pandas-based solution scale ten times and what breaks first?",
     "Memory breaks first, because a pandas dataframe lives entirely in RAM, for example when a monthly file grows ten "
     "times. The trade-off is simplicity versus scale. I would first read the file in chunks, fix missing values early "
     "and use a groupby or merge on vectorized columns instead of apply loops, because that is cheap and fixes most "
     "of the problem. If that is not enough I would move the heavy joins into SQL or Spark and keep pandas for the "
     "final analysis. I would measure run time and memory before and after, so the result is a number and not a feeling."),
]


def _build():
    questions = []
    for number, (mode, skill, text, sample) in enumerate(_CURATED, start=1):
        questions.append({
            "id": number, "kind": "skill", "skill": skill, "text": text,
            "concepts": SKILL_CONCEPTS.get(skill, []),
            "hint": HINTS["skill"] if MODES[mode]["hints"] else "",
            "mode": mode, "mode_label": MODES[mode]["label"], "sample_answer": sample,
        })
    return questions


DEMO_QUESTIONS = _build()


def public_questions():
    return [dict(q) for q in DEMO_QUESTIONS]


def question_by_id(question_id):
    return next((q for q in DEMO_QUESTIONS if q["id"] == question_id), None)
