// Mock interview: pick a mode -> answer questions one by one -> instant feedback -> summary.
// The server is stateless, so this page keeps the session (questions, answers, scores).

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const $ = (id) => document.getElementById(id);
const M = window.InterviewMotion;      // motion helpers (js/interview_motion.js)

const state = {
    mode: null,          // {id, label, questions, seconds, hints}
    questions: [],
    index: 0,
    results: [],         // {question, answer, evaluation}
    answered: false,
    timerId: null,
    secondsLeft: 0,
    recognition: null
};

const KIND_LABELS = {
    skill: "Technical",
    behavioral: "Behavioral",
    scenario: "Scenario",
    gap: "Skill gap"
};

// ---------- helpers ----------

function say(id, text, color) {
    const box = $(id);
    box.textContent = text;
    box.style.color = color || "";
}

function show(stage) {
    ["setupStage", "interviewStage", "resultStage"].forEach(function (name) {
        $(name).hidden = (name !== stage);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function selectedMode() {
    const checked = document.querySelector("input[name='mode']:checked");
    return checked ? checked.value : "medium";
}

function badgeClass(score) {
    return score >= 7 ? "good" : score >= 4.5 ? "mid" : "low";
}

function fillList(id, items, emptyText) {
    const list = $(id);
    list.textContent = "";
    (items.length ? items : [emptyText]).forEach(function (text) {
        const li = document.createElement("li");
        li.textContent = text;       // textContent: never inject text as HTML
        list.appendChild(li);
    });
}

async function post(path, body) {
    const response = await fetch(API_BASE_URL + "/api/resume/interview/" + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(body)
    });
    if (response.status === 401) {
        window.location.href = "login.html";
        throw new Error("login");
    }
    const data = await response.json().catch(function () { return {}; });
    if (!response.ok) {
        throw new Error(data.message || "Something went wrong.");
    }
    return data;
}

// ---------- prefill from the last analysis ----------

(function prefill() {
    try {
        const saved = JSON.parse(sessionStorage.getItem("analysisRequest") || "null");
        if (saved && saved.resume_text) {
            $("resumeText").value = saved.resume_text;
            $("jobDescription").value = saved.job_description || "";
            $("prefillNote").textContent = "Filled in from the resume you last analyzed. You can change it.";
        }
    } catch (error) {
        // Nothing saved: the person pastes the text instead.
    }
})();

// ---------- timer ----------

function stopTimer() {
    if (state.timerId) {
        clearInterval(state.timerId);
        state.timerId = null;
    }
}

function paintTimer() {
    const m = Math.floor(state.secondsLeft / 60);
    const s = String(state.secondsLeft % 60).padStart(2, "0");
    $("timer").textContent = m + ":" + s;
    $("timer").classList.toggle("low", state.secondsLeft <= 30);
}

function startTimer() {
    stopTimer();
    const seconds = state.mode.seconds;
    $("timer").hidden = !seconds;
    if (!seconds) return;

    state.secondsLeft = seconds;
    paintTimer();
    state.timerId = setInterval(function () {
        state.secondsLeft -= 1;
        paintTimer();
        if (state.secondsLeft <= 0) {
            stopTimer();
            // Time is up: submit what was written, or move on if nothing was.
            if ($("answerText").value.trim()) {
                submitAnswer();
            } else {
                say("interviewMessage", "Time is up. Skipping this question.", "var(--bad)");
                skipQuestion();
            }
        }
    }, 1000);
}

// ---------- voice (optional, only where the browser supports it) ----------

function stopListening() {
    if (state.recognition) {
        try { state.recognition.stop(); } catch (error) { /* already stopped */ }
        state.recognition = null;
    }
    $("micButton").classList.remove("listening");
    $("micButton").textContent = "Speak my answer";
}

function toggleMic() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
        say("interviewMessage", "Voice input is not supported in this browser. Type your answer instead.");
        return;
    }
    if (state.recognition) {
        stopListening();
        return;
    }
    const recognition = new Recognition();
    recognition.lang = "en-US";
    recognition.continuous = true;
    recognition.interimResults = false;
    const base = $("answerText").value.trim();
    let spoken = "";
    recognition.onresult = function (event) {
        spoken = "";
        for (let i = 0; i < event.results.length; i++) {
            spoken += event.results[i][0].transcript + " ";
        }
        $("answerText").value = (base ? base + " " : "") + spoken.trim();
        updateWordCount();
    };
    recognition.onend = stopListening;
    recognition.onerror = function () {
        say("interviewMessage", "Could not use the microphone. Check the browser permission.", "var(--bad)");
        stopListening();
    };
    recognition.start();
    state.recognition = recognition;
    $("micButton").classList.add("listening");
    $("micButton").textContent = "Stop listening";
}

