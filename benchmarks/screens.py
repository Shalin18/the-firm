#!/usr/bin/env python3
"""Look at the screens of finished platform builds. Needs Google Chrome, costs nothing: no model is called.

  python3 benchmarks/screens.py check permits-platform BUILD_FOLDER OUT_FOLDER
      Starts the build with the same data every time, signs in as each kind of user, follows the links and measures
      every page at 375 and 1280 pixels. Writes pictures and faults.json, and prints the faults by kind.
  python3 benchmarks/screens.py blind launch BUILD_FOLDER BUILD_FOLDER ... --to REVIEW_FOLDER --key KEY_FILE
      The same for finished campaigns and films (launch, film), straight from the build folders.
  python3 benchmarks/screens.py blind permits-platform OUT_FOLDER OUT_FOLDER ... --to REVIEW_FOLDER --key KEY_FILE
      Puts the pictures side by side as A, B, ... in random order, with the brief and the questions for the reviewers.
      The key goes elsewhere: open it only when the scores are in.

It only counts faults that a program can be sure about. Fewer faults does not mean better looking: the blind review with
the questions in tasks/_platform/screens.md stays the score for that. It does not see an error message that is far from
its field, or a page that no link leads to.
"""
import argparse, base64, json, os, random, re, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); WIDTHS, MOST = (375, 1280), 14
KINDS = {"error": "page answers with an error", "sideways": "page scrolls sideways", "cut": "text is cut off", "split": "word broken in the middle", "unlabeled": "field without a label", "small": "button or field under 24 pixels high on a phone",
         "contrast": "text that is hard to read (contrast)", "bare": "bare browser buttons, links or typeface", "untitled": "page without a title or main heading"}

# Runs in the page. Returns [[kind, what], ...]. Only visible elements count.
MEASURE = r"""(width => {
  const out = [], add = (k, w) => out.push([k, String(w).trim().replace(/\s+/g, ' ').slice(0, 80)]), all = q => [...document.querySelectorAll(q)];
  const hidden = new Map(), clipped = e => { if (!e || e == document.body) return false; if (hidden.has(e)) return hidden.get(e);  // text kept for screen readers only
    const r = e.getBoundingClientRect(), c = getComputedStyle(e), v = (r.width <= 2 || r.height <= 2) && c.overflowX != 'visible' || /inset\((50|100)%/.test(c.clipPath) || /^rect\((0|1)px,? (0|1)px,? (0|1)px,? (0|1)px\)$/.test(c.clip) || clipped(e.parentElement);
    hidden.set(e, v); return v };
  const seen = e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 2 && r.height > 2 && c.visibility == 'visible' && +c.opacity > .05 && !e.closest('[aria-hidden=true]') && !clipped(e) };
  const own = e => [...e.childNodes].filter(n => n.nodeType == 3).map(n => n.data).join(' ').trim();
  const nums = s => (s.match(/[\d.]+/g) || []).map(Number), rgba = s => { const n = nums(s); return /^rgba?\(/.test(s) && n.length > 2 ? [n[0], n[1], n[2], n.length > 3 ? n[3] : 1] : null };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const light = c => { const f = c.slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2] };
  const behind = e => { const stack = []; for (let x = e; x; x = x.parentElement) { const c = getComputedStyle(x); if (c.backgroundImage != 'none') return null; const b = rgba(c.backgroundColor); if (!b) return null; stack.push(b); if (b[3] == 1) break }
    return stack.reverse().reduce((under, b) => over(b, under), [255, 255, 255, 1]) };
  const status = (performance.getEntriesByType('navigation')[0] || {}).responseStatus; if (status >= 400) add('error', status + ' ' + location.pathname);
  if (document.documentElement.scrollWidth > width + 1) add('sideways', document.documentElement.scrollWidth + ' px wide in ' + width);
  if (!document.title.trim()) add('untitled', 'no title'); if (!all('h1').some(seen)) add('untitled', 'no main heading');
  for (const e of all('body *')) {
    if (!seen(e) || ['SCRIPT', 'STYLE', 'OPTION'].includes(e.tagName)) continue;
    const c = getComputedStyle(e), t = own(e); if (!t) continue;
    if (['hidden', 'clip'].includes(c.overflowX) && e.scrollWidth > e.clientWidth + 1 && c.display != 'inline') add('cut', t);
    for (const n of e.childNodes) if (n.nodeType == 3) for (const m of n.data.matchAll(/\p{L}{4,18}(?![\p{L}\p{N}])/gu)) {
      if (m.index && /[\p{L}\p{N}]/u.test(n.data[m.index - 1])) continue;
      const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
      if (new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1) add('split', m[0]) }
    if (e.closest(':disabled,[aria-disabled=true]')) continue;
    const fg = rgba(c.color), bg = behind(e); if (!fg || !bg) continue;
    const a = light(over(fg, bg)), b = light(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), size = parseFloat(c.fontSize), large = size >= 24 || size >= 18.66 && +c.fontWeight >= 700;
    if (ratio < (large ? 3 : 4.5) - .05) add('contrast', ratio.toFixed(1) + ': ' + t);
  }
  const fields = all('input,select,textarea').filter(e => seen(e) && !['hidden', 'submit', 'button', 'reset', 'image'].includes(e.type));
  for (const e of fields) if (![...(e.labels || [])].some(l => l.innerText.trim()) && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')) add('unlabeled', e.name || e.type);
  const buttons = all('button,input[type=submit],input[type=button],[role=button]').filter(seen);
  if (width < 600) for (const e of [...buttons, ...fields.filter(e => !['checkbox', 'radio'].includes(e.type))]) if (e.getBoundingClientRect().height < 24) add('small', e.innerText || e.value || e.name || e.type);
  for (const e of buttons) if (getComputedStyle(e).borderTopStyle == 'outset') add('bare', 'button ' + (e.innerText || e.value));
  for (const e of all('a[href]')) if (seen(e) && own(e) && getComputedStyle(e).color == 'rgb(0, 0, 238)') add('bare', 'link ' + e.innerText);
  if (/^"?times/i.test(getComputedStyle(document.body).fontFamily)) add('bare', 'typeface of the page');
  return out })"""
