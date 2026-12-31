#!/usr/bin/env python3
"""Check the hidden tests of a small project: python3 benchmarks/check_task.py lending [demand ...]

The reference solution must pass every test, every numbered rule needs a test, and every fault in hidden/broken.json,
put into a copy of the reference one at a time, must make the named test fail. Costs nothing: no model is called.
The complete platforms have their own version of this, tasks/_platform/check.py.
"""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from run import TASKS

HERE = os.path.dirname(os.path.abspath(__file__))


def solution(task, folder):
    """What a contender would hand in: the brief's files and the reference."""
    shutil.copytree(f"{HERE}/tasks/{task}/brief", folder, dirs_exist_ok=True); hidden = f"{HERE}/tasks/{task.removesuffix('-open')}/hidden"  # a brief without the traps has the same solution
    if os.path.isdir(hidden + "/reference"):  # finished files instead of a program
        shutil.copytree(hidden + "/reference", folder, dirs_exist_ok=True)
    else:
        shutil.copy(hidden + "/reference.py", os.path.join(folder, TASKS[task]))
    make(task, folder)


def make(task, folder):
    """What is too large to keep, such as a film, is made here from its source."""
    for kind in dict.fromkeys((task.removesuffix("-open"), task)):
        script = f"{HERE}/tasks/{kind}/hidden/make.py"
        if os.path.exists(script):
            subprocess.run([sys.executable, "-B", script, folder], check=True, timeout=400)


def run(task, ready, tests=(), fault=None):
    """Run the tests on a copy of the finished reference. With a fault, one text in one file is replaced first."""
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(ready, folder, dirs_exist_ok=True)
        if fault:
            old, new, name = fault; path = os.path.join(folder, name or TASKS[task])
            with open(path, encoding="utf-8") as f:
                text = f.read()
            if text.count(old) != 1:
                raise LookupError(f"its text appears {text.count(old)} times in {os.path.basename(path)}")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
            make(task, folder)
        r = subprocess.run([sys.executable, "-W", "ignore", "-B", f"{HERE}/tasks/{task}/hidden/test_hidden.py", *("T." + t for t in tests)], env={**os.environ, "TARGET": folder}, capture_output=True, text=True, timeout=400)
        return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M))), r.stderr


def check(task):
    with tempfile.TemporaryDirectory() as ready:
        solution(task, ready)
        return check_ready(task, ready)


def check_ready(task, ready):
    """Returns a list of problems. Empty means that the tests can be trusted."""
    def read(p):
        with open(f"{HERE}/tasks/{task}/{p}", encoding="utf-8") as f:
            return f.read()
    faults, names = json.loads(read("hidden/broken.json")), re.findall(r"def (test_\w+)", read("hidden/test_hidden.py")); problems = []
    if "class T(P.T)" in read("hidden/test_hidden.py"):  # builds on the tests of the full brief
        with open(f"{HERE}/tasks/{task.removesuffix('-open')}/hidden/test_hidden.py", encoding="utf-8") as f:
            names = sorted({*names, *re.findall(r"def (test_\w+)", f.read())} - set(re.findall(r"(test_\w+) =", read("hidden/test_hidden.py"))))
    rules = {m[0] + str(int(m[1:])) for m in re.findall(r"\*\*([A-Z]\d+) ", read("brief/spec.md"))}; tested = {m[0] + str(int(m[1:])) for n in names for m in re.findall(r"^test_([A-Z]\d+)_", n)}
    problems += [] if task.endswith("-open") else [f"rule {r} has no test" for r in sorted(rules - tested)] + [f"tests for {r}, which is not a rule" for r in sorted(tested - rules)]
    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(lambda n: run(task, ready, names[n::4]), range(4)))
    problems += [f"the reference fails {f}: {log[-1500:]}" for f, log in parts if f or "\nOK" not in log]

    def one(fault):
        name, old, new, test, *file = fault
        try:
            return None if test in run(task, ready, [test], (old, new, file[0] if file else None))[0] else f"fault {name!r} is not noticed by {test}"
        except LookupError as e:
            return f"fault {name!r}: {e}"
    with ThreadPoolExecutor(2 if task.startswith("film") else 4) as pool:  # recording films needs memory
        missed = [x for x in pool.map(one, faults) if x]
    print(f"{task}: {len(names)} tests, {len(rules)} rules, reference {'FAILS' if any(p.startswith('the reference') for p in problems) else 'passes'}, faults noticed: {len(faults) - len(missed)} of {len(faults)}", flush=True)
    return problems + missed


if __name__ == "__main__":
    bad = [f"{t}: {p}" for t in sys.argv[1:] or ["lending", "demand", "pumps", "release", "launch", "film"] for p in check(t)]
    print("\n".join(bad) or "all good"); sys.exit(bool(bad))
