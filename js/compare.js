// Compare two saved analyses and draw the score trend.

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const $ = (id) => document.getElementById(id);
const SVG_NS = "http://www.w3.org/2000/svg";

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function say(text, color) {
    $("compareMessage").textContent = text;
    $("compareMessage").style.color = color || "";
}

function label(item) {
    const score = item.match_score === null || item.match_score === undefined ? "-" : Math.round(item.match_score) + "%";
    return `${item.created_at.slice(0, 10)} | ${item.job_title} | ${item.resume_name} | ${score}`;
}

// ---------- trend chart (oldest on the left) ----------

function drawTrend(items) {
    const box = $("trend");
    box.replaceChildren();

    const points = items
        .filter((i) => typeof i.match_score === "number")
        .slice()
        .reverse();

    if (points.length < 2) {
        box.appendChild(el("p", "trend-empty", "Run at least two analyses to see your score over time."));
        return;
    }

    const W = 640, H = 200, padL = 36, padR = 14, padT = 14, padB = 26;
    const x = (i) => padL + (i * (W - padL - padR)) / (points.length - 1);
    const y = (v) => padT + ((100 - v) * (H - padT - padB)) / 100;

    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Match score over time");

    const add = (tag, attrs, text) => {
        const node = document.createElementNS(SVG_NS, tag);
        Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
        if (text !== undefined) node.textContent = text;
        svg.appendChild(node);
        return node;
    };

    [0, 50, 100].forEach((v) => {
        add("line", { x1: padL, x2: W - padR, y1: y(v), y2: y(v), stroke: "#dde1ea", "stroke-width": 1 });
        add("text", { x: padL - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#5a6380" }, v + "%");
    });

    add("polyline", {
        points: points.map((p, i) => `${x(i)},${y(p.match_score)}`).join(" "),
        fill: "none", stroke: "#2a3bd1", "stroke-width": 2.5, "stroke-linejoin": "round"
    });

    points.forEach((p, i) => {
        const dot = add("circle", { cx: x(i), cy: y(p.match_score), r: 4.5, fill: "#2a3bd1" });
        const tip = document.createElementNS(SVG_NS, "title");
        tip.textContent = `${p.created_at.slice(0, 10)}: ${Math.round(p.match_score)}% (${p.job_title})`;
        dot.appendChild(tip);
    });

    add("text", { x: padL, y: H - 6, "font-size": 11, fill: "#5a6380" }, points[0].created_at.slice(0, 10));
    add("text", { x: W - padR, y: H - 6, "text-anchor": "end", "font-size": 11, fill: "#5a6380" },
        points[points.length - 1].created_at.slice(0, 10));

    box.appendChild(svg);
}

// ---------- comparison ----------

function chipGroup(title, items, kind) {
    if (!items.length) return null;
    const group = el("div", "chip-group");
    group.appendChild(el("h3", "", title));
    items.forEach((name) => group.appendChild(el("span", "chip " + kind, name)));
    return group;
}

function showComparison(c) {
    $("verdict").textContent = c.verdict;
    $("sameJob").textContent = c.same_job
        ? ""
        : "These two analyses were for different job descriptions, so the skill gaps are not directly comparable.";

    const rows = $("scoreRows");
    rows.replaceChildren();

    c.scores.forEach((s) => {
        const tr = el("tr");
        const show = (v) => (v === null || v === undefined ? "-" : Math.round(v) + "%");
        tr.appendChild(el("td", "", s.label));
        tr.appendChild(el("td", "", show(s.before)));
        tr.appendChild(el("td", "", show(s.after)));

        let text = "-", cls = "";
        if (s.change !== null) {
            text = (s.change > 0 ? "+" : "") + s.change;
            cls = s.change > 0 ? "up" : s.change < 0 ? "down" : "";
        }
        tr.appendChild(el("td", cls, text));
        rows.appendChild(tr);
    });

    const chips = $("chips");
    chips.replaceChildren();
    [
        chipGroup("Skills you added", c.skills_added, "good"),
        chipGroup("Gaps you closed", c.gaps_closed, "good"),
        chipGroup("Still missing", c.gaps_remaining, "bad"),
        chipGroup("New gaps", c.gaps_opened, "bad"),
        chipGroup("Skills no longer on the resume", c.skills_removed, "")
    ].forEach((group) => group && chips.appendChild(group));

    $("resultCard").hidden = false;
}

$("compareButton").addEventListener("click", async () => {

    const a = $("pickA").value, b = $("pickB").value;

    if (!a || !b || a === b) {
        say("Choose two different analyses.", "var(--bad)");
        return;
    }

    say("Comparing...");

    try {

        const response = await fetch(`${API_BASE_URL}/api/resume/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`,
            { credentials: "include" });
        const data = await response.json();

        if (!response.ok) {
            say(data.message || "Could not compare.", "var(--bad)");
            return;
        }

        say("");
        showComparison(data.comparison);

    } catch (error) {
        say("Unable to connect to the server.", "var(--bad)");
    }
});

$("dashboardButton").addEventListener("click", () => { window.location.href = "dashboard.html"; });
$("historyButton").addEventListener("click", () => { window.location.href = "history.html"; });

(async function init() {

    try {

        const response = await fetch(`${API_BASE_URL}/api/resume/history`, { credentials: "include" });

        if (response.status === 401) {
            window.location.replace("login.html");
            return;
        }

        const data = await response.json();
        const items = data.history || [];

        drawTrend(items);

        [$("pickA"), $("pickB")].forEach((select, which) => {
            items.forEach((item, index) => {
                const option = el("option", "", label(item));
                option.value = item.id;
                select.appendChild(option);
            });
            // Newest two by default (history is newest first).
            if (items.length > 1) select.selectedIndex = which === 0 ? 1 : 0;
        });

        if (items.length < 2) {
            say("You need at least two saved analyses to compare. Analyze a resume again after editing it.");
            $("compareButton").disabled = true;
        }

    } catch (error) {
        say("Unable to load your history.", "var(--bad)");
    }
})();