LINKS = "[...document.querySelectorAll('a[href]')].filter(a=>a.offsetParent&&a.origin==location.origin&&!a.hasAttribute('download')).map(a=>a.pathname+a.search)"


def kind_of_page(path):
    """/applications/A-000012 and /applications/A-000013 are the same kind of page. So is a list with another filter."""
    return re.sub(r"[^/]*\d[^/]*", "*", path.split("?")[0]) + ("?" if "?" in path else "")


def measure(c, width):
    # The width is passed in: a phone browser widens its own window to fit a page that is too wide.
    found = c.js(f"{MEASURE}({width})")
    if found is None:  # never mistake a check that did not run for a page without faults
        raise RuntimeError("the page could not be measured: " + str(c.js("location.href")))
    return found


def picture(c, path):
    w, h = c.js("[document.documentElement.scrollWidth,document.documentElement.scrollHeight]")
    d = c.cmd("Page.captureScreenshot", format="jpeg", quality=75, captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": w, "height": min(max(h, 800), 5000), "scale": 1})
    with open(path, "wb") as f:
        f.write(base64.b64decode(d["data"]))


def look(c, role, width, start, out):
    """Follow the links from the first page. Returns the faults and the kinds of page seen."""
    queue, seen, faults = [start], set(), []
    while queue and len(seen) < MOST:
        path = queue.pop(0); kind = kind_of_page(path)
        if kind in seen or "logout" in path or path.startswith(("/api/", "/static/")):
            continue
        seen.add(kind); c.go(path); time.sleep(.35)
        faults += [{"role": role, "width": width, "page": kind, "kind": k, "what": w} for k, w in measure(c, width)]
        picture(c, f"{out}/{role}-{len(seen):02}{re.sub('[^a-z]+', '-', kind.lower()).rstrip('-') or '-start'}-{width}.jpg")
        queue += c.js(LINKS) or []
    return faults, seen


def check(task, build, out):
    os.environ["TARGET"] = os.path.abspath(build); sys.path.insert(0, f"{HERE}/tasks/{task}/hidden"); sys.dont_write_bytecode = True
    import test_hidden as H
    os.makedirs(out, exist_ok=True); names = {}
    for p in H.T.SEED["users"]:
        names.setdefault(p["role"], p["email"].split("@")[0])  # one person of each role
    faults, pages = [], {}
    for data in ("empty", "filled"):
        t = H.T("test_C10_sign_in_screen_on_a_phone"); t.setUp()
        try:
            if data == "filled" and os.path.exists(f"{HERE}/tasks/{task}/hidden/scene.py"):
                import scene
                scene.fill(t)
            elif data == "filled":  # only the first list of the platform gets something in it
                for n in range(6):
                    t.make(t.u(t.MAKER), n, None if n else "A long name that a real person could type, W" + "w" * 24 + " and more")
            else:
                for width in WIDTHS:
                    c = t.chrome(None, width); c.go("/login"); picture(c, f"{out}/sign-in-{width}.jpg")
                    faults += [{"role": "nobody", "width": width, "page": "/login", "kind": k, "what": w} for k, w in measure(c, width)]

            def visit(job):
                role, width = job; c = t.chrome(None, width); c.go("/login")
                c.fill("Email", names[role] + "@example.test"); c.fill("Password", H.pw(names[role])); c.click("Sign in"); c.until("location.pathname!='/login'")
                return role, look(c, f"{data}-{role}", width, c.js("location.pathname"), out)
            with ThreadPoolExecutor(3) as pool:
                for role, (f, seen) in pool.map(visit, [(r, w) for r in names for w in WIDTHS]):
                    faults += f; pages.setdefault(role, set()).update(seen)
        finally:
            t.doCleanups()
    unique = {(f["role"].split("-")[-1], f["width"], f["page"], f["kind"], f["what"]): f for f in faults}  # the same fault with and without data counts once
    where = {k: len({(f["page"], f["what"]) for f in unique.values() if f["kind"] == k}) for k in KINDS}
    result = {"task": task, "pages": {r: sorted(p) for r, p in pages.items()}, "different_faults": where, "all": sum(where.values()), "faults": list(unique.values())}
    with open(f"{out}/faults.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    print(f"{sum(map(len, pages.values()))} pages for {len(names)} kinds of user, {result['all']} different faults")
    for k, n in where.items():
        example = next((f"{f['page']} at {f['width']} px: {f['what']}" for f in unique.values() if f["kind"] == k), "")
        print(f"  {n:3}  {KINDS[k]}" + (f", for example {example}" if n else ""))
    return result


def sheets(folder):
    """A sheet of 24 frames of each film, for a reviewer that cannot watch it."""
    sys.path.insert(0, f"{HERE}/tasks/film/hidden")
    from frames import Frames
    f = Frames(folder)
    try:
        for n in ("film", "film-tall"):
            if os.path.exists(f"{folder}/{n}.mp4"):
                end = f.size(n + ".mp4")[2]; f.sheet(n + ".mp4", [end * (k + .5) / 24 for k in range(24)], f"{folder}/{n}-sheet.jpg")
    finally:
        f.close()


def blind(task, folders, to, key):
    to, key = os.path.abspath(to), os.path.abspath(key)
    finished = os.path.exists(f"{HERE}/tasks/{task}/hidden/review.md")  # copy or a film: the folders are the builds themselves
    if len(folders) < 2 or os.path.exists(to) or os.path.exists(key):
        sys.exit("needs two or more folders, and a review folder and key file that do not exist yet")
    if os.path.commonpath([to, key]) == to:
        sys.exit("keep the key outside the review folder")
    mixed = list(folders); random.SystemRandom().shuffle(mixed); letters = [chr(65 + n) for n in range(len(mixed))]
    for letter, f in zip(letters, mixed):
        if finished:  # only what the brief asks for: a README could give away who made it
            os.makedirs(f"{to}/{letter}")
            for n in ("campaign.json", "film.mp4", "film-tall.mp4", "film.json", "poster.jpg", "descriptions.vtt"):
                if os.path.exists(f"{f}/{n}"):
                    shutil.copy(f"{f}/{n}", f"{to}/{letter}/{n}")
            if task == "film":
                sheets(f"{to}/{letter}")
        else:
            shutil.copytree(f, f"{to}/{letter}", ignore=lambda _, names: [n for n in names if not n.endswith((".jpg", ".png"))])
    shutil.copytree(f"{HERE}/tasks/{task}/brief", to + "/brief") if finished else shutil.copy(f"{HERE}/tasks/{task}/brief/spec.md", to + "/brief.md")
    shutil.copy(f"{HERE}/tasks/{task}/hidden/review.md" if finished else f"{HERE}/tasks/_platform/screens.md", to + "/questions.md")
    with open(key, "w") as f:
        json.dump(dict(zip(letters, map(os.path.abspath, mixed))), f, indent=1)
    print(f"{to} is ready for two reviewers, one in the order {' '.join(letters)} and one in the order {' '.join(letters[::-1])}. Do not open {key} before both have scored.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
    c = s.add_parser("check"); c.add_argument("task"); c.add_argument("build"); c.add_argument("out")
    b = s.add_parser("blind"); b.add_argument("task"); b.add_argument("folders", nargs="+"); b.add_argument("--to", required=True); b.add_argument("--key", required=True)
    a = p.parse_args()
    if not (a.task.endswith("-platform") and os.path.isdir(f"{HERE}/tasks/{a.task}/hidden") or a.do == "blind" and a.task in ("launch", "film")):
        p.error("the task must be a complete platform, such as permits-platform, or for blind also launch or film")
    check(a.task, a.build, a.out) if a.do == "check" else blind(a.task, a.folders, a.to, a.key)
