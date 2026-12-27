/* Scrolling effects without a library. Load scroll.css in the head and this file with defer.
 *
 *   data-reveal            the block rises and fades in when it comes into view
 *   data-reveal="lines"    a headline or short text arrives line by line, each a moment later. Never for long text
 *   data-reveal="draw"     a chart line or rule is drawn from left to right
 *   data-stagger           on a parent: its data-reveal children follow each other
 *   data-count             the first number in the text counts up to its value. The real value stays in the HTML
 *   data-drift             on a frame around one picture: the picture moves a little slower than the page
 *   data-steps             holds data-step blocks and one data-scenes panel, whose children match the steps in order
 *   data-sideways          holds one data-track of panels: scrolling down moves them sideways. Panels stack on phones
 *   data-float="0.2"       a loose picture that moves faster (above 0) or slower (below 0) than the page
 *   data-ribbon            a line of large text that slides as the page scrolls, never by itself
 *   data-slider            holds one data-slides list and buttons data-back and data-next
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
  // Sliders are controls, not decoration, so they work with reduced motion too.
  for (const box of all("[data-slider]")) {
    const list = box.querySelector("[data-slides]"), back = box.querySelector("[data-back]"), next = box.querySelector("[data-next]");
    if (!list || !back || !next) continue;
    const state = () => { back.disabled = list.scrollLeft < 4; next.disabled = list.scrollLeft > list.scrollWidth - list.clientWidth - 4; };
    const go = (way) => list.scrollBy({ left: way * (list.firstElementChild?.getBoundingClientRect().width || 300), behavior: calm.matches ? "auto" : "smooth" });
    back.onclick = () => go(-1); next.onclick = () => go(1); back.hidden = next.hidden = false;
    list.addEventListener("scroll", state, { passive: true }); new ResizeObserver(state).observe(list);
  }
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
  const floats = all("[data-float]"), wide = matchMedia("(min-width: 801px)");
  const ribbons = all("[data-ribbon]").map((box) => {
    const text = box.firstElementChild;
    for (let i = 0; text && i < 7; i++) { const copy = text.cloneNode(true); copy.setAttribute("aria-hidden", "true"); box.append(copy); }
    return box;
  });
  const sideways = all("[data-sideways]").map((box) => ({ box, track: box.querySelector("[data-track]") })).filter((s) => s.track);
  function measure() {
    for (const s of sideways) {
      s.on = wide.matches; s.box.classList.toggle("is-sideways", s.on);
      s.far = s.on ? Math.max(0, s.track.scrollWidth - root.clientWidth) : 0;
      s.box.style.height = s.on ? s.far + innerHeight + "px" : "";
      if (!s.on) s.track.style.transform = "";
    }
  }
  // A link or a key press that leads into a sideways panel brings that panel into view.
  function visit(target) {
    const s = sideways.find((s) => s.on && s.track.contains(target));
    if (!s) return false;
    const r = target.getBoundingClientRect(), left = r.left - s.track.getBoundingClientRect().left;
    scrollTo({ top: s.box.getBoundingClientRect().top + scrollY + Math.min(s.far, Math.max(0, left - (root.clientWidth - r.width) / 2)) });
    return true;
  }
  document.addEventListener("focusin", (e) => setTimeout(() => {   // after the browser's own scrolling
    const r = e.target.getBoundingClientRect();
    if (document.activeElement === e.target && (r.left < 0 || r.right > innerWidth)) visit(e.target);
  }, 30));
  document.addEventListener("click", (e) => {
    const link = e.target.closest?.('a[href^="#"]'), target = link && document.getElementById(link.hash.slice(1));
    if (target && visit(target)) { e.preventDefault(); history.pushState(null, "", link.hash); }
  });
  let waiting = false;
  function move() {
    waiting = false;
    const tall = innerHeight;
    for (const box of drifts) {
      const r = box.getBoundingClientRect();
      if (r.bottom > 0 && r.top < tall) box.style.setProperty("--drift", (((r.top + r.height / 2) / tall - .5) * -9).toFixed(2) + "%");
    }
    for (const s of sideways) if (s.on) s.track.style.transform = `translateX(${-Math.min(s.far, Math.max(0, -s.box.getBoundingClientRect().top))}px)`;
    for (const box of floats) {
      const r = box.parentElement.getBoundingClientRect();
      if (r.bottom > -200 && r.top < tall + 200) box.style.translate = `0 ${((r.top + r.height / 2 - tall / 2) * (Number(box.dataset.float) || 0) * (wide.matches ? 1 : .35)).toFixed(1)}px`;
    }
    for (const box of ribbons) {
      const r = box.getBoundingClientRect();
      if (r.bottom > 0 && r.top < tall) box.style.setProperty("--ribbon", ((r.top - tall) * .45).toFixed(1) + "px");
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
  addEventListener("scroll", ask, { passive: true }); addEventListener("resize", () => { measure(); ask(); }); addEventListener("load", () => { measure(); ask(); });
  measure(); move();
  calm.addEventListener("change", () => { if (calm.matches) location.reload(); });
})();
