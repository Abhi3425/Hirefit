/* Scroll-in motion for the landing-page feature sections: opacity/transform only, runs once per block. */
(function () {
    var blocks = [].slice.call(document.querySelectorAll(".sx-reveal"));
    var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

    function count(el) {
        var to = +el.getAttribute("data-count"), t0 = null;
        if (reduce) { el.textContent = to; return; }
        function step(t) {
            t0 = t0 || t;
            var p = Math.min((t - t0) / 1100, 1);
            el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3)));
            if (p < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    }

    function show(block) {
        block.classList.add("in");
        [].forEach.call(block.querySelectorAll("[data-count]"), count);
    }

    if (!("IntersectionObserver" in window) || reduce) { blocks.forEach(show); return; }
    var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
            if (e.isIntersecting) { show(e.target); io.unobserve(e.target); }
        });
    }, { threshold: 0.25 });
    blocks.forEach(function (b) { io.observe(b); });
})();
