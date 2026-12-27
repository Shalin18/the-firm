#!/usr/bin/env python3
"""Run a project's own automatic checks side by side and print one line for each.

    python3 check.py [folder] [--url http://127.0.0.1:8000/] [--seconds 120]

It finds tests, linters and type checkers that the project already has, looks for secrets and basic faults in
HTML, and with --url sends many requests at once to a server on this computer. It installs nothing. The full
output of each check is kept in a file, so that only failures need reading. Exit code 1 means something failed.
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
    count = 0
    for folder, names, found in os.walk(root):
        names[:] = [n for n in names if n not in SKIP]
        for name in found:
            count += 1
            if count > 20000:
                return
            path = os.path.join(folder, name)
            if (name.endswith(TEXT) or name.startswith(".env")) and not os.path.islink(path) and os.path.getsize(path) < 1_000_000:
                yield path


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def commands(root):
    """The checks that this project is already set up for."""
    has = lambda *names: any(os.path.exists(os.path.join(root, n)) for n in names)
    local = lambda *parts: os.path.join(root, *parts)
    python = next((p for p in (local(".venv", "bin", "python"), local("venv", "bin", "python")) if os.path.exists(p)), sys.executable)
    tool = lambda name: next((p for p in (os.path.join(os.path.dirname(python), name), shutil.which(name)) if p and os.path.exists(p)), None)
    config = read(local("pyproject.toml")) if has("pyproject.toml") else ""
    out = {}
    tests = [local(d) for d in ("tests", "test") if os.path.isdir(local(d))]
    if any(re.match(r"test_.*\.py$|.*_test\.py$", n) for d in tests + [root] for n in os.listdir(d)):
        pytest = subprocess.run([python, "-c", "import pytest"], capture_output=True, cwd=root, timeout=20).returncode == 0
        out["Python tests"] = [python, "-m", "pytest", "-q", "-x", "--no-header"] if pytest else [python, "-m", "unittest", "discover"] + (["-s", tests[0]] if tests else [])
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
            return name, None, f"did not finish in {seconds} s", path
    lines = [x.strip() for x in read(path).splitlines() if x.strip()]
    return name, code == 0, (lines[-1][:160] if lines else f"exit code {code}"), path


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
    for name, found, clean in (("Secrets", secrets, "none found in the current files"), ("HTML basics", pages, f"{count} pages looked at")):
        if name == "HTML basics" and not count:
            continue
        path = os.path.join(folder, name.replace(" ", "-") + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(found) + "\n")
        out.append((name, not found, f"{len(found)}, first: {'; '.join(found[:3])}" if found else clean, path))
    return out


def load(url, folder):
    def one(_):
        began = time.time()
        try:
            with urllib.request.urlopen(url, timeout=10) as answer:
                answer.read(1_000_000)
                return answer.status, time.time() - began
        except urllib.error.HTTPError as error:
            return error.code, time.time() - began
        except (OSError, ValueError) as error:
            return type(error).__name__, time.time() - began
    lines, good = [], True
    for many in (1, 20, 60):
        with ThreadPoolExecutor(many) as pool:
            answers = list(pool.map(one, range(many)))
        bad = [a for a, _ in answers if not isinstance(a, int) or a >= 500]
        good = good and not bad
        lines.append(f"{many} at once: {many - len(bad)} answered, slowest {max(t for _, t in answers):.2f} s" + (f", failed with {sorted(set(map(str, bad)))}" if bad else ""))
    path = os.path.join(folder, "load.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return "Load", good, "; ".join(lines), path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", default=".")
    parser.add_argument("--url", help="a page of a server on this computer that only reads")
    parser.add_argument("--seconds", type=int, default=120, help="limit for each check")
    args = parser.parse_args()
    root = os.path.abspath(args.folder)
    if not os.path.isdir(root):
        sys.exit(f"Not a folder: {root}")
    if args.url:
        parts = urllib.parse.urlsplit(args.url)
        if parts.scheme not in ("http", "https") or parts.hostname not in ("localhost", "127.0.0.1", "::1"):
            sys.exit("--url must be on this computer: localhost or 127.0.0.1")
    folder = tempfile.mkdtemp(prefix="firm-check-")
    found = commands(root)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(run, name, command, root, folder, max(5, args.seconds)) for name, command in found.items()]
        results = scan(root, folder) + [job.result() for job in jobs]
    if args.url:
        results.append(load(args.url, folder))   # alone, so that the tests do not slow it down
    for name, good, note, path in results:
        print(f"{'ok  ' if good else 'FAIL' if good is False else 'TIME'} {name}: {note}" + ("" if good else f"\n     details: {path}"))
    if not any("tests" in n or n == "npm test" for n in found):
        print("note No automatic tests were found")
    sys.exit(0 if all(r[1] for r in results) else 1)


if __name__ == "__main__":
    main()
