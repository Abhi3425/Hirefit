// Fills the "Resume Quality" card from the saved analysis result.
(function () {
    let data;
    try { data = JSON.parse(sessionStorage.getItem("analysisResult") || "null"); } catch (e) { return; }
    if (!data || data.ats_score === undefined) return;

    const $ = (id) => document.getElementById(id);
    const card = $("qualityCard");
    if (!card) return;
    card.style.display = "";

    $("atsScore").textContent = Math.round(data.ats_score) + "%";
    $("similarityScore").textContent = Math.round(data.similarity_score || 0) + "%";
    $("keywordScore").textContent = Math.round(data.keyword_match_score || 0) + "%";
    $("metricsFound").textContent = data.metrics_found || 0;

    const badge = (label, ok) => {
        const el = document.createElement("span");
        el.className = "quality-badge " + (ok ? "ok" : "bad");
        el.textContent = (ok ? "\u2713 " : "\u2717 ") + label;
        return el;
    };
    const fill = (id, obj) => {
        const box = $(id);
        box.innerHTML = "";
        Object.entries(obj || {}).forEach(([k, v]) =>
            box.appendChild(badge(k.charAt(0).toUpperCase() + k.slice(1), v)));
    };
    fill("sectionBadges", data.sections);
    fill("contactBadges", data.contact);

    // ---- extras: experience check, learning tips, report download ----
    const addBlock = (title, node) => {
        const h = document.createElement("h3");
        h.textContent = title;
        card.appendChild(h);
        card.appendChild(node);
    };

    if (data.experience && data.experience.message) {
        const p = document.createElement("p");
        p.textContent = data.experience.message;
        addBlock("Experience check", p);
    }

    const w = data.wording;
    if (w) {
        const box = document.createElement("div");
        const add = (text) => { const p = document.createElement("p"); p.textContent = text; box.appendChild(p); };
        const list = (items) => {
            const ul = document.createElement("ul");
            items.forEach((t) => { const li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
            box.appendChild(ul);
        };

        (w.weak_phrases || []).forEach((x) => add("\"" + x.line + "\"  \u2192  " + x.tip));
        if ((w.buzzwords || []).length) add("Buzzwords to cut: " + w.buzzwords.join(", ") + ".");
        if (w.bullet_count && w.bullets_without_results_count) {
            add(w.bullets_without_results_count + " of " + w.bullet_count + " bullet points have no number. Examples:");
            list(w.bullets_without_results);
        }
        if (w.first_person_count >= 3) add("Found " + w.first_person_count + " uses of I / my. Start bullets with a verb instead.");
        if ((w.long_bullets || []).length) { add("Bullets that are too long:"); list(w.long_bullets); }

        addBlock("Wording check", box.childNodes.length ? box : (() => {
            const p = document.createElement("p");
            p.textContent = "No weak phrases or buzzwords found.";
            return p;
        })());
    }

    if (Array.isArray(data.learning_tips) && data.learning_tips.length) {
        const ul = document.createElement("ul");
        data.learning_tips.forEach((t) => {
            const li = document.createElement("li");
            li.textContent = t.skill + ": " + t.tip;
            ul.appendChild(li);
        });
        addBlock("How to close the gaps", ul);
    }

    if (data.analysis_id) {
        const a = document.createElement("a");
        a.href = (location.port === "5500" ? "http://127.0.0.1:5000" : "") + "/api/resume/history/" + data.analysis_id + "/report";
        a.textContent = "Download report";
        a.className = "quality-badge ok";
        a.style.textDecoration = "none";
        a.target = "_blank";
        card.appendChild(a);
    }

    // ---- AI review (shown only if the server has an API key) ----
    const API = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
    fetch(API + "/api/resume/ai-status", { credentials: "include" })
        .then((r) => r.json())
        .then((st) => { if (st.enabled) addAiButton(st.provider); })
        .catch(() => {});

    function addAiButton(provider) {
        const box = document.createElement("div");
        box.style.marginTop = "18px";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "primary-button";
        btn.textContent = "Get AI feedback";
        const labels = { local: "built-in offline AI", ollama: "local LLM (Ollama)", anthropic: "Claude" };
        const out = document.createElement("div");
        box.appendChild(btn);
        box.appendChild(out);
        card.appendChild(box);

        const text = (tag, content) => {
            const el = document.createElement(tag);
            el.textContent = content;
            return el;
        };
        const list = (title, items) => {
            if (!items || !items.length) return;
            out.appendChild(text("h3", title));
            const ul = document.createElement("ul");
            items.forEach((i) => ul.appendChild(text("li", i)));
            out.appendChild(ul);
        };

        btn.addEventListener("click", async () => {
            let req;
            try { req = JSON.parse(sessionStorage.getItem("analysisRequest") || "null"); } catch (e) { req = null; }
            if (!req) { out.textContent = "Please analyze your resume again to use AI feedback."; return; }
            btn.disabled = true;
            out.textContent = "Analyzing with " + (labels[provider] || "AI") + "... this can take up to a minute for LLMs.";
            try {
                const res = await fetch(API + "/api/resume/ai-review", {
                    method: "POST", credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ resume_text: req.resume_text, job_description: req.job_description })
                });
                const json = await res.json();
                if (json.status !== "success") { out.textContent = json.message || "AI review failed."; return; }
                const r = json.review;
                out.innerHTML = "";
                const note = text("small", "Generated by: " + (labels[json.provider] || json.provider));
                out.appendChild(note);
                out.appendChild(text("p", r.summary));
                list("Strengths", r.strengths);
                list("Improvements", r.improvements);
                if (r.rewritten_bullets.length) {
                    out.appendChild(text("h3", "Stronger bullet points"));
                    r.rewritten_bullets.forEach((b) => {
                        const p = document.createElement("p");
                        p.appendChild(text("em", "Before: " + b.original));
                        p.appendChild(document.createElement("br"));
                        p.appendChild(text("strong", "After: " + b.improved));
                        out.appendChild(p);
                    });
                }
                if (r.tailored_summary) { out.appendChild(text("h3", "Suggested summary")); out.appendChild(text("p", r.tailored_summary)); }
                if (r.role_fit && r.role_fit.length) {
                    list("Closest role profiles", r.role_fit.map((x) => x.role + " (" + Math.round(x.fit) + "% fit)"));
                }
                list("Likely interview questions", r.interview_questions);
            } catch (e) {
                out.textContent = "Could not reach the server.";
            } finally {
                btn.disabled = false;
            }
        });
    }
})();
