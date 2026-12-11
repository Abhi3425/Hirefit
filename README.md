# HireFit
https://hirefit1-c61tkhrqv-alm-a579.vercel.app
Upload a resume (PDF/DOCX), paste a job description, and get a match score, skill gap analysis,
ATS-readiness check and concrete suggestions. History is saved per user on the server.

## Features
- Public landing page (`frontend/index.html`) that explains what the app does before sign-in
- Register / login (hashed passwords, session cookies), plus optional **Continue with Google**
- PDF and DOCX text extraction (file is deleted right after extraction)
- Skill extraction with aliases (`JS`, `ReactJS`, `Postgres`, `k8s`, `ML` ...)
- Overall score = skills (55%) + keyword coverage (25%) + TF-IDF cosine similarity (20%)
- ATS check: sections, contact details, action verbs, measurable results, length
- Years-of-experience check against the job description
- Skills grouped by category, with learning tips for missing skills
- Downloadable HTML report: `GET /api/resume/history/<id>/report` (print to PDF from the browser)
- Stats: `GET /api/resume/stats`; login throttling (5 failures / 5 min) and email validation
- **Resume tailoring**: rewrites your resume for the specific job — reorders skills, strengthens verbs,
  aligns terminology, adds a targeted summary, merges duplicate sections. Only uses facts from your resume.
  Tick skills you genuinely have but forgot to list; they are the only additions allowed.
  One-click export as a `.docx` file. Available at `POST /api/resume/tailor` and `POST /api/resume/tailor/docx`.
- AI review with three providers (automatic fallback, `AI_PROVIDER=auto|local|ollama|anthropic`):
  1. **local** - built-in offline model, no key, no internet (default). Role-fit prediction, related-skill partial credit,
     bullet rewriting, tailored summary, interview questions. Rule/ML based - not a generative LLM.
  2. **ollama** - free local LLM, no key: install https://ollama.com, run `ollama pull llama3.2`. Used automatically when running.
  3. **anthropic** - Claude API, needs `ANTHROPIC_API_KEY`.
- Server-side history: `GET /api/resume/history`, `GET|DELETE /api/resume/history/<id>`

## Run
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (source venv/bin/activate on macOS/Linux)
pip install -r backend/requirements.txt
python run.py                  # backend on http://127.0.0.1:5000
```
Open `http://127.0.0.1:5000/` (the landing page), or `frontend/index.html` with VS Code Live Server (port 5500).

Optional `.env`: `ANTHROPIC_API_KEY=...`, `SECRET_KEY=change-me`, `PORT=5000`, `CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500`.

## Motion
`js/motion.js` + `css/common.css` handle the pen-loop and highlighter moments. `js/fx.js` + `css/fx.css` add the landing-page
motion: split-text headline, scroll-triggered staggered rise, tilt cards with a pointer spotlight, a scroll progress bar and a
header that hides on scroll down. They are plain JavaScript versions of patterns popular on 21st.dev (whose components are
React + Tailwind + Motion, so they cannot be dropped into this plain HTML project). Nothing animates when the visitor has
"reduce motion" turned on, and the page is complete with JavaScript off.

## Analyzer improvements
- **Wording check** (`backend/services/wording_checker.py`): flags weak phrases ("responsible for", "worked on"), buzzwords,
  I/my, long bullets and bullets without numbers, quoting the exact line. Returned as `wording` in `/api/resume/analyze`.
- **Compare analyses** (`frontend/compare.html`, `GET /api/resume/compare?a=<id>&b=<id>`): score changes, skills added or
  removed, gaps closed or still open, plus a score-over-time chart.

## Cover Letter Builder
`frontend/cover_letter.html` (button on the dashboard). `POST /api/resume/cover-letter` drafts a letter from the resume and
job description (tones: professional, enthusiastic, short). It is rule based and offline, and only uses facts found in the
resume (matched skills, stated years of experience, bullet points that start with an action verb). The draft is editable
on the page; download as PDF (print) or Word (`POST /api/resume/cover-letter/docx`).

