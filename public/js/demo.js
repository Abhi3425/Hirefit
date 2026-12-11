// Public one-time demo of the mock interview. No login: it talks to /api/demo/*.
// Questions come from the server; this page only shows them and sends answers back.

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const $ = (id) => document.getElementById(id);
const M = window.InterviewMotion;      // motion helpers (js/interview_motion.js)

const MODE_BLURBS = {
    easy: "Easy: friendly questions, hints on and lenient scoring. Good for a warm-up.",
    medium: "Medium: applied questions and standard scoring. The full app adds a 3-minute timer.",
    hard: "Hard: senior-level depth, no hints and strict scoring. The full app adds a 2.5-minute timer."
};

const state = { questions: [], index: 0, results: [], busy: false };

function say(id, text, color) {
    const box = $(id);
    box.textContent = text;
    box.style.color = color || "";
}

function show(stage) {
    ["introStage", "interviewStage", "resultStage"].forEach(function (name) {
        $(name).hidden = (name !== stage);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function badgeClass(score) {
    return score >= 7 ? "good" : score >= 4.5 ? "mid" : "low";
}

function fillList(id, items, emptyText) {
    const list = $(id);
    list.textContent = "";
    (items.length ? items : [emptyText]).forEach(function (text) {
        const li = document.createElement("li");
        li.textContent = text;          // textContent: typed text is never treated as HTML
        list.appendChild(li);
    });
}

async function call(path, method, body) {
    const response = await fetch(API_BASE_URL + "/api/demo/" + path, {
        method: method,
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: body ? JSON.stringify(body) : undefined
    });
    const data = await response.json().catch(function () { return {}; });
    if (!response.ok) {
        const error = new Error(data.message || "Something went wrong.");
        error.used = !!data.used;
        throw error;
    }
    return data;
}

function showUsed() {
    $("usedCard").hidden = false;
    $("startButton").disabled = true;
    $("startButton").textContent = "Demo already used";
}

function updateWordCount() {
    const words = $("answerText").value.trim().split(/\s+/).filter(Boolean).length;
    $("wordCount").textContent = words + (words === 1 ? " word" : " words");
}

function showQuestion() {
    const total = state.questions.length;
    const q = state.questions[state.index];

    $("progressLabel").textContent = "Question " + (state.index + 1) + " of " + total;
    $("progressFill").style.width = (state.index / total * 100) + "%";
    $("modePill").textContent = q.mode_label;
    $("modeBlurb").textContent = MODE_BLURBS[q.mode] || "";
    $("questionText").textContent = q.text;
    M.cancelTyping();
    M.swap($("modePill"), "pop");           // the pill pops as the difficulty changes
    M.swap($("modeBlurb"));
    M.swap($("questionText"));

    $("answerText").value = "";
    $("answerText").disabled = false;
    updateWordCount();

    $("hintBox").hidden = true;
    $("hintButton").hidden = !q.hint;
    $("hintButton").textContent = "Show hint";
    $("sampleButton").disabled = false;
    $("feedbackCard").hidden = true;
    $("submitButton").disabled = false;
    say("interviewMessage", "");
    $("answerText").focus();
}

async function startDemo() {
    $("startButton").disabled = true;
    say("introMessage", "Getting your demo ready...");
    try {
        const data = await call("start", "POST");
        state.questions = data.questions;
        state.index = 0;
        state.results = [];
        $("profileTitle").textContent = "Job: " + data.job_title;
        $("profileJob").textContent = data.job_description;
        $("profileResume").textContent = data.resume_text;
        say("introMessage", "");
        show("interviewStage");
        showQuestion();
    } catch (error) {
        $("startButton").disabled = false;
        if (error.used) {
            say("introMessage", "");
            showUsed();
        } else {
            say("introMessage", error.message || "Unable to connect to the server.", "var(--bad)");
        }
    }
}

function renderFeedback(e) {
    const badge = $("scoreBadge");
    badge.className = "score-badge " + badgeClass(e.score);
    M.badge(badge, e.score);
    $("verdict").textContent = e.verdict || "";
    $("feedbackMeta").textContent = e.word_count + " words · scored by the built-in evaluator";
    fillList("strengthList", e.strengths || [], "Keep going: add detail and an example.");
    fillList("improveList", e.improvements || [], "Nothing major. Nice answer.");
    M.stagger($("strengthList"));
    M.stagger($("improveList"));
    M.concepts($("conceptRow"), $("conceptChips"), e.concepts_hit || [], e.concepts_missed || []);
    $("modelAnswer").textContent = e.model_answer || "";
    $("followUpBox").hidden = !e.follow_up;
    $("followUpText").textContent = e.follow_up || "";
    $("nextButton").textContent = state.index === state.questions.length - 1 ? "See my results" : "Next question";
    $("feedbackCard").hidden = false;
    $("feedbackCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function submitAnswer() {
    if (state.busy) return;
    const answer = $("answerText").value.trim();
    if (!answer) {
        say("interviewMessage", "Type an answer, or press \"Use a sample answer\".", "var(--bad)");
        return;
    }
    state.busy = true;
    $("submitButton").disabled = true;
    $("sampleButton").disabled = true;
    $("answerText").disabled = true;
    M.thinking($("interviewMessage"), "The interviewer is reading your answer");

    const q = state.questions[state.index];
    try {
        const data = await call("answer", "POST", { question_id: q.id, answer: answer });
        state.results.push({ question: q, evaluation: data.evaluation });
        say("interviewMessage", "");
        renderFeedback(data.evaluation);
    } catch (error) {
        $("submitButton").disabled = false;
        $("sampleButton").disabled = false;
        $("answerText").disabled = false;
        say("interviewMessage", error.message || "Unable to connect to the server.", "var(--bad)");
    } finally {
        state.busy = false;
    }
}

async function nextQuestion() {
    if (state.index < state.questions.length - 1) {
        state.index += 1;
        showQuestion();
        return;
    }
    $("nextButton").disabled = true;
    try {
        const data = await call("finish", "POST");
        renderResults(data.summary);
    } catch (error) {
        say("interviewMessage", error.message || "Could not load your results.", "var(--bad)");
    } finally {
        $("nextButton").disabled = false;
    }
}

function renderResults(summary) {
    const badge = $("overallBadge");
    badge.className = "score-badge big " + badgeClass(summary.overall);
    M.badge(badge, summary.overall);
    $("overallGrade").textContent = summary.grade;
    M.replay($("gradeMark"));
    $("overallNext").textContent = "In the full app you also get this for your own resume and any job.";

    const review = $("reviewList");
    review.textContent = "";
    state.results.forEach(function (r) {
        const li = document.createElement("li");
        const q = document.createElement("div");
        q.className = "q";
        q.textContent = r.question.mode_label + ": " + r.question.text;
        const s = document.createElement("div");
        s.className = "s";
        s.textContent = r.evaluation.score.toFixed(1) + " / 10 · " + (r.evaluation.verdict || "");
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

$("startButton").addEventListener("click", startDemo);
$("submitButton").addEventListener("click", submitAnswer);
$("nextButton").addEventListener("click", nextQuestion);
$("answerText").addEventListener("input", updateWordCount);
$("answerText").addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") submitAnswer();
});
$("sampleButton").addEventListener("click", function () {
    // Typed out like a person would; Submit waits until it has finished.
    $("sampleButton").disabled = true;
    $("submitButton").disabled = true;
    say("interviewMessage", "Typing a sample answer...");
    M.typeInto($("answerText"), state.questions[state.index].sample_answer, updateWordCount, function () {
        $("sampleButton").disabled = false;
        $("submitButton").disabled = false;
        say("interviewMessage", "Sample answer ready. Press Submit, or edit it first.");
    });
});
$("hintButton").addEventListener("click", function () {
    const box = $("hintBox");
    box.textContent = state.questions[state.index].hint || "";
    box.hidden = !box.hidden;
    $("hintButton").textContent = box.hidden ? "Show hint" : "Hide hint";
});
$("homeButton").addEventListener("click", function () { window.location.href = "index.html"; });

// A visitor who already finished the demo sees the sign-up prompt straight away.
(async function checkStatus() {
    try {
        const data = await call("status", "GET");
        if (data.used) showUsed();
    } catch (error) {
        // Server unreachable: pressing Start will report the problem.
    }
})();
