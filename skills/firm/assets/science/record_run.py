#!/usr/bin/env python3
"""Run an analysis script and record how its results were made.

  record_run.py --python PY --input data.csv --output fig.png [--notebook] analysis.py [-- script args]

Writes <script>.run.json: command, exit code, package versions, and SHA-256 of the
script, inputs and outputs. --notebook also writes <script>.ipynb, one cell per "# %%".
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def notebook(src):
    cells, kind, buf = [], "code", []

    def flush():
        body = "\n".join(buf).strip("\n")
        if not body:
            return
        if kind == "markdown":
            body = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.split("\n"))
        c = {"cell_type": kind, "id": "cell-%d" % len(cells), "metadata": {}, "source": body.splitlines(True)}
        if kind == "code":
            c.update(execution_count=None, outputs=[])
        cells.append(c)
    for line in src.split("\n"):
        if line.startswith("# %%"):
            flush()
            kind, buf = ("markdown" if "[markdown]" in line else "code"), []
        else:
            buf.append(line)
    flush()
    return {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def main():
    argv, extra = sys.argv[1:], []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("script")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--input", action="append", default=[])
    p.add_argument("--output", action="append", default=[])
    p.add_argument("--notebook", action="store_true")
    a = p.parse_args(argv)
    for f in [a.script] + a.input:
        if not os.path.isfile(f):
            sys.exit("Missing file: " + f)
    before = {f: sha(f) for f in a.input}
    code_hash, started, t0 = sha(a.script), datetime.datetime.now(datetime.timezone.utc), time.time()
    cmd = [a.python, a.script] + extra
    rc = subprocess.run(cmd).returncode
    listing = subprocess.run([a.python, "-c", "import json,sys,importlib.metadata as m;print(json.dumps([sys.version.split()[0],{d.metadata['Name']:d.version for d in m.distributions()}]))"], capture_output=True, text=True)
    version, packages = json.loads(listing.stdout) if listing.returncode == 0 else (None, {})
    src = open(a.script, encoding="utf-8").read()
    imported = set(re.findall(r"(?m)^\s*(?:import|from)\s+(\w+)", src))
    for line in re.findall(r"(?m)^\s*import\s+(.+)$", src):
        imported |= {part.split()[0].split(".")[0] for part in line.split("#")[0].split(",") if part.split()}
    dist = {"sklearn": "scikit-learn", "PIL": "pillow", "yaml": "PyYAML", "cv2": "opencv-python"}
    wanted = {dist.get(m, m).lower().replace("-", "_") for m in imported}
    used = {k: v for k, v in packages.items() if k and k.lower().replace("-", "_") in wanted}
    changed = [f for f in a.input if not os.path.isfile(f) or sha(f) != before[f]]
    missing = [f for f in a.output if not os.path.isfile(f)]
    stale = [f for f in a.output if f not in missing and os.path.getmtime(f) < t0 - 2]
    rec = {"command": cmd, "exit_code": rc, "started": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "seconds": round(time.time() - t0, 2), "python": version, "packages": used,
           "script": {a.script: code_hash}, "inputs": before, "outputs": {f: sha(f) for f in a.output if f not in missing},
           "problems": ["input changed during the run: " + f for f in changed] + ["output not written: " + f for f in missing] + ["output is older than this run: " + f for f in stale]}
    base = os.path.splitext(a.script)[0]
    with open(base + ".run.json", "w") as f:
        json.dump(rec, f, indent=2)
    print("Run record: %s.run.json" % base)
    if a.notebook:
        with open(base + ".ipynb", "w") as f:
            json.dump(notebook(src), f, indent=1)
        print("Notebook (not executed): %s.ipynb" % base)
    for x in rec["problems"]:
        print("PROBLEM: " + x, file=sys.stderr)
    sys.exit(rc or (1 if rec["problems"] else 0))


if __name__ == "__main__":
    main()