## Resume Builder
`frontend/builder.html` (button on the dashboard): fill in a form, see a live preview, pick a template
(Classic, Modern, Compact, Executive, Minimal, Banner, Elegant; picked from a thumbnail gallery) and an accent color, then download as PDF (browser print > Save as PDF) or Word
(`POST /api/resume/builder/docx`). The draft is kept in the browser's local storage.

## Mock Interview (Easy / Medium / Hard)
`frontend/interview.html` (button on the dashboard). Pick a difficulty, and the AI interviewer asks questions built from your
resume and the job description: skills you have, one question about your biggest skill gap, plus behavioral and scenario questions.
You answer by typing (or speaking, where the browser supports it), get a 0-10 score with feedback after every answer, then a summary.

| Mode | Questions | Timer | Hints | Style |
|------|-----------|-------|-------|-------|
| Easy | 5 | none | yes | Basics and your own experience. Lenient scoring (+1). |
| Medium | 6 | 3 min | yes | Applied questions, scenarios, a gap question. Standard scoring. |
| Hard | 7 | 2.5 min | no | Trade-offs, failure modes, design decisions. Strict scoring (-1), longer answers expected, follow-up probes. |

- `GET /api/resume/interview/modes`, `POST /api/resume/interview/start`, `POST /api/resume/interview/answer`,
  `POST /api/resume/interview/summary` (all but `modes` need login). The server is stateless; the page keeps the session.
- **Scoring** works offline by default (`backend/services/interview.py`): depth, coverage of the key concepts for that skill, a concrete
  example, a measurable result, reasoning/trade-offs, and STAR structure for behavioral questions. It is rule based, not a generative LLM,
  and explains every point. With `ANTHROPIC_API_KEY` set (or Ollama running) answers are graded by the LLM instead, with an automatic
  fallback to the offline scorer on any failure.
- Questions only use skills found in your resume or the job description. Typed answers are shown as plain text, never as HTML.

### Motion on the interview and demo pages
`js/interview_motion.js` (plus `motion.js` and `fx.js`) reuses the app's paper-and-pen language instead of adding a new style:
- **Mode cards** tilt with a pointer spotlight (`data-tilt`), and a highlighter stroke sweeps behind the chosen difficulty.
- **Score ring** draws round to the score while the number counts up (`data-counted="true"` when finished); the results screen adds a red-pen
  circle round the grade and bars that grow to each answer's score.
- **Key ideas:** concepts you covered get the highlighter sweep, concepts you missed are circled with the red-pen loop (same marks as the analysis page).
- Stages and cards rise in one after another, the next question slides in, the difficulty pill pops, feedback points land in turn, bouncing dots
  show while the interviewer reads your answer, the timer pulses in the last 30 seconds and the mic button pulses while listening.
- **Demo only:** "Use a sample answer" types itself out in about a second, and Submit waits until it has finished.
- With "reduce motion" on, `fx.js` stands down and every effect lands on its final state at once (no typing, no counting, loops stopped).


## Public demo (no login)
`frontend/demo.html`, linked from the landing page ("Try the 2-minute demo"). New visitors play a sample candidate (Priya, junior data
analyst) through three curated questions, one each in Easy, Medium and Hard, with instant scoring, a "Use a sample answer" button and a
sign-up prompt at the end. API: `GET /api/demo/status`, `POST /api/demo/start|answer|finish` (`backend/routes/demo_routes.py`).
- **One time per visitor:** remembered in the signed session cookie. Finishing sets `demo_done`; later starts return 403 and the page shows
  the sign-up card. Clearing cookies resets this, so starts are also capped at 5 per IP per day (`MAX_STARTS_PER_IP_PER_DAY`). The cap is
  in memory like the login throttle; use Redis if you run several processes.
- **Safe to leave public:** the server picks the questions (visitors cannot send their own text), each question can be answered once,
  answers are capped at 1500 characters, and scoring always uses the free built-in evaluator, so the demo never calls Claude or Ollama.
- Edit the sample resume, job, questions and sample answers in `backend/services/demo.py`.

