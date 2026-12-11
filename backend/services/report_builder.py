"""Builds a standalone printable HTML report for a saved analysis."""
from html import escape


def _list(items):
    return "".join(f"<li>{escape(str(i))}</li>" for i in items) or "<li>None</li>"


def _chips(items, cls):
    return "".join(f'<span class="chip {cls}">{escape(str(i))}</span>' for i in items) or "<em>None</em>"


def build_report_html(item):
    r, name, job = item["result"], escape(item.get("resume_name") or "Resume"), escape(item.get("job_title") or "Job")
    exp = r.get("experience") or {}
    cats = "".join(f"<p><strong>{escape(c)}:</strong> {escape(', '.join(s))}</p>" for c, s in (r.get("resume_skill_categories") or {}).items())
    tips = "".join(f"<li><strong>{escape(t['skill'])}</strong>: {escape(t['tip'])}</li>" for t in r.get("learning_tips") or [])
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><title>Resume Report - {name}</title>
<style>body{{font-family:Arial,sans-serif;max-width:820px;margin:30px auto;color:#1e293b;padding:0 16px}}
h1{{margin-bottom:0}}.sub{{color:#64748b}}.scores{{display:flex;gap:12px;margin:18px 0}}
.s{{flex:1;background:#f1f5f9;border-radius:10px;padding:12px;text-align:center}}.s b{{display:block;font-size:26px}}
.chip{{display:inline-block;padding:3px 10px;margin:3px;border-radius:999px;font-size:13px}}
.ok{{background:#dcfce7;color:#166534}}.bad{{background:#fee2e2;color:#991b1b}}h2{{border-bottom:1px solid #e2e8f0;padding-bottom:4px;margin-top:28px}}
@media print{{body{{margin:0}}}}</style></head><body>
<h1>Resume Analysis Report</h1><div class="sub">{name} &middot; {job} &middot; {escape(str(item.get('created_at','')))}</div>
<div class="scores"><div class="s"><b>{r.get('match_score',0):.0f}%</b>Overall match</div>
<div class="s"><b>{r.get('skill_match_score',0):.0f}%</b>Skills</div>
<div class="s"><b>{r.get('similarity_score',0):.0f}%</b>Similarity</div>
<div class="s"><b>{r.get('ats_score',0):.0f}%</b>ATS</div></div>
<h2>Matched skills</h2>{_chips(r.get('matched_skills', []), 'ok')}
<h2>Missing skills</h2>{_chips(r.get('missing_skills', []), 'bad')}
<h2>Experience</h2><p>{escape(exp.get('message', 'n/a'))}</p>
<h2>Your skills by category</h2>{cats or '<em>None</em>'}
<h2>Suggestions</h2><ul>{_list(r.get('recommendations', []))}</ul>
<h2>How to close the gaps</h2><ul>{tips or '<li>No specific tips for this job.</li>'}</ul>
</body></html>"""
