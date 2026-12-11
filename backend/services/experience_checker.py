"""Years-of-experience extraction and comparison against the job description."""
import re

_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)
_RANGE = re.compile(r"(\d{1,2})\s*(?:-|to)\s*(\d{1,2})\s*(?:years?|yrs?)", re.I)


def required_years(job_description):
    """Smallest 'N years' figure mentioned in the JD, or None."""
    nums = [int(m.group(1)) for m in _RANGE.finditer(job_description)]
    nums += [int(m.group(1)) for m in _YEARS.finditer(job_description)]
    nums = [n for n in nums if 0 < n <= 30]
    return min(nums) if nums else None


def stated_years(resume_text):
    """Largest explicit 'N years' claim in the resume (e.g. '3 years of experience')."""
    nums = [int(m.group(1)) for m in _YEARS.finditer(resume_text)]
    nums = [n for n in nums if 0 < n <= 40]
    return max(nums) if nums else None


def check_experience(resume_text, job_description):
    need, have = required_years(job_description), stated_years(resume_text)
    if need is None:
        return {"required_years": None, "resume_years": have, "status": "not_specified",
                "message": "The job description does not state required years of experience."}
    if have is None:
        return {"required_years": need, "resume_years": None, "status": "unknown",
                "message": f"The job asks for {need}+ years. State your years of experience explicitly in your summary."}
    ok = have >= need
    return {"required_years": need, "resume_years": have, "status": "meets" if ok else "below",
            "message": (f"Resume states {have} years; job asks for {need}+." if ok else
                        f"Job asks for {need}+ years but your resume states {have}. Emphasise projects, internships and depth.")}
