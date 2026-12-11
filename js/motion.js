// Motion for the whole app. One orchestrated moment per page (score count-up + pen loop +
// highlighter sweep), plus feedback for user actions (drag-and-drop, file chosen).
(function () {
    "use strict";
    var root = document.documentElement;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    root.classList.add("js-motion");

    function play(el) { el.classList.add("is-drawn"); }

    // Stagger index so highlights sweep one after another.
    function indexChildren(box) {
        Array.prototype.forEach.call(box.children, function (c, i) { c.style.setProperty("--i", Math.min(i, 12)); });
    }

    // Count a number like "72%" or "4" up from zero.
    function countUp(el, ms) {
        var m = /^\s*(-?\d+(?:\.\d+)?)(.*)$/.exec(el.textContent);
        if (!m || reduce) return;
        var target = parseFloat(m[1]), suffix = m[2], decimals = (m[1].split(".")[1] || "").length;
        var start = performance.now();
        el.textContent = (0).toFixed(decimals) + suffix;
        (function tick(now) {
            var t = Math.min(1, (now - start) / ms), eased = 1 - Math.pow(1 - t, 3);
            el.textContent = (target * eased).toFixed(decimals) + suffix;
            if (t < 1) requestAnimationFrame(tick); else el.textContent = m[1] + suffix;
        })(start);
    }

    function scoreMoment() {
        var card = document.querySelector(".score-card");
        var score = document.getElementById("matchScore");
        if (!card || !score) return;
        var tone = /low-score/.test(score.className) ? "low" : /medium-score/.test(score.className) ? "medium" : "high";
        card.dataset.tone = tone;
        var bar = document.getElementById("scoreProgress");
        if (bar && !reduce) {
            var w = bar.style.width;
            bar.style.width = "0%";
            void bar.offsetWidth;
            bar.style.width = w;
        }
        countUp(score, 1100);
        document.querySelectorAll(".score-detail-number, .quality-stat span").forEach(function (n) { countUp(n, 900); });
        play(card);
    }

    function init() {
        document.querySelectorAll(".keyword-container").forEach(indexChildren);

        // Reveal groups when they scroll into view.
        var groups = document.querySelectorAll(".reveal:not(.score-card)");
        if ("IntersectionObserver" in window) {
            var io = new IntersectionObserver(function (entries) {
                entries.forEach(function (e) { if (e.isIntersecting) { play(e.target); io.unobserve(e.target); } });
            }, { threshold: 0.3 });
            groups.forEach(function (g) { io.observe(g); });
        } else {
            groups.forEach(play);
        }

        scoreMoment();
        setupUpload();
    }

    // Upload area: drag-and-drop, plus a "file chosen" state.
    function setupUpload() {
        var area = document.querySelector(".upload-area");
        var input = document.getElementById("resumeFile");
        var label = document.getElementById("selectedFile");
        if (!area || !input) return;

        function sync() {
            var chosen = label && !/no file/i.test(label.textContent) && label.textContent.trim() !== "";
            area.classList.toggle("has-file", !!chosen);
        }
        if (label) new MutationObserver(sync).observe(label, { childList: true, characterData: true, subtree: true });
        sync();

        ["dragenter", "dragover"].forEach(function (t) {
            area.addEventListener(t, function (e) { e.preventDefault(); area.classList.add("is-dragging"); });
        });
        ["dragleave", "drop"].forEach(function (t) {
            area.addEventListener(t, function () { area.classList.remove("is-dragging"); });
        });
        area.addEventListener("drop", function (e) {
            e.preventDefault();
            if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
                input.files = e.dataTransfer.files;
                input.dispatchEvent(new Event("change", { bubbles: true }));
            }
        });
    }

    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();

    // Auth pages: play the marked-up resume line once the page is up.
    window.addEventListener("load", function () {
        var demo = document.querySelector(".markup-demo.reveal");
        if (demo) setTimeout(function () { play(demo); }, 250);
    });
})();
