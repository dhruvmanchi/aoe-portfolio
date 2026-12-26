/* ==========================================================================
   AoE Portfolio: shared motion logic for the home page and every project page.
   Plain JavaScript, no libraries. The look of each effect lives in motion.css;
   this file only decides when things happen.
   ========================================================================== */
(() => {
  "use strict";

  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const finePointer = matchMedia("(hover: hover) and (pointer: fine)");

  /* One animation loop for the whole page ---------------------------------
     A task returns true while it still has somewhere to go. The loop stops
     when every task has settled, so an idle page costs nothing. */
  const ticker = (() => {
    const tasks = new Set();
    let frame = 0;

    const run = () => {
      frame = 0;
      for (const task of tasks) {
        if (!task()) tasks.delete(task);
      }
      if (tasks.size) frame = requestAnimationFrame(run);
    };

    return {
      add(task) {
        tasks.add(task);
        if (!frame) frame = requestAnimationFrame(run);
      },
      remove(task) {
        tasks.delete(task);
      },
    };
  })();

  const lerp = (from, to, amount) => from + (to - from) * amount;

  /* Scroll reveals --------------------------------------------------------- */
  function initReveals() {
    const items = [...document.querySelectorAll("[data-reveal]")];
    const show = (item) => item.classList.add("is-in");

    if (!root.classList.contains("motion") || !("IntersectionObserver" in window)) {
      items.forEach(show);
      return;
    }

    const waiting = new Set(items);

    const observer = new IntersectionObserver(
      (entries) => {
        let revealed = false;
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          reveal(entry.target);
          revealed = true;
        }
        // After a jump (End key, find in page) don't leave gaps higher up.
        if (revealed) {
          for (const item of waiting) {
            if (item.getBoundingClientRect().bottom < 0) reveal(item);
          }
        }
      },
      { rootMargin: "0px 0px -7% 0px" }
    );

    function reveal(item) {
      waiting.delete(item);
      observer.unobserve(item);
      show(item);
    }

    items.forEach((item) => observer.observe(item));

    // Keyboard users should never land on something invisible.
    document.addEventListener("focusin", (event) => {
      const item = event.target.closest("[data-reveal]");
      if (item && waiting.has(item)) reveal(item);
    });
  }

  /* Scroll-linked depth, for browsers without CSS scroll timelines ---------- */
  function initDepthFallback() {
    if (!root.classList.contains("motion")) return;
    if (CSS.supports("animation-timeline: view()")) return;

    const heroBackground = document.querySelector(".hero__bg");
    const progress = document.querySelector(".progress");
    const visible = new Set();
    const tokens = getComputedStyle(root);
    const drift = parseFloat(tokens.getPropertyValue("--drift")) || 16;
    const zoom = parseFloat(tokens.getPropertyValue("--zoom")) || 1.07;

    const update = () => {
      const height = innerHeight;

      // Read everything first, then write, so layout runs once per frame.
      const reads = [...visible].map((element) => {
        const box = element.parentElement.getBoundingClientRect();
        return [element, (height - box.top) / (height + box.height)];
      });

      for (const [element, raw] of reads) {
        const amount = Math.min(1, Math.max(0, raw));
        element.style.translate = `0 ${(drift * (1 - 2 * amount)).toFixed(2)}px`;
        const image = element.querySelector("img");
        if (image) {
          const settled = Math.min(1, amount / 0.42);
          image.style.scale = lerp(zoom, 1, settled).toFixed(4);
        }
      }

      if (heroBackground) {
        const amount = Math.min(1, scrollY / 520);
        heroBackground.style.translate = `0 ${(84 * amount).toFixed(1)}px`;
        heroBackground.style.scale = lerp(1, 1.05, amount).toFixed(4);
      }

      if (progress) {
        const range = root.scrollHeight - height;
        progress.style.setProperty("--read", range > 0 ? (scrollY / range).toFixed(4) : 0);
      }

      return false;
    };

    const observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          const element = target.querySelector(".drift");
          if (isIntersecting) visible.add(element);
          else visible.delete(element);
        }
        ticker.add(update);
      },
      { rootMargin: "80px 0px" }
    );

    document.querySelectorAll(".tile--media").forEach((tile) => observer.observe(tile));
    addEventListener("scroll", () => ticker.add(update), { passive: true });
    addEventListener("resize", () => ticker.add(update), { passive: true });
    ticker.add(update);
  }

  /* Custom cursor ---------------------------------------------------------- */
  function initCursor() {
    if (!finePointer.matches || calm.matches) return;

    const make = (kind) => {
      const element = document.createElement("div");
      element.className = `cursor cursor--${kind}`;
      element.setAttribute("aria-hidden", "true");
      element.append(document.createElement("i"));
      document.body.append(element);
      return element;
    };

    const dot = make("dot");
    const ring = make("ring");
    const parts = [dot, ring];
    const pointer = { x: 0, y: 0 };
    const trail = { x: 0, y: 0 };
    let on = false;

    const place = (element, x, y) => {
      element.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
    };

    const follow = () => {
      trail.x = lerp(trail.x, pointer.x, 0.22);
      trail.y = lerp(trail.y, pointer.y, 0.22);
      const settled = Math.hypot(trail.x - pointer.x, trail.y - pointer.y) < 0.1;
      if (settled) Object.assign(trail, pointer);
      place(ring, trail.x, trail.y);
      return !settled;
    };

    const toggle = (next) => {
      if (on === next) return;
      on = next;
      root.classList.toggle("has-cursor", next);
      parts.forEach((part) => part.classList.toggle("is-on", next));
    };

    const stateFor = (target) => {
      if (target.closest(".project__art")) return "media";
      if (target.closest("a, button, [role=button]")) return "link";
      if (target.closest(".frame")) return "media";
      if (target.closest(".text p, .text li")) return "text";
      return "";
    };

    addEventListener(
      "pointermove",
      (event) => {
        if (event.pointerType !== "mouse") return toggle(false);
        pointer.x = event.clientX;
        pointer.y = event.clientY;
        if (!on) Object.assign(trail, pointer);
        toggle(true);
        place(dot, pointer.x, pointer.y);
        ticker.add(follow);
      },
      { passive: true }
    );

    document.addEventListener("pointerover", (event) => {
      // Embedded documents and videos keep the visitor's normal cursor.
      if (event.target.tagName === "IFRAME") return toggle(false);
      const state = stateFor(event.target);
      parts.forEach((part) => (part.dataset.state = state));
    });

    addEventListener("pointerdown", (event) => {
      if (event.pointerType !== "mouse") return toggle(false);
      parts.forEach((part) => part.classList.add("is-down"));
    });
    addEventListener("pointerup", () => {
      parts.forEach((part) => part.classList.remove("is-down"));
    });

    root.addEventListener("pointerleave", () => toggle(false));
  }

  /* Magnetic tabs and buttons ---------------------------------------------- */
  function initMagnets() {
    if (!finePointer.matches || calm.matches) return;

    document.querySelectorAll("[data-magnetic]").forEach((element) => {
      const reach = Number(element.dataset.magnetic) || 6;
      const target = { x: 0, y: 0 };
      const now = { x: 0, y: 0 };
      let box = null;

      const pull = () => {
        now.x = lerp(now.x, target.x, 0.16);
        now.y = lerp(now.y, target.y, 0.16);
        const settled = Math.hypot(now.x - target.x, now.y - target.y) < 0.05;
        if (settled) Object.assign(now, target);
        const resting = settled && !target.x && !target.y;
        element.style.translate = resting ? "" : `${now.x.toFixed(2)}px ${now.y.toFixed(2)}px`;
        return !settled;
      };

      element.addEventListener("pointerenter", () => {
        box = element.getBoundingClientRect();
      });

      element.addEventListener("pointermove", (event) => {
        if (!box || event.pointerType !== "mouse") return;
        target.x = ((event.clientX - box.left) / box.width - 0.5) * 2 * reach;
        target.y = ((event.clientY - box.top) / box.height - 0.5) * 2 * reach * 0.6;
        ticker.add(pull);
      });

      element.addEventListener("pointerleave", () => {
        box = null;
        target.x = 0;
        target.y = 0;
        ticker.add(pull);
      });
    });
  }

  /* Moving between projects ------------------------------------------------ */
  function initPageTransitions() {
    // Keep the open project's tab in view on narrow screens.
    const strip = document.querySelector(".tabs");
    const current = strip && strip.querySelector("[aria-current]");
    if (current) {
      const center = () => {
        // Home is pinned at the left, so center within the space beside it.
        const pinned = strip.firstElementChild.offsetWidth;
        const spare = strip.clientWidth - pinned - current.offsetWidth;
        strip.scrollLeft = current.offsetLeft - pinned - Math.max(0, spare / 2);
      };
      center();
      addEventListener("resize", center);
    }

    // Chrome, Edge and Safari cross-fade pages from CSS alone.
    if ("CSSViewTransitionRule" in window || !root.classList.contains("motion")) return;

    document.addEventListener("click", (event) => {
      const link = event.target.closest("a[data-project]");
      if (!link || event.defaultPrevented || event.button !== 0) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      root.classList.add("is-leaving");
      setTimeout(() => location.assign(link.href), 200);
    });

    // Coming back with the Back button must not show a faded page.
    addEventListener("pageshow", () => root.classList.remove("is-leaving"));
  }

  /* If the visitor turns on reduced motion while the page is open ----------- */
  calm.addEventListener("change", () => {
    if (calm.matches) location.reload();
  });

  initReveals();
  initDepthFallback();
  initCursor();
  initMagnets();
  initPageTransitions();
})();
