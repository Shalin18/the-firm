#!/usr/bin/env python3
"""Run a project's own automatic checks side by side and print one line for each.

    python3 check.py [folder] [--url http://127.0.0.1:8000/] [--seconds 120]

It finds tests, linters and type checkers that the project already has, looks for secrets and basic faults in
HTML, and with --url sends many requests at once to a server on this computer. It installs nothing. The full
output of each check is kept in a file, so that only failures need reading. LOOK means that a person must judge
it. Exit code 1 means that something failed, ran out of time or needs a look.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

SKIP = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next", "vendor", "target", "coverage", ".tox", ".mypy_cache", ".pytest_cache"}
SECRETS = re.compile(r"""AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH |)PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9_-]{32,}|xox[abprs]-[A-Za-z0-9-]{20,}"""
                     r"""|(?i:(?:password|secret|api_?key|token)["']?\s*[:=]\s*["'](?!(?:test|example|changeme|your|dummy|fake|xxx))[A-Za-z0-9+/_=-]{20,}["'])""")
TEXT = (".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yml", ".yaml", ".toml", ".ini", ".env", ".sh", ".html", ".md", ".txt", ".cfg", ".go", ".rb", ".java", ".php", ".rs", ".sql")


def files(root):
    """Text files that would be shared: in a git project, not the ignored ones, such as a private .env."""
    fits = lambda path: (path.endswith(TEXT) or os.path.basename(path).startswith(".env")) and os.path.isfile(path) and not os.path.islink(path) and os.path.getsize(path) < 1_000_000
    try:
        git = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root, capture_output=True, timeout=20)
        if git.returncode == 0:
            for name in sorted(set(os.fsdecode(git.stdout).split("\0")) - {""})[:20000]:
                if not {"node_modules", ".venv", "venv"} & set(name.split("/")) and fits(os.path.join(root, name)):
                    yield os.path.join(root, name)
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    count = 0
    for folder, names, found in os.walk(root):
        names[:] = [n for n in names if n not in SKIP]
        for name in found:
            count += 1
            if count > 20000:
                return
            path = os.path.join(folder, name)
            if fits(path):
                yield path


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def test_folders(root):
    """Where Python tests start, at any depth. A package is started from the folder that holds it."""
    found, any_name = set(), False
    for folder, names, inside in os.walk(root):
        names[:] = [n for n in names if n not in SKIP and not n.startswith(".")]
        any_name = any_name or any(re.match(r"test_.*\.py$|.*_test\.py$", n) for n in inside)
        if any(re.match(r"test.*\.py$", n) for n in inside) and any(re.match(r"test_.*\.py$|.*_test\.py$|tests?\.py$", n) for n in inside):
            while folder != root and os.path.exists(os.path.join(folder, "__init__.py")):
                folder = os.path.dirname(folder)
            found.add(folder)
    return sorted(found), any_name


def commands(root):
    """The checks that this project is already set up for."""
    has = lambda *names: any(os.path.exists(os.path.join(root, n)) for n in names)
    local = lambda *parts: os.path.join(root, *parts)
    python = next((p for p in (local(".venv", "bin", "python"), local("venv", "bin", "python")) if os.path.exists(p)), sys.executable)
    tool = lambda name: next((p for p in (os.path.join(os.path.dirname(python), name), shutil.which(name)) if p and os.path.exists(p)), None)
    config = read(local("pyproject.toml")) if has("pyproject.toml") else ""
    out = {}
    tests, any_name = test_folders(root)
    if tests or any_name:
        pytest = subprocess.run([python, "-c", "import pytest"], capture_output=True, cwd=root, timeout=20).returncode == 0
        if pytest:
            out["Python tests"] = [python, "-m", "pytest", "-q", "--no-header"]
        else:
            for folder in tests or [root]:
                name = os.path.relpath(folder, root)
                out["Python tests" + ("" if len(tests) < 2 else f" in {name}")] = [python, "-m", "unittest", "discover", "-s", folder]
    if tool("ruff") and (has("ruff.toml", ".ruff.toml") or "[tool.ruff" in config):
        out["ruff"] = [tool("ruff"), "check", "."]
    if tool("mypy") and (has("mypy.ini") or "[tool.mypy" in config):
        out["mypy"] = [tool("mypy"), "."]
    if has("package.json"):
        try:
            scripts = json.loads(read(local("package.json"))).get("scripts") or {}
        except (ValueError, AttributeError):
            scripts = {}
        if shutil.which("npm") and has("node_modules"):
            for name in ("test", "lint", "typecheck"):
                if name in scripts and "no test specified" not in str(scripts[name]):
                    out[f"npm {name}"] = ["npm", "run", "-s", name]
            if has("tsconfig.json") and "typecheck" not in scripts and os.path.exists(local("node_modules", ".bin", "tsc")):
                out["TypeScript"] = [local("node_modules", ".bin", "tsc"), "--noEmit"]
    if has("go.mod") and shutil.which("go"):
        out["Go tests"] = ["go", "test", "./..."]
    if has("Cargo.toml") and shutil.which("cargo"):
        out["Rust tests"] = ["cargo", "test", "-q"]
    return out


def run(name, command, root, folder, seconds):
    path = os.path.join(folder, re.sub(r"\W+", "-", name) + ".txt")
    with open(path, "w", encoding="utf-8") as log:
        child = subprocess.Popen(command, cwd=root, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env={**os.environ, "CI": "1"})
        try:
            code = child.wait(seconds)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            return name, "TIME", f"did not finish in {seconds} s", path
    lines = [x.strip() for x in read(path).splitlines() if x.strip()]
    if "tests" in name and re.search(r"^(Ran 0 tests|no tests ran)", read(path), re.M):
        return name, "FAIL", "no tests ran", path
    return name, "ok" if code == 0 else "FAIL", (lines[-1][:160] if lines else f"exit code {code}"), path


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.problems, self.labels, self.fields, self.inside, self.title, self.lang = [], set(), [], 0, False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and a.get("lang"):
            self.lang = True
        elif tag == "title":
            self.title = True
        elif tag == "label":
            self.inside += 1
            self.labels.add(a.get("for"))
        elif tag == "img" and "alt" not in a:
            self.problems.append((self.getpos()[0], "picture without alt text"))
        elif tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit", "button", "reset", "image"):
            if not self.inside and not a.get("aria-label") and not a.get("aria-labelledby"):
                self.fields.append((self.getpos()[0], a.get("id")))
        if tag == "meta" and re.search(r"user-scalable\s*=\s*no|maximum-scale\s*=\s*1\b", a.get("content") or ""):
            self.problems.append((self.getpos()[0], "zooming is blocked on phones"))

    def handle_endtag(self, tag):
        if tag == "label" and self.inside:
            self.inside -= 1


def scan(root, folder):
    secrets, pages, count = [], [], 0
    for path in files(root):
        text, name = read(path), os.path.relpath(path, root)
        for number, line in enumerate(text.splitlines(), 1):
            if len(line) < 5000 and SECRETS.search(line):
                secrets.append(f"{name}:{number}")   # never the secret itself
        if path.endswith(".html") and re.search(r"<html\b", text, re.I) and not re.search(r"\{%|\{\{|<%", text):
            count += 1
            page = Page()
            page.feed(text)
            page.problems += [(line, "field without a label") for line, field in page.fields if not field or field not in page.labels]
            page.problems += [(1, what) for what, ok in (("no lang on <html>", page.lang), ("no <title>", page.title)) if not ok]
            pages += [f"{name}:{line} {what}" for line, what in sorted(page.problems)]
    out = []
    for name, found, clean in (("Secrets", secrets, "none found in the current files that git does not ignore"), ("HTML basics", pages, f"{count} pages looked at")):
        if name == "HTML basics" and not count:
            continue
        path = os.path.join(folder, name.replace(" ", "-") + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(found) + "\n")
        out.append((name, "FAIL" if found else "ok", f"{len(found)}, first: {'; '.join(found[:3])}" if found else clean, path))
    return out


def is_local(url):
    try:
        parts = urllib.parse.urlsplit(url)
        return parts.scheme in ("http", "https") and parts.hostname in ("localhost", "127.0.0.1", "::1")
    except ValueError:
        return False


class StayLocal(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_local(newurl):
            raise urllib.error.HTTPError(req.full_url, code, "leads to another computer", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def load(url, folder):
    opener, ends = urllib.request.build_opener(urllib.request.ProxyHandler({}), StayLocal), set()

    def one(_):
        began = time.time()
        try:
            with opener.open(url, timeout=10) as answer:
                answer.read(1_000_000)
                ends.add(answer.geturl())
                return answer.status, time.time() - began
        except urllib.error.HTTPError as error:
            return error.code, time.time() - began
        except (OSError, ValueError) as error:
            return type(error).__name__, time.time() - began
    first = one(0)[0]
    if not isinstance(first, int) or not 200 <= first < 300:
        return "Load", "FAIL", f"not measured, because one request got {first} instead of the page", "none"
    lines, state = [], "ok"
    if ends - {url}:
        lines.append(f"measured {sorted(ends)[0][:120]}, where the address leads")
    for many in (1, 20, 60):
        with ThreadPoolExecutor(many) as pool:
            answers = list(pool.map(one, range(many)))
        bad = [a for a, _ in answers if not isinstance(a, int) or a >= 500]
        refused = [a for a, _ in answers if isinstance(a, int) and 300 <= a < 500]
        state = "FAIL" if bad or state == "FAIL" else "LOOK" if refused else state
        lines.append(f"{many} at once: {many - len(bad) - len(refused)} answered, slowest {max(t for _, t in answers):.2f} s"
                     + (f", {len(refused)} refused with {sorted(set(refused))}" if refused else "") + (f", {len(bad)} failed with {sorted(set(map(str, bad)))}" if bad else ""))
    path = os.path.join(folder, "load.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return "Load", state, "; ".join(lines), path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", default=".")
    parser.add_argument("--url", help="a page of a server on this computer that only reads")
    parser.add_argument("--seconds", type=int, default=120, help="limit for each check")
    args = parser.parse_args()
    root = os.path.abspath(args.folder)
    if not os.path.isdir(root):
        sys.exit(f"Not a folder: {root}")
    if args.url and not is_local(args.url):
        sys.exit("--url must be on this computer: localhost or 127.0.0.1")
    folder = tempfile.mkdtemp(prefix="firm-check-")
    found = commands(root)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(run, name, command, root, folder, max(5, args.seconds)) for name, command in found.items()]
        results = scan(root, folder) + [job.result() for job in jobs]
    if args.url:
        results.append(load(args.url, folder))   # alone, so that the tests do not slow it down
    for name, state, note, path in results:
        print(f"{state:4} {name}: {note}" + ("" if state == "ok" else f"\n     details: {path}"))
    if not any("tests" in n or n == "npm test" for n in found):
        print("note No automatic tests were found")
    sys.exit(0 if all(r[1] == "ok" for r in results) else 1)


if __name__ == "__main__":
    main()
