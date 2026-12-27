/* Scrolling effects without a library. Load scroll.css in the head and this file with defer.
 *
 *   data-reveal            the block rises and fades in when it comes into view
 *   data-reveal="lines"    a headline or short text arrives line by line, each a moment later. Never for long text
 *   data-reveal="draw"     a chart line or rule is drawn from left to right
 *   data-stagger           on a parent: its data-reveal children follow each other
 *   data-count             the first number in the text counts up to its value. The real value stays in the HTML
 *   data-drift             on a frame around one picture: the picture moves a little slower than the page
 *   data-steps             holds data-step blocks and one data-scenes panel, whose children match the steps in order
 *   data-header            gets the class is-solid once the page has scrolled
 *
 * Each effect plays once. With reduced motion, or <html data-motion="off"> for tests and pictures, all is shown at once.
 */
(() => {
  "use strict";
  const root = document.documentElement, all = (s, from = document) => [...from.querySelectorAll(s)];
  const header = document.querySelector("[data-header]");
  const solid = () => header?.classList.toggle("is-solid", scrollY > 24);
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  solid(); addEventListener("scroll", solid, { passive: true });
  if (calm.matches || root.dataset.motion === "off" || !("IntersectionObserver" in window)) return;
  root.classList.add("motion");

  const LINE = 110, LONGEST = 700;   // milliseconds between lines, and the most that anything waits

  function lines(box) {
    const words = [], walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), texts = [];
    while (walk.nextNode()) if (walk.currentNode.data.trim()) texts.push(walk.currentNode);
    for (const text of texts) {
      const parts = document.createDocumentFragment();
      for (const part of text.data.split(/(\s+)/)) {
        if (!part.trim()) { parts.append(part); continue; }
        const word = document.createElement("span");
        word.className = "reveal-word"; word.textContent = part; parts.append(word); words.push(word);
      }
      text.replaceWith(parts);
    }
    let line = -1, top = -Infinity, place = 0;
    const tops = words.map((w) => w.offsetTop);
    words.forEach((word, i) => {
      if (tops[i] > top + 4) { line++; top = tops[i]; place = 0; }
      word.style.setProperty("--wait", Math.min(line * LINE + place++ * 18, LONGEST) + "ms");
    });
    // Afterwards the plain text comes back, so that wrapping, copying and searching work as usual.
    setTimeout(() => { for (const word of words) word.replaceWith(word.textContent); box.normalize(); }, LONGEST + 1000);
  }

  function count(box) {
    const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const node = walk.currentNode, full = node.data, found = full.match(/\d[\d,]*(\.\d+)?/);
      if (!found) continue;
      const end = Number(found[0].replaceAll(",", "")), digits = (found[1] || ".").length - 1, began = performance.now();
      const show = (n) => { const s = n.toFixed(digits); return found[0].includes(",") ? s.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : s; };
      const step = (now) => {
        const t = Math.min(1, Math.max(0, (now - began) / 1100));
        node.data = t < 1 ? full.replace(found[0], () => show(end * (1 - (1 - t) ** 4))) : full;
        if (t < 1) requestAnimationFrame(step);
      };
      return requestAnimationFrame(step);
    }
  }

  function reveal(box, atOnce) {
    if (box.classList.contains("is-in")) return;
    seen.unobserve(watched(box)); box.classList.add("is-in");
    if (atOnce) return;
    if (box.dataset.reveal === "lines") lines(box);
    if (box.hasAttribute("data-count")) count(box);
  }
  // A clipped element has no visible area, so a drawing is watched through the element around it.
  const watched = (box) => (box.dataset.reveal === "draw" ? box.ownerSVGElement || box.parentElement : box), boxes = new Map();
  const seen = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const passed = e.boundingClientRect.bottom < 0;   // passed by a jump: just show it
      if (e.isIntersecting || passed) boxes.get(e.target).forEach((box) => reveal(box, passed));
    }
  }, { rootMargin: "0px 0px -8% 0px", threshold: .05 });

  for (const parent of all("[data-stagger]")) all("[data-reveal]", parent).forEach((box, i) => box.style.setProperty("--wait", Math.min(i * 90, LONGEST) + "ms"));
  for (const box of all("[data-reveal], [data-count]")) {
    const target = watched(box);
    boxes.set(target, [...(boxes.get(target) || []), box]); seen.observe(target);
  }
  document.addEventListener("focusin", (e) => { for (let b = e.target.closest("[data-reveal]"); b; b = b.parentElement?.closest("[data-reveal]")) reveal(b, true); });
  // The last part of a page may never rise above the lower edge, so the end of the page shows everything.
  const ending = () => { if (innerHeight + scrollY >= root.scrollHeight - 4) all("[data-reveal]:not(.is-in), [data-count]:not(.is-in)").forEach((b) => reveal(b)); };

  const drifts = all("[data-drift]"), groups = all("[data-steps]").map((g) => ({ steps: all("[data-step]", g), panel: g.querySelector("[data-scenes]"), scenes: [...(g.querySelector("[data-scenes]")?.children || [])] }));
  let waiting = false;
  function move() {
    waiting = false;
    const tall = innerHeight;
    for (const box of drifts) {
      const r = box.getBoundingClientRect();
      if (r.bottom > 0 && r.top < tall) box.style.setProperty("--drift", (((r.top + r.height / 2) / tall - .5) * -9).toFixed(2) + "%");
    }
    for (const { steps, scenes, panel } of groups) {
      if (!steps.length) continue;
      // Where the panel sits above the text, as on phones, people read in the space below it.
      const p = panel?.getBoundingClientRect(), first = steps[0].getBoundingClientRect();
      const above = p && p.left < first.right && p.right > first.left, eye = above ? (Math.max(0, Math.min(p.bottom, tall)) + tall) / 2 : tall / 2;
      const far = steps.map((s) => { const r = s.getBoundingClientRect(); return Math.abs(r.top + r.height / 2 - eye); }), now = far.indexOf(Math.min(...far));
      steps.forEach((s, i) => s.classList.toggle("is-active", i === now));
      scenes.forEach((s, i) => s.classList.toggle("is-active", i === Math.min(now, scenes.length - 1)));
    }
    ending();
  }
  const ask = () => { if (!waiting) { waiting = true; requestAnimationFrame(move); } };
  addEventListener("scroll", ask, { passive: true }); addEventListener("resize", ask); move();
  calm.addEventListener("change", () => { if (calm.matches) root.classList.remove("motion"); });
})();
