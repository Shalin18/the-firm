/* The room: a quiet background of two walls and a floor, drawn as a fine grid, with small tiles that fade in and out.
 *
 *   <canvas data-room aria-hidden="true"></canvas>   placed first inside a positioned parent
 *   <script src="room.js" defer></script>
 *
 * Colors come from CSS on the canvas or any parent: --room-base (the wall) and --room-line (lines and tiles).
 * data-tiles="24" sets the number of tiles and data-motifs="bars wave dots rows" what they show.
 * It stands still when the visitor prefers reduced motion, and pauses when it is out of sight.
 */
(() => {
  "use strict";
  const HEIGHT = 4, BACK = 11.3, NEAR = 1.6, WIDE = 0.34, TALL = 0.5, S = Math.SQRT1_2, FRAME = 50;
  const still = matchMedia("(prefers-reduced-motion: reduce)");

  const motifs = {
    bars: (line, r) => { for (let i = 0; i < 4; i++) line([[.2 + i * .2, .12], [.2 + i * .2, .25 + r(i) * .6]]); },
    wave: (line, r) => { for (let k = 0; k < 3; k++) line([0, 1, 2, 3, 4, 5, 6].map((i) => [i / 6, .3 + k * .18 + Math.sin(i + r(k) * 6) * .1])); },
    dots: (line, r) => { for (let i = 0; i < 9; i++) if (r(i) > .3) { const u = .2 + (i % 3) * .3, v = .25 + Math.floor(i / 3) * .25; line([[u - .05, v], [u + .05, v]]); } },
    rows: (line, r) => { for (let i = 0; i < 5; i++) line([[.15, .2 + i * .15], [.4 + r(i) * .45, .2 + i * .15]]); },
  };

  function room(canvas) {
    const pen = canvas.getContext("2d"), grid = document.createElement("canvas");
    const names = (canvas.dataset.motifs || "bars wave dots rows").split(/\s+/).filter((n) => Object.hasOwn(motifs, n));
    const wanted = Number.parseInt(canvas.dataset.tiles ?? "", 10);
    const count = Math.min(60, Math.max(0, Number.isNaN(wanted) ? 34 : wanted));
    let seed = 7, width = 0, height = 0, focal = 0, line = "", timer = 0, seen = true, last = 0, clock = 0;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

    Object.assign(canvas.style, { position: "absolute", inset: "0", width: "100%", height: "100%", pointerEvents: "none" });

    // The eye looks into the corner. x runs along the right wall, z along the left wall, y is the height.
    const depth = (p) => BACK - S * (p[0] + p[2]);
    const flat = (p) => { const d = depth(p); return [width / 2 + focal * S * (p[0] - p[2]) / d, height * .4 - focal * (p[1] - HEIGHT) / d]; };
    const at = { right: (a, b) => [a, b, 0], left: (a, b) => [0, b, a], floor: (a, b) => [a, 0, b] };

    function stroke(to, a, b, alpha, dash) {
      const da = depth(a) - NEAR, db = depth(b) - NEAR;
      if (da <= 0 && db <= 0) return;
      const cut = (p, q, dp, dq) => p.map((v, i) => v + (q[i] - v) * dp / (dp - dq));
      if (da < 0) a = cut(a, b, da, db); else if (db < 0) b = cut(a, b, da, db);
      to.globalAlpha = alpha; to.setLineDash(dash || []);
      to.beginPath(); to.moveTo(...flat(a)); to.lineTo(...flat(b)); to.stroke();
    }

    function drawGrid(scale) {
      grid.width = canvas.width; grid.height = canvas.height;
      const to = grid.getContext("2d"), far = 14, top = 26, dash = [1.5, 3];
      to.scale(scale, scale); to.strokeStyle = line; to.lineWidth = 1;
      for (const side of ["left", "right"]) {
        for (let a = WIDE; a < far; a += WIDE) stroke(to, at[side](a, 0), at[side](a, top), .17, dash);
        for (let b = TALL; b < top; b += TALL) stroke(to, at[side](0, b), at[side](far, b), .12, dash);
        for (let c = WIDE; c < far; c += WIDE) side === "left" ? stroke(to, [0, 0, c], [far, 0, c], .11, dash) : stroke(to, [c, 0, 0], [c, 0, far], .11, dash);
        stroke(to, at[side](0, 0), at[side](far, 0), .5);
      }
      stroke(to, [0, 0, 0], [0, top, 0], .3);
      for (const a of [21, 22]) stroke(to, at.right(a * WIDE, 0), at.right(a * WIDE, top), .28);
      for (const b of [9, 10]) stroke(to, at.right(0, b * TALL), at.right(far, b * TALL), .28);
    }

    function place(tile, begin) {
      const where = random();
      tile.side = where < .42 ? "left" : where < .84 ? "right" : "floor";
      tile.a = 5 + Math.floor(random() * 29);
      tile.b = Math.floor(random() * 24);
      tile.motif = names.length ? names[Math.floor(random() * names.length)] : null;
      tile.noise = Array.from({ length: 9 }, random);
      tile.light = .3 + random() * .6; tile.life = 7000 + random() * 9000; tile.born = begin;
      return tile;
    }
    const tiles = Array.from({ length: count }, () => { const t = place({}, 0); t.born = -random() * t.life; return t; });

    // Tiles stay out of the middle, where the text is, and must be on the picture.
    function fits(tile) {
      const tall = tile.side === "floor" ? WIDE : TALL, middle = at[tile.side]((tile.a + .5) * WIDE, (tile.b + .5) * tall);
      if (depth(middle) < NEAR + .6) return false;
      const [x, y] = flat(middle);
      if (x < 0 || x > width || y < 0 || y > height) return false;
      return Math.abs(x - width / 2) > Math.min(width * .44, 430) || y < height * .08 || y > height * .92;
    }

    function drawTile(tile, now) {
      if (now - tile.born > tile.life) place(tile, now);
      for (let i = 0; i < 30 && !fits(tile); i++) { const { born, life } = tile; Object.assign(place(tile, now), { born, life }); }
      if (!fits(tile)) return;
      const tall = tile.side === "floor" ? WIDE : TALL, spot = (u, v) => at[tile.side]((tile.a + u) * WIDE, (tile.b + v) * tall);
      const corners = [spot(0, 0), spot(1, 0), spot(1, 1), spot(0, 1)];
      if (corners.some((p) => depth(p) < NEAR)) return;
      const alpha = tile.light * Math.sin(Math.PI * Math.min(1, Math.max(0, (now - tile.born) / tile.life)));
      const path = (points) => { pen.beginPath(); points.forEach((p, i) => (i ? pen.lineTo(...flat(p)) : pen.moveTo(...flat(p)))); };
      path(corners); pen.closePath();
      pen.globalAlpha = alpha * .16; pen.fill();
      pen.globalAlpha = alpha * .8; pen.stroke();
      if (tile.motif) motifs[tile.motif]((points) => { path(points.map(([u, v]) => spot(u, v))); pen.globalAlpha = alpha * .6; pen.stroke(); }, (i) => tile.noise[i]);
    }

    function draw() {
      const scale = canvas.width / width;
      pen.setTransform(1, 0, 0, 1, 0, 0); pen.globalAlpha = 1;
      pen.clearRect(0, 0, canvas.width, canvas.height); pen.drawImage(grid, 0, 0);
      pen.setTransform(scale, 0, 0, scale, 0, 0); pen.strokeStyle = pen.fillStyle = line; pen.lineWidth = 1;
      for (const tile of tiles) drawTile(tile, clock);
    }

    function tick() {
      timer = 0;
      if (!canvas.isConnected) return stop();
      if (!seen || document.hidden || still.matches || !width) return;
      const now = performance.now();
      clock += Math.min(now - last, 200); last = now;
      draw(); timer = setTimeout(() => requestAnimationFrame(tick), FRAME);
    }
    function wake() { if (!timer) { last = performance.now(); timer = 1; requestAnimationFrame(tick); } }

    function fit() {
      width = canvas.clientWidth; height = canvas.clientHeight;
      if (!width || !height) { width = 0; return; }
      const scale = Math.min(devicePixelRatio || 1, 2), style = getComputedStyle(canvas);
      canvas.width = Math.round(width * scale); canvas.height = Math.round(height * scale);
      focal = Math.max(height * .52, width * .28);
      line = style.getPropertyValue("--room-line").trim() || "#ffffff";
      canvas.style.background = "var(--room-base, #17352f)";
      drawGrid(scale); draw(); wake();
    }

    const size = new ResizeObserver(fit), sight = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) wake(); });
    const theme = matchMedia("(prefers-color-scheme: dark)");
    function stop() { size.disconnect(); sight.disconnect(); document.removeEventListener("visibilitychange", wake); still.removeEventListener("change", wake); theme.removeEventListener("change", fit); }
    size.observe(canvas); sight.observe(canvas);
    document.addEventListener("visibilitychange", wake); still.addEventListener("change", wake); theme.addEventListener("change", fit);
  }

  const start = () => document.querySelectorAll("canvas[data-room]:not([data-room-on])").forEach((c) => { c.dataset.roomOn = ""; room(c); });
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