function speakQuestion() {
    if (!("speechSynthesis" in window)) {
        say("interviewMessage", "Read-aloud is not supported in this browser.");
        return;
    }
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance($("questionText").textContent));
}

// ---------- interview flow ----------

function updateWordCount() {
    const words = $("answerText").value.trim().split(/\s+/).filter(Boolean).length;
    $("wordCount").textContent = words + (words === 1 ? " word" : " words");
}

function showQuestion() {
    const total = state.questions.length;
    const question = state.questions[state.index];

    state.answered = false;
    $("progressLabel").textContent = "Question " + (state.index + 1) + " of " + total;
    $("progressFill").style.width = (state.index / total * 100) + "%";
    $("questionKind").textContent = KIND_LABELS[question.kind] || "Question";
    $("questionText").textContent = question.text;
    M.swap($("questionKind"));
    M.swap($("questionText"));

    $("answerText").value = "";
    $("answerText").disabled = false;
    updateWordCount();

    $("hintBox").hidden = true;
    $("hintButton").hidden = !(state.mode.hints && question.hint);
    $("hintButton").textContent = "Show hint";
    $("feedbackCard").hidden = true;
    $("submitButton").disabled = false;
    $("skipButton").disabled = false;
    say("interviewMessage", "");

    startTimer();
    $("answerText").focus();
}

async function startInterview() {
    const resume = $("resumeText").value.trim();
    const job = $("jobDescription").value.trim();

    if (!resume || !job) {
        say("setupMessage", "Add both your resume text and the job description.", "var(--bad)");
        return;
    }

    say("setupMessage", "Preparing your questions...");
    $("startButton").disabled = true;

    try {
        const data = await post("start", {
            mode: selectedMode(),
            resume_text: resume,
            job_description: job,
            job_title: $("jobTitle").value
        });
        state.mode = data.mode;
        state.questions = data.questions;
        state.index = 0;
        state.results = [];
        $("modePill").textContent = data.mode.label;
        M.swap($("modePill"), "pop");
        say("setupMessage", "");
        show("interviewStage");
        showQuestion();
    } catch (error) {
        if (error.message !== "login") {
            say("setupMessage", error.message || "Unable to connect to the server.", "var(--bad)");
        }
    } finally {
        $("startButton").disabled = false;
    }
}