## Google sign-in (optional)
1. Google Cloud Console > APIs & Services > Credentials > Create credentials > OAuth client ID, type **Web application**.
2. Under *Authorized JavaScript origins* add every origin the pages are opened from, e.g. `http://localhost:5000`,
   `http://localhost:5500` (Live Server) and your Render URL. No redirect URI is needed.
3. Put the client ID in `.env` as `GOOGLE_CLIENT_ID=...` (on Render, set it in the service's Environment tab) and restart.
The button appears on the login and register pages only when `GOOGLE_CLIENT_ID` is set. The server verifies Google's
ID token, requires a verified email, and signs the person in (creating the account on first use). If an account with
the same email already exists, Google signs into it.

## Deploy on Render
1. Push this folder to a GitHub repo (the `.env` and `database/*.db` files are git-ignored).
2. In Render choose New > Blueprint, pick the repo. `render.yaml` creates the web service and a PostgreSQL database
   and sets `DATABASE_URL` and a random `SECRET_KEY`.
3. Open the service URL. `/` opens the public landing page; the API is on the same origin, so no CORS setup is needed.
Locally nothing changes: without `DATABASE_URL` the app uses SQLite. Optional env vars: `ANTHROPIC_API_KEY`, `AI_PROVIDER`.

## Tests
```bash
python -m unittest discover tests          # backend API + services + browser tests
```
`tests/test_frontend.py` drives the real pages in Chromium with a mocked API (needs `pip install playwright`
and `playwright install chromium`; it is skipped if Playwright is missing).

## Design and motion
Look: paper, ink, highlighter and red pen (`css/common.css` holds the colour/type tokens).
Motion lives in `js/motion.js`: score count-up with a hand-drawn loop, highlighter sweep on matched skills,
drag-and-drop upload. It respects `prefers-reduced-motion`.

## Structure
```
backend/  app.py, routes/, models/, services/ (parser, skills, matcher, suggestions, interview), utils/
frontend/ HTML pages      css/ styles      js/ page scripts
database/ SQLite (auto-created)
```

## Ideas for next steps
OCR for scanned PDFs, richer skill taxonomy, switch history page to the server API,
rate limiting on login, export report as PDF.

## Password reset ("Can't sign in?") - recovery codes, no email needed
When someone registers, HireFit shows a **recovery code** (like `ABCD-EFGH-JKMN-PQRS`) once and asks them to save it. On
`forgot_password.html` they enter their email, that code and a new password (`POST /api/auth/reset-with-code`). Afterwards the
old code is replaced by a new one, which is shown once again. Only a salted hash of the code is stored, every attempt is
rate-limited (5 per email and 20 per IP per hour), and a wrong code and an unknown email give the same answer.

- Accounts created before this feature get their code the first time they log in.
- A logged-in person who lost their code can click **Recovery code** on the dashboard (password required) to make a new one
  (`POST /api/auth/recovery-code`). The old code stops working.
- Google-only accounts do not need it: they sign in with Google.

The older email-link reset (`/api/auth/forgot`, `reset_password.html`) is still in the code and works if you set
`BREVO_API_KEY` (or `SMTP_HOST`) plus `MAIL_FROM` and `APP_BASE_URL`, but the Forgot password page now uses recovery codes,
so no email service is required.

## Deploy on Vercel + Neon (free, no sleeping)
1. Create a free Neon project at neon.com and copy the **pooled** connection string (the host contains `-pooler`).
2. On vercel.com choose **Add New > Project**, import this GitHub repo and keep the defaults (Vercel finds `app.py`).
3. Before deploying, add these Environment Variables: `DATABASE_URL` (the Neon string), `SECRET_KEY` (a long random string),
   `FLASK_ENV=production` and `AI_PROVIDER=local`. No email settings are needed: password reset uses recovery codes.
4. Deploy, then open `https://<your-project>.vercel.app/health`.

Vercel's filesystem is read-only, so the database must be Neon (the app stops with a clear error if `DATABASE_URL` is missing there).
`render.yaml` is still there if you prefer Render.
# Hirefit
# Hirefit
