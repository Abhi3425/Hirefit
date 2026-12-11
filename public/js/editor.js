// "Edit resume" card: change the resume text, re-score it against the same job, export as .docx.
(function () {
    const API = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
    let req;
    try { req = JSON.parse(sessionStorage.getItem("analysisRequest") || "null"); } catch (e) { return; }
    if (!req || !req.resume_text) return;

    const original = req.resume_text;
    const el = (tag, text, cls) => {
        const n = document.createElement(tag);
        if (text !== undefined) n.textContent = text;
        if (cls) n.className = cls;
        return n;
    };
    const button = (label, cls) => {
        const b = el("button", label, cls || "primary-button");
        b.type = "button";
        return b;
    };

    const card = el("section", undefined, "analysis-card");
    card.id = "editorCard";
    card.appendChild(el("h2", "Edit resume"));
    card.appendChild(el("p", "Change any line, then re-analyze to see how the score moves against this job description."));

    const ta = el("textarea", undefined, "editor-text");
    ta.rows = 22;
    ta.value = original;
    ta.spellcheck = true;
    ta.setAttribute("aria-label", "Resume text");
    card.appendChild(ta);

    const meta = el("p", undefined, "editor-meta");
    const status = el("span");
    status.setAttribute("role", "status");
    meta.appendChild(status);
    card.appendChild(meta);

    const row = el("div", undefined, "tailor-actions");
    const analyze = button("Re-analyze");
    const dl = button("Download .docx", "secondary-button");
    const reset = button("Reset to original", "secondary-button");
    [analyze, dl, reset].forEach((b) => row.appendChild(b));
    card.appendChild(row);

    const anchor = document.getElementById("tailorCard") || document.getElementById("qualityCard");
    if (anchor) anchor.insertAdjacentElement("beforebegin", card);
    else (document.querySelector("main") || document.body).appendChild(card);

    function words() { return (ta.value.trim().match(/\S+/g) || []).length; }
    function refresh() {
        const edited = ta.value !== original;
        status.textContent = words() + " words" + (edited ? " \u00b7 edited" : "");
        reset.disabled = !edited;
    }
    ta.addEventListener("input", refresh);
    refresh();

    reset.addEventListener("click", () => { ta.value = original; refresh(); });

    analyze.addEventListener("click", async () => {
        if (!ta.value.trim()) { status.textContent = "Resume text is empty"; return; }
        analyze.disabled = true;
        status.textContent = "Analyzing";
        try {
            const body = Object.assign({}, req, { resume_text: ta.value });
            const res = await fetch(API + "/api/resume/analyze", {
                method: "POST", credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            });
            const data = await res.json();
            if (data.status !== "success") { status.textContent = data.message || "Could not analyze"; return; }
            sessionStorage.setItem("analysisRequest", JSON.stringify(body));
            sessionStorage.setItem("analysisResult", JSON.stringify(data));
            location.reload();
        } catch (e) {
            status.textContent = "Could not reach the server";
        } finally {
            analyze.disabled = false;
        }
    });

    dl.addEventListener("click", async () => {
        try {
            const r = await fetch(API + "/api/resume/tailor/docx", {
                method: "POST", credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: ta.value })
            });
            if (!r.ok) { status.textContent = "Download failed"; return; }
            const url = URL.createObjectURL(await r.blob());
            const a = document.createElement("a");
            a.href = url; a.download = "resume.docx"; a.click();
            URL.revokeObjectURL(url);
        } catch (e) {
            status.textContent = "Could not reach the server";
        }
    });

    // The tailor card can send its result here.
    document.addEventListener("resume:load", (e) => {
        if (!e.detail || typeof e.detail.text !== "string") return;
        ta.value = e.detail.text;
        refresh();
        card.scrollIntoView({ behavior: "smooth", block: "start" });
        ta.focus();
    });
})();