function renderFeedback(evaluation, provider) {
    const score = evaluation.score;
    const badge = $("scoreBadge");
    badge.className = "score-badge " + badgeClass(score);
    M.badge(badge, score);
    $("verdict").textContent = evaluation.verdict || "";
    $("feedbackMeta").textContent = evaluation.word_count + " words · scored by " +
        (provider === "local" ? "the built-in evaluator" : provider);
    fillList("strengthList", evaluation.strengths || [], "Keep going: add detail and an example.");
    fillList("improveList", evaluation.improvements || [], "Nothing major. Nice answer.");
    M.stagger($("strengthList"));
    M.stagger($("improveList"));
    M.concepts($("conceptRow"), $("conceptChips"), evaluation.concepts_hit || [], evaluation.concepts_missed || []);
    $("modelAnswer").textContent = evaluation.model_answer || "";
    $("followUpBox").hidden = !evaluation.follow_up;
    $("followUpText").textContent = evaluation.follow_up || "";

    const last = state.index === state.questions.length - 1;
    $("nextButton").textContent = last ? "See my results" : "Next question";
    $("feedbackCard").hidden = false;
    $("feedbackCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function submitAnswer() {
    if (state.answered) return;

    const answer = $("answerText").value.trim();
    if (!answer) {
        say("interviewMessage", "Type or speak an answer first, or skip the question.", "var(--bad)");
        return;
    }

    stopTimer();
    stopListening();
    state.answered = true;
    $("submitButton").disabled = true;
    $("skipButton").disabled = true;
    $("answerText").disabled = true;
    M.thinking($("interviewMessage"), "The interviewer is reading your answer");

    const question = state.questions[state.index];

    try {
        const data = await post("answer", { mode: state.mode.id, question: question, answer: answer });
        state.results.push({ question: question, answer: answer, evaluation: data.evaluation });
        say("interviewMessage", "");
        renderFeedback(data.evaluation, data.provider);
    } catch (error) {
        if (error.message === "login") return;
        state.answered = false;
        $("submitButton").disabled = false;
        $("skipButton").disabled = false;
        $("answerText").disabled = false;
        say("interviewMessage", error.message || "Unable to connect to the server.", "var(--bad)");
        if (state.mode.seconds) startTimer();
    }
}

function nextQuestion() {
    if (state.index >= state.questions.length - 1) {
        finishInterview();
        return;
    }
    state.index += 1;
    showQuestion();
}

function skipQuestion() {
    stopTimer();
    stopListening();
    const question = state.questions[state.index];
    state.results.push({
        question: question,
        answer: "",
        evaluation: { score: 0, verdict: "Skipped", skipped: true }
    });
    nextQuestion();
}

async function finishInterview() {
    stopTimer();
    stopListening();
    if (window.speechSynthesis) window.speechSynthesis.cancel();

    const answered = state.results.filter(function (r) { return !r.evaluation.skipped; });
    if (!answered.length) {
        show("setupStage");
        say("setupMessage", "Answer at least one question to see results.", "var(--bad)");
        return;
    }

    let summary;
    try {
        const data = await post("summary", {
            mode: state.mode.id,
            results: state.results.map(function (r) {
                return { kind: r.question.kind, skill: r.question.skill, score: r.evaluation.score };
            })
        });
        summary = data.summary;
    } catch (error) {
        if (error.message === "login") return;
        say("interviewMessage", error.message || "Could not load your results.", "var(--bad)");
        return;
    }
    renderResults(summary);
}

function renderResults(summary) {
    const badge = $("overallBadge");
    badge.className = "score-badge big " + badgeClass(summary.overall);
    M.badge(badge, summary.overall);
    $("overallGrade").textContent = summary.grade;
    M.replay($("gradeMark"));
    $("overallNext").textContent = summary.next_step || "";

    const kinds = Object.keys(summary.by_kind || {}).map(function (k) {
        return (KIND_LABELS[k] || k) + ": " + summary.by_kind[k].toFixed(1) + " / 10";
    });
    fillList("kindList", kinds, "No data.");

    $("practiseBox").hidden = !(summary.practise && summary.practise.length);
    fillList("practiseList", (summary.practise || []).map(function (p) {
        return p.skill + " (scored " + p.score.toFixed(1) + ")";
    }), "");

    const review = $("reviewList");
    review.textContent = "";
    state.results.forEach(function (r) {
        const li = document.createElement("li");
        const q = document.createElement("div");
        q.className = "q";
        q.textContent = r.question.text;
        const s = document.createElement("div");
        s.className = "s";
        s.textContent = r.evaluation.skipped ? "Skipped" :
            r.evaluation.score.toFixed(1) + " / 10 · " + (r.evaluation.verdict || "");
        const bar = document.createElement("span");
        bar.className = "bar";
        const fill = document.createElement("i");
        fill.dataset.score = r.evaluation.score;
        bar.appendChild(fill);
        li.appendChild(q);
        li.appendChild(s);
        li.appendChild(bar);
        review.appendChild(li);
    });
    M.stagger(review);
    M.bars(review);

    show("resultStage");
}

// ---------- wiring ----------

$("startButton").addEventListener("click", startInterview);
$("submitButton").addEventListener("click", submitAnswer);
$("skipButton").addEventListener("click", skipQuestion);
$("nextButton").addEventListener("click", nextQuestion);
$("endButton").addEventListener("click", function () {
    if (state.results.length === 0 && !window.confirm("End now? Nothing has been scored yet.")) return;
    finishInterview();
});
$("micButton").addEventListener("click", toggleMic);
$("speakButton").addEventListener("click", speakQuestion);
$("answerText").addEventListener("input", updateWordCount);
$("answerText").addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") submitAnswer();
});
$("hintButton").addEventListener("click", function () {
    const box = $("hintBox");
    const question = state.questions[state.index];
    box.textContent = question.hint || "";
    box.hidden = !box.hidden;
    $("hintButton").textContent = box.hidden ? "Show hint" : "Hide hint";
});
$("againButton").addEventListener("click", startInterview);
$("harderButton").addEventListener("click", function () { show("setupStage"); });
$("printButton").addEventListener("click", function () { window.print(); });
$("dashboardButton").addEventListener("click", function () { window.location.href = "dashboard.html"; });

$("logoutButton").addEventListener("click", async function () {
    try {
        await fetch(API_BASE_URL + "/api/auth/logout", { method: "POST", credentials: "include" });
    } catch (error) {
        // Leave the page either way.
    }
    window.location.replace("login.html");
});

(async function requireLogin() {
    try {
        const response = await fetch(API_BASE_URL + "/api/auth/me", { credentials: "include" });
        if (!response.ok) window.location.replace("login.html");
    } catch (error) {
        // Server unreachable: starting the interview will report the error.
    }
})();
