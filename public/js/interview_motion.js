// Motion for the interview and demo pages, in the same language as the rest of the app:
// highlighter on what you covered, red pen around what is missing, numbers that count up.
// Plain JavaScript. With "reduce motion" on, every effect lands on its final state at once.
(function () {
    "use strict";

    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var SVG_NS = "http://www.w3.org/2000/svg";
    // The same hand-drawn loop that circles "Kubernetes" on the landing page.
    var LOOP_PATH = "M10 24 C 4 10, 40 3, 68 4 C 102 5, 118 14, 113 26 C 108 37, 70 38, 40 36 C 14 34, 3 27, 9 15";
    var typing = null;

    // Two frames, so the browser has painted the "before" state and the transition has something to run from.
    function afterPaint(fn) {
        requestAnimationFrame(function () { requestAnimationFrame(fn); });
    }

    // Play a .reveal container's pen / highlighter animation again (it only plays once per class change).
    function replay(el) {
        if (!el) return;
        el.classList.remove("is-drawn");
        void el.offsetWidth;
        if (reduce) { el.classList.add("is-drawn"); return; }
        afterPaint(function () { el.classList.add("is-drawn"); });
    }

    // Restart a one-shot CSS animation on an element that stays on screen (e.g. the next question sliding in).
    function swap(el, className) {
        if (!el) return;
        var name = className || "q-swap";
        el.classList.remove(name);
        void el.offsetWidth;
        el.classList.add(name);
    }

    function stagger(list) {
        Array.prototype.forEach.call(list.children, function (child, i) {
            child.style.setProperty("--i", Math.min(i, 10));
        });
    }

    function loopSvg() {
        var svg = document.createElementNS(SVG_NS, "svg");
        svg.setAttribute("class", "pen-loop");
        svg.setAttribute("viewBox", "0 0 120 40");
        svg.setAttribute("preserveAspectRatio", "none");
        svg.setAttribute("aria-hidden", "true");
        var path = document.createElementNS(SVG_NS, "path");
        path.setAttribute("pathLength", "1");
        path.setAttribute("d", LOOP_PATH);
        svg.appendChild(path);
        return svg;
    }

    // Score badge: a ring that draws round to the score while the number counts up.
    // The caller sets the tone class (good / mid / low) first. data-counted becomes "true" when it has finished.
    function badge(el, score) {
        var target = Math.max(0, Math.min(10, Number(score) || 0));
        el.textContent = "";
        el.dataset.counted = "false";
        el.setAttribute("role", "img");
        el.setAttribute("aria-label", "Score " + target.toFixed(1) + " out of 10");

        var svg = document.createElementNS(SVG_NS, "svg");
        svg.setAttribute("viewBox", "0 0 72 72");
        svg.setAttribute("aria-hidden", "true");
        var track = document.createElementNS(SVG_NS, "circle");
        var ring = document.createElementNS(SVG_NS, "circle");
        [track, ring].forEach(function (c) {
            c.setAttribute("cx", "36");
            c.setAttribute("cy", "36");
            c.setAttribute("r", "31");
        });
        track.setAttribute("class", "ring-bg");
        ring.setAttribute("class", "ring-fg");
        ring.setAttribute("pathLength", "1");
        svg.appendChild(track);
        svg.appendChild(ring);

        var number = document.createElement("span");
        number.className = "num";
        el.appendChild(svg);
        el.appendChild(number);

        var finalOffset = String(1 - target / 10);
        if (reduce) {
            ring.style.strokeDashoffset = finalOffset;
            number.textContent = target.toFixed(1);
            el.dataset.counted = "true";
            return;
        }

        ring.style.strokeDashoffset = "1";
        number.textContent = (0).toFixed(1);
        afterPaint(function () { ring.style.strokeDashoffset = finalOffset; });   // the CSS transition draws it

        var start = performance.now(), ms = 950;
        (function tick(now) {
            var t = Math.min(1, (now - start) / ms), eased = 1 - Math.pow(1 - t, 3);
            number.textContent = (target * eased).toFixed(1);
            if (t < 1) {
                requestAnimationFrame(tick);
            } else {
                number.textContent = target.toFixed(1);
                el.dataset.counted = "true";
            }
        })(start);
    }

    // Key ideas: highlighted = you covered it, circled in red pen = still missing (same as the analysis page).
    function concepts(row, box, hit, missed) {
        box.textContent = "";
        var n = 0;
        (hit || []).forEach(function (word) {
            var mark = document.createElement("mark");
            mark.className = "concept";
            mark.textContent = word;
            mark.style.setProperty("--i", n++);
            box.appendChild(mark);
        });
        (missed || []).forEach(function (word) {
            var chip = document.createElement("span");
            chip.className = "concept missed";
            chip.textContent = word;
            chip.style.setProperty("--i", n++);
            chip.appendChild(loopSvg());
            box.appendChild(chip);
        });
        row.hidden = !n;
        if (n) replay(row);
    }

    // Small score bars under each reviewed answer; they grow to the score.
    function bars(list) {
        var fills = list.querySelectorAll(".bar i");
        Array.prototype.forEach.call(fills, function (fill) {
            var width = (Number(fill.dataset.score) || 0) * 10 + "%";
            if (reduce) { fill.style.width = width; return; }
            fill.style.width = "0%";
            afterPaint(function () { fill.style.width = width; });
        });
    }

    // "The interviewer is reading your answer..." with three bouncing dots.
    function thinking(box, text) {
        box.style.color = "";
        box.textContent = text;
        var dots = document.createElement("span");
        dots.className = "dots";
        dots.setAttribute("aria-hidden", "true");
        for (var i = 0; i < 3; i++) dots.appendChild(document.createElement("span"));
        box.appendChild(dots);
    }

    function cancelTyping() {
        if (typing) {
            cancelAnimationFrame(typing);
            typing = null;
        }
    }

    // Type text into a textarea like a person would, in about a second. onStep runs after every change.
    function typeInto(area, text, onStep, onDone) {
        cancelTyping();
        function finish() {
            area.readOnly = false;
            if (onDone) onDone();
        }
        if (reduce) {
            area.value = text;
            if (onStep) onStep();
            finish();
            return;
        }
        area.readOnly = true;
        var i = 0, per = Math.max(2, Math.ceil(text.length / 60));
        (function step() {
            i = Math.min(text.length, i + per);
            area.value = text.slice(0, i);
            area.scrollTop = area.scrollHeight;
            if (onStep) onStep();
            if (i < text.length) {
                typing = requestAnimationFrame(step);
            } else {
                typing = null;
                finish();
            }
        })();
    }

    window.InterviewMotion = {
        reduce: reduce, replay: replay, swap: swap, stagger: stagger, badge: badge,
        concepts: concepts, bars: bars, thinking: thinking, typeInto: typeInto, cancelTyping: cancelTyping
    };
})();
