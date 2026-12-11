// =====================================================
// HISTORY PAGE - HIREFIT
// Each person's analyses are stored on the server and loaded through
// /api/resume/history, so history is private to the logged-in account.
// =====================================================

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

const historyList = document.getElementById("historyList");
const dashboardButton = document.getElementById("dashboardButton");
const clearHistoryButton = document.getElementById("clearHistoryButton");

// Older versions kept one shared list in this browser. It belonged to whoever used the browser, not to an account.
try { localStorage.removeItem("analysisHistory"); sessionStorage.removeItem("analysisHistory"); } catch (e) { /* storage blocked */ }

let currentItems = [];

if (dashboardButton) {
    dashboardButton.addEventListener("click", function () { window.location.href = "dashboard.html"; });
}


function api(path, options) {
    return fetch(API_BASE_URL + path, Object.assign({ credentials: "include" }, options || {}));
}

function showMessage(title, text, loginLink) {
    historyList.innerHTML = "";
    const box = document.createElement("div");
    box.className = "empty-history";
    const heading = document.createElement("h3");
    heading.textContent = title;
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    box.appendChild(heading);
    box.appendChild(paragraph);
    if (loginLink) {
        const link = document.createElement("a");
        link.href = "login.html";
        link.textContent = "Log in";
        box.appendChild(link);
    }
    historyList.appendChild(box);
}

function scoreText(value) {
    return (value === null || value === undefined) ? "-" : Math.round(value) + "%";
}


async function loadHistory() {
    if (!historyList) { return; }
    let response;
    try {
        response = await api("/api/resume/history");
    } catch (error) {
        showMessage("Could not reach the server.", "Please check your connection and refresh the page.");
        return;
    }
    if (response.status === 401) {
        showMessage("Please log in to see your history.", "Analyses are saved to your account when you are logged in.", true);
        return;
    }
    let data = {};
    try { data = await response.json(); } catch (e) { /* handled below */ }
    if (!response.ok || !Array.isArray(data.history)) {
        showMessage("Could not load your history.", data.message || "Please try again.");
        return;
    }

    currentItems = data.history;
    if (currentItems.length === 0) {
        showMessage("No analysis history found.", "Analyze a resume while logged in, then your result will appear here.");
        return;
    }

    historyList.innerHTML = "";
    currentItems.forEach(function (item) { historyList.appendChild(buildCard(item)); });
}


function buildCard(item) {
    const card = document.createElement("div");
    card.className = "history-item";

    const title = document.createElement("h3");
    title.textContent = item.resume_name || "Resume";
    card.appendChild(title);

    const score = document.createElement("p");
    score.className = "history-score";
    score.textContent = scoreText(item.match_score);
    card.appendChild(score);

    const date = document.createElement("p");
    date.textContent = item.created_at || "Date not available";
    card.appendChild(date);

    const job = document.createElement("p");
    job.textContent = "Job: " + (item.job_title || "Not available") + "  |  ATS score: " + scoreText(item.ats_score);
    card.appendChild(job);

    const buttons = document.createElement("div");
    buttons.className = "history-buttons";

    const viewButton = document.createElement("button");
    viewButton.type = "button";
    viewButton.className = "view-button";
    viewButton.textContent = "View Result";
    viewButton.addEventListener("click", function () { openResult(item.id, viewButton); });

    const report = document.createElement("a");
    report.className = "view-button";
    report.textContent = "Download report";
    report.href = API_BASE_URL + "/api/resume/history/" + item.id + "/report";

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "delete-button";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", function () { deleteOne(item.id); });

    buttons.appendChild(viewButton);
    buttons.appendChild(report);
    buttons.appendChild(deleteButton);
    card.appendChild(buttons);
    return card;
}


async function openResult(id, button) {
    button.disabled = true;
    try {
        const response = await api("/api/resume/history/" + id);
        const data = await response.json();
        if (!response.ok || !data.analysis) { throw new Error(data.message || "Not found"); }
        sessionStorage.setItem("analysisResult", JSON.stringify(data.analysis.result));
        window.location.href = "analysis.html";
    } catch (error) {
        button.disabled = false;
        alert("Could not open this analysis. Please try again.");
    }
}


async function deleteOne(id) {
    if (!confirm("Are you sure you want to delete this analysis?")) { return; }
    try {
        const response = await api("/api/resume/history/" + id, { method: "DELETE" });
        if (!response.ok) { throw new Error("delete failed"); }
    } catch (error) {
        alert("Could not delete this analysis. Please try again.");
        return;
    }
    loadHistory();
}


if (clearHistoryButton) {
    clearHistoryButton.addEventListener("click", async function () {
        if (currentItems.length === 0) { alert("No analysis history to clear."); return; }
        if (!confirm("Are you sure you want to clear all your history?")) { return; }
        try {
            const response = await api("/api/resume/history", { method: "DELETE" });
            if (!response.ok) { throw new Error("clear failed"); }
        } catch (error) {
            alert("Could not clear your history. Please try again.");
            return;
        }
        loadHistory();
    });
}

loadHistory();
