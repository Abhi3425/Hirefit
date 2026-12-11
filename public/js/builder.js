// Resume builder: form -> live preview -> PDF (browser print) or Word (server).

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const STORE_KEY = "resumeBuilderDraft";

const LISTS = {
    experience: {
        blank: { role: "", company: "", dates: "", bullets: "" },
        fields: [
            ["role", "Job title", "input"],
            ["company", "Company", "input"],
            ["dates", "Dates (e.g. Jan 2022 - Present)", "input"],
            ["bullets", "What you did (one achievement per line)", "textarea"]
        ]
    },
    education: {
        blank: { degree: "", school: "", dates: "", details: "" },
        fields: [
            ["degree", "Degree", "input"],
            ["school", "School", "input"],
            ["dates", "Dates", "input"],
            ["details", "Details (optional)", "input"]
        ]
    },
    projects: {
        blank: { name: "", details: "" },
        fields: [
            ["name", "Project name", "input"],
            ["details", "What it does and what you used", "textarea"]
        ]
    }
};

function blankResume() {
    return {
        template: "classic",
        accent: "#2a3bd1",
        personal: { name: "", title: "", email: "", phone: "", location: "", links: "" },
        summary: "",
        skills: "",
        experience: [{ ...LISTS.experience.blank }],
        education: [{ ...LISTS.education.blank }],
        projects: [{ ...LISTS.projects.blank }]
    };
}

function loadDraft() {
    const base = blankResume();
    try {
        const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
        if (saved && typeof saved === "object") {
            Object.assign(base, saved);
            base.personal = Object.assign(blankResume().personal, saved.personal || {});
            for (const name of Object.keys(LISTS)) {
                if (!Array.isArray(base[name]) || !base[name].length) {
                    base[name] = [{ ...LISTS[name].blank }];
                }
            }
        }
    } catch (error) {
        // Storage unavailable or corrupt: start with a blank resume.
    }
    return base;
}

let state = loadDraft();

const form = document.getElementById("builderForm");
const preview = document.getElementById("preview");
const messageBox = document.getElementById("builderMessage");

function saveDraft() {
    try {
        localStorage.setItem(STORE_KEY, JSON.stringify(state));
    } catch (error) {
        // Private mode or full storage: the draft just will not persist.
    }
}

// ---------- tiny DOM helper (text only, so nothing typed can run as HTML) ----------

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function getPath(path) {
    return path.split(".").reduce((obj, key) => (obj ? obj[key] : undefined), state);
}

function setPath(path, value) {
    const keys = path.split(".");
    const last = keys.pop();
    const target = keys.reduce((obj, key) => obj[key], state);
    target[last] = value;
}

// ---------- form ----------

function renderList(name) {
    const box = document.getElementById("list-" + name);
    box.replaceChildren();

    state[name].forEach((item, index) => {
        const entry = el("div", "entry");

        const remove = el("button", "remove-button", "Remove");
        remove.type = "button";
        remove.dataset.remove = name;
        remove.dataset.index = index;
        entry.appendChild(remove);

        for (const [field, label, kind] of LISTS[name].fields) {
            const group = el("div", "form-group");
            const id = `${name}-${index}-${field}`;
            const labelEl = el("label", "", label);
            labelEl.htmlFor = id;
            const input = document.createElement(kind);
            input.id = id;
            input.value = item[field] || "";
            input.dataset.list = name;
            input.dataset.index = index;
            input.dataset.field = field;
            if (kind === "textarea") input.rows = 3;
            input.maxLength = kind === "textarea" ? 1500 : 150;
            group.append(labelEl, input);
            entry.appendChild(group);
        }

        box.appendChild(entry);
    });
}

const TEMPLATE_NAMES = ["classic", "modern", "compact", "executive", "minimal", "banner", "elegant"];

function markTemplate() {
    if (!TEMPLATE_NAMES.includes(state.template)) state.template = "classic";
    form.querySelectorAll("[data-template]").forEach((button) => {
        button.setAttribute("aria-pressed", String(button.dataset.template === state.template));
    });
    form.querySelectorAll(".thumb").forEach((thumb) => thumb.style.setProperty("--c", state.accent));
}

function fillStaticFields() {
    form.querySelectorAll("[data-path]").forEach((input) => {
        input.value = getPath(input.dataset.path) || "";
    });
    markTemplate();
    Object.keys(LISTS).forEach(renderList);
}

form.addEventListener("input", (event) => {
    const t = event.target;

    if (t.dataset.path) {
        setPath(t.dataset.path, t.value);
        markTemplate();
    } else if (t.dataset.list) {
        state[t.dataset.list][Number(t.dataset.index)][t.dataset.field] = t.value;
    } else {
        return;
    }

    saveDraft();
    renderPreview();
});

