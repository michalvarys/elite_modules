(function () {
    "use strict";

    // Střídání bannerů na /imi-jack: šipky, tečky, posun prstem; pauza pod myší a při fokusu.
    function setup(root) {
        const slides = [...root.querySelectorAll(".o_ij_slide")];
        const dots = [...root.querySelectorAll(".o_ij_dot")];
        if (slides.length < 2) {
            return;
        }
        let index = 0;
        let paused = false;

        function show(next) {
            index = (next + slides.length) % slides.length;
            slides.forEach((slide, i) => {
                const active = i === index;
                slide.classList.toggle("is-active", active);
                slide.toggleAttribute("inert", !active);
            });
            dots.forEach((dot, i) => {
                const active = i === index;
                dot.classList.toggle("is-active", active);
                if (active) {
                    dot.setAttribute("aria-current", "true");
                } else {
                    dot.removeAttribute("aria-current");
                }
            });
        }

        root.querySelector(".o_ij_prev").addEventListener("click", () => show(index - 1));
        root.querySelector(".o_ij_next").addEventListener("click", () => show(index + 1));
        dots.forEach((dot) => dot.addEventListener("click", () => show(Number(dot.dataset.index))));

        root.addEventListener("mouseenter", () => (paused = true));
        root.addEventListener("mouseleave", () => (paused = false));
        root.addEventListener("focusin", () => (paused = true));
        root.addEventListener("focusout", () => (paused = false));

        let startX = null;
        root.addEventListener("touchstart", (ev) => (startX = ev.touches[0].clientX), { passive: true });
        root.addEventListener("touchend", (ev) => {
            if (startX === null) {
                return;
            }
            const dx = ev.changedTouches[0].clientX - startX;
            startX = null;
            if (Math.abs(dx) > 40) {
                show(dx < 0 ? index + 1 : index - 1);
            }
        });

        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            return;
        }
        const seconds = Number(root.dataset.interval) || 5;
        setInterval(() => {
            if (!paused && !document.hidden) {
                show(index + 1);
            }
        }, seconds * 1000);
    }

    function start() {
        document.querySelectorAll(".o_ij_banners").forEach(setup);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
