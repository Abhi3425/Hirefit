// Landing-page motion, written in plain JavaScript (no libraries, no build step).
// These are vanilla versions of motion patterns popular on 21st.dev: split text, scroll-triggered
// stagger, tilt card with spotlight, scroll progress bar, and a header that hides on scroll down.
// 21st.dev's own components are React + Tailwind + Motion, which this plain HTML project cannot load.
(function () {
    "use strict";

    var root = document.documentElement;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) return;                      // people who ask for less motion get the static page

    root.classList.add("fx");                // CSS hides the "before" state only when this script is running

    // 1. Split text: each word of [data-split] rises into place, one after another.
    document.querySelectorAll("[data-split]").forEach(function (el) {
        var words = el.textContent.trim().split(/\s+/);
        el.setAttribute("aria-label", words.join(" "));
        el.textContent = "";
        words.forEach(function (word, i) {
            var outer = document.createElement("span");
            outer.className = "fx-word";
            outer.setAttribute("aria-hidden", "true");
            var inner = document.createElement("span");
            inner.textContent = word;
            inner.style.setProperty("--w", i);
            outer.appendChild(inner);
            el.appendChild(outer);
            if (i < words.length - 1) el.appendChild(document.createTextNode(" "));
        });
        requestAnimationFrame(function () { el.classList.add("fx-in"); });
    });

    // 2. Scroll-triggered rise, with a stagger across the children of [data-stagger].
    document.querySelectorAll("[data-stagger]").forEach(function (group) {
        Array.prototype.forEach.call(group.children, function (child, i) {
            child.classList.add("fx-rise");
            child.style.setProperty("--d", Math.min(i, 8) * 70 + "ms");
        });
    });
    document.querySelectorAll("[data-rise]").forEach(function (el) { el.classList.add("fx-rise"); });

    var rising = document.querySelectorAll(".fx-rise");
    if ("IntersectionObserver" in window) {
        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("fx-in");
                    io.unobserve(entry.target);
                }
            });
        }, { threshold: 0.15 });
        rising.forEach(function (el) { io.observe(el); });
    } else {
        rising.forEach(function (el) { el.classList.add("fx-in"); });
    }

    // 3. Tilt card with a spotlight that follows the pointer (mouse and pen only).
    if (window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
        document.querySelectorAll("[data-tilt]").forEach(function (card) {
            var frame = 0;
            card.addEventListener("pointermove", function (e) {
                cancelAnimationFrame(frame);
                frame = requestAnimationFrame(function () {
                    var r = card.getBoundingClientRect();
                    var x = (e.clientX - r.left) / r.width;
                    var y = (e.clientY - r.top) / r.height;
                    card.style.setProperty("--rx", ((0.5 - y) * 8).toFixed(2) + "deg");
                    card.style.setProperty("--ry", ((x - 0.5) * 8).toFixed(2) + "deg");
                    card.style.setProperty("--mx", (x * 100).toFixed(1) + "%");
                    card.style.setProperty("--my", (y * 100).toFixed(1) + "%");
                });
            });
            card.addEventListener("pointerleave", function () {
                cancelAnimationFrame(frame);
                card.style.setProperty("--rx", "0deg");
                card.style.setProperty("--ry", "0deg");
            });
        });
    }

    // 4 and 5. Scroll progress bar, and a header that hides while scrolling down.
    var bar = document.querySelector(".scroll-progress");
    var header = document.querySelector("[data-hide-on-scroll]");
    var lastY = window.scrollY, ticking = false;

    function onScroll() {
        var y = window.scrollY;
        if (bar) {
            var max = document.documentElement.scrollHeight - window.innerHeight;
            bar.style.transform = "scaleX(" + (max > 0 ? Math.min(1, y / max) : 0) + ")";
        }
        if (header) {
            var goingDown = y > lastY + 4, goingUp = y < lastY - 4;
            if (y < 80 || goingUp) header.classList.remove("is-hidden");
            else if (goingDown) header.classList.add("is-hidden");
            header.classList.toggle("is-stuck", y > 8);
        }
        lastY = y;
        ticking = false;
    }

    window.addEventListener("scroll", function () {
        if (!ticking) { ticking = true; requestAnimationFrame(onScroll); }
    }, { passive: true });
    onScroll();

    // Keep the header visible while a keyboard user tabs through it.
    if (header) header.addEventListener("focusin", function () { header.classList.remove("is-hidden"); });
})();