form.addEventListener("click", (event) => {
    const t = event.target.closest("button") || event.target;

    if (t.dataset.template) {
        state.template = t.dataset.template;
        markTemplate();
    } else if (t.dataset.add) {
        if (state[t.dataset.add].length < 20) {
            state[t.dataset.add].push({ ...LISTS[t.dataset.add].blank });
            renderList(t.dataset.add);
        }
    } else if (t.dataset.remove) {
        const list = state[t.dataset.remove];
        list.splice(Number(t.dataset.index), 1);
        if (!list.length) list.push({ ...LISTS[t.dataset.remove].blank });
        renderList(t.dataset.remove);
    } else {
        return;
    }

    saveDraft();
    renderPreview();
});

// ---------- preview ----------

function addSection(root, title) {
    root.appendChild(el("h3", "", title));
}

function hasText(item) {
    return Object.values(item).some((value) => String(value).trim());
}

function renderPreview() {
    const me = state.personal;
    preview.className = "paper tpl-" + state.template;
    preview.style.setProperty("--accent", state.accent);
    preview.replaceChildren();

    const top = el("div", "r-top");
    top.appendChild(el("div", "r-name", me.name || "Your Name"));
    if (me.title) top.appendChild(el("div", "r-title", me.title));
    const contact = [me.email, me.phone, me.location, me.links].filter(Boolean).join("  |  ");
    if (contact) top.appendChild(el("div", "r-contact", contact));
    preview.appendChild(top);

    if (state.summary.trim()) {
        addSection(preview, "Summary");
        preview.appendChild(el("p", "", state.summary.trim()));
    }

    const jobs = state.experience.filter(hasText);
    if (jobs.length) {
        addSection(preview, "Experience");
        jobs.forEach((job) => {
            const row = el("div", "r-entry");
            const head = el("div", "r-head");
            head.append(el("span", "", [job.role, job.company].filter(Boolean).join(", ")), el("span", "", job.dates));
            row.appendChild(head);
            const bullets = job.bullets.split("\n").map((b) => b.replace(/^[-*\u2022\s]+/, "").trim()).filter(Boolean);
            if (bullets.length) {
                const ul = el("ul");
                bullets.forEach((b) => ul.appendChild(el("li", "", b)));
                row.appendChild(ul);
            }
            preview.appendChild(row);
        });
    }

    const schools = state.education.filter(hasText);
    if (schools.length) {
        addSection(preview, "Education");
        schools.forEach((edu) => {
            const row = el("div", "r-entry");
            const head = el("div", "r-head");
            head.append(el("span", "", [edu.degree, edu.school].filter(Boolean).join(", ")), el("span", "", edu.dates));
            row.appendChild(head);
            if (edu.details.trim()) row.appendChild(el("p", "", edu.details.trim()));
            preview.appendChild(row);
        });
    }

    if (state.skills.trim()) {
        addSection(preview, "Skills");
        preview.appendChild(el("p", "", state.skills.trim()));
    }

    const projects = state.projects.filter(hasText);
    if (projects.length) {
        addSection(preview, "Projects");
        projects.forEach((project) => {
            const row = el("div", "r-entry");
            row.appendChild(el("div", "r-head", project.name));
            if (project.details.trim()) row.appendChild(el("p", "", project.details.trim()));
            preview.appendChild(row);
        });
    }

    if (!me.name && !jobs.length && !schools.length && !state.summary.trim() && !state.skills.trim()) {
        preview.appendChild(el("p", "r-empty", "Start typing on the left and your resume appears here."));
    }
}

// ---------- downloads and account ----------

function say(text, color) {
    messageBox.textContent = text;
    messageBox.style.color = color || "";
}

document.getElementById("pdfButton").addEventListener("click", () => {
    const name = (state.personal.name || "resume").trim();
    const previousTitle = document.title;
    document.title = name + " - Resume";   // becomes the default PDF file name
    window.print();
    document.title = previousTitle;
});

document.getElementById("docxButton").addEventListener("click", async () => {
    say("Preparing your Word file...");

    try {
        const response = await fetch(`${API_BASE_URL}/api/resume/builder/docx`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify(state)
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
        link.download = "resume.docx";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
        say("Downloaded resume.docx", "var(--ok)");

    } catch (error) {
        say("Unable to connect to the server.", "var(--bad)");
    }
});

document.getElementById("clearButton").addEventListener("click", () => {
    if (window.confirm("Clear everything and start over?")) {
        state = blankResume();
        saveDraft();
        fillStaticFields();
        renderPreview();
    }
});

document.getElementById("dashboardButton").addEventListener("click", () => {
    window.location.href = "dashboard.html";
});

document.getElementById("logoutButton").addEventListener("click", async () => {
    try {
        await fetch(`${API_BASE_URL}/api/auth/logout`, { method: "POST", credentials: "include" });
    } catch (error) {
        // Leave the page either way.
    }
    window.location.replace("login.html");
});

async function requireLogin() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/auth/me`, { credentials: "include" });
        if (!response.ok) {
            window.location.replace("login.html");
        }
    } catch (error) {
        // Server unreachable: the preview still works; downloads will report the error.
    }
}

fillStaticFields();
renderPreview();
requireLogin();
