// Cover letter builder: form -> generated draft -> edit -> PDF (print) or Word.

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const $ = (id) => document.getElementById(id);

function say(text, color) {
    const box = $("letterMessage");
    box.textContent = text;
    box.style.color = color || "";
}

// Fill the resume and job text from the last analysis done on the dashboard (this browser tab only).
(function prefill() {
    try {
        const saved = JSON.parse(sessionStorage.getItem("analysisRequest") || "null");
        if (saved && saved.resume_text) {
            $("resumeText").value = saved.resume_text;
            $("jobDescription").value = saved.job_description || "";
            $("prefillNote").textContent = "Filled in from the resume you last analyzed. You can change it.";
        }
    } catch (error) {
        // No saved analysis: the person pastes the text instead.
    }
})();

$("generateButton").addEventListener("click", async () => {

    say("Writing your letter...");

    try {

        const response = await fetch(`${API_BASE_URL}/api/resume/cover-letter`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
                resume_text: $("resumeText").value,
                job_description: $("jobDescription").value,
                name: $("name").value,
                contact: $("contact").value,
                company: $("company").value,
                job_title: $("jobTitle").value,
                manager: $("manager").value,
                tone: $("tone").value,
                why_company: $("why").value
            })
        });

        const data = await response.json();

        if (!response.ok) {
            say(data.message || "Could not write the letter.", "var(--bad)");
            return;
        }

        $("letterText").value = data.letter;
        say("Done. Edit the letter on the right until it sounds like you.", "var(--ok)");

    } catch (error) {
        say("Unable to connect to the server.", "var(--bad)");
    }
});

$("pdfButton").addEventListener("click", () => {
    if (!$("letterText").value.trim()) {
        say("Write your letter first.", "var(--bad)");
        return;
    }
    const paper = $("letterText");
    paper.style.height = "auto";
    paper.style.height = paper.scrollHeight + "px";   // so the whole letter prints, not just the visible part
    const previousTitle = document.title;
    document.title = ($("name").value.trim() || "Cover letter") + " - Cover letter";
    window.print();
    document.title = previousTitle;
});

$("docxButton").addEventListener("click", async () => {

    const text = $("letterText").value;

    if (!text.trim()) {
        say("Write your letter first.", "var(--bad)");
        return;
    }

    say("Preparing your Word file...");

    try {

        const response = await fetch(`${API_BASE_URL}/api/resume/cover-letter/docx`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({ text })
        });

        if (response.status === 401) {
            window.location.href = "login.html";
            return;
        }

        if (!response.ok) {
            const data = await response.json().catch(() => ({}));
            say(data.message || "Could not create the Word file.", "var(--bad)");
            return;
        }

        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement("a");
        link.href = url;
        link.download = "cover-letter.docx";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
        say("Downloaded cover-letter.docx", "var(--ok)");

    } catch (error) {
        say("Unable to connect to the server.", "var(--bad)");
    }
});

$("copyButton").addEventListener("click", async () => {
    const text = $("letterText").value;
    if (!text.trim()) {
        say("Write your letter first.", "var(--bad)");
        return;
    }
    try {
        await navigator.clipboard.writeText(text);
        say("Copied to the clipboard.", "var(--ok)");
    } catch (error) {
        $("letterText").select();
        say("Select the text and copy it with Ctrl+C.");
    }
});

$("dashboardButton").addEventListener("click", () => { window.location.href = "dashboard.html"; });

$("logoutButton").addEventListener("click", async () => {
    try {
        await fetch(`${API_BASE_URL}/api/auth/logout`, { method: "POST", credentials: "include" });
    } catch (error) {
        // Leave the page either way.
    }
    window.location.replace("login.html");
});

(async function requireLogin() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/auth/me`, { credentials: "include" });
        if (!response.ok) window.location.replace("login.html");
    } catch (error) {
        // Server unreachable: generating will report the error.
    }
})();
