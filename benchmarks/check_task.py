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


def run(task, code, tests=()):
    folder = tempfile.mkdtemp()
    try:
        with open(os.path.join(folder, TASKS[task]), "w", encoding="utf-8") as f:
            f.write(code)
        r = subprocess.run([sys.executable, "-B", f"{HERE}/tasks/{task}/hidden/test_hidden.py", *("T." + t for t in tests)], env={**os.environ, "TARGET": folder}, capture_output=True, text=True, timeout=300)
        return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M))), r.stderr
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check(task):
    """Returns a list of problems. Empty means that the tests can be trusted."""
    def read(p):
        with open(f"{HERE}/tasks/{task}/{p}", encoding="utf-8") as f:
            return f.read()
    code, faults, names = read("hidden/reference.py"), json.loads(read("hidden/broken.json")), re.findall(r"def (test_\w+)", read("hidden/test_hidden.py")); problems = []
    rules = {m[0] + str(int(m[1:])) for m in re.findall(r"\*\*([A-Z]\d+) ", read("brief/spec.md"))}; tested = {m[0] + str(int(m[1:])) for n in names for m in re.findall(r"^test_([A-Z]\d+)_", n)}
    problems += [f"rule {r} has no test" for r in sorted(rules - tested)] + [f"tests for {r}, which is not a rule" for r in sorted(tested - rules)]
    failed, log = run(task, code)
    if failed or "\nOK" not in log:
        problems.append(f"the reference fails {failed}: {log[-1500:]}")

    def one(fault):
        name, old, new, test = fault
        if code.count(old) != 1:
            return f"fault {name!r}: its text appears {code.count(old)} times in the reference"
        return None if test in run(task, code.replace(old, new), [test])[0] else f"fault {name!r} is not noticed by {test}"
    with ThreadPoolExecutor(4) as pool:
        missed = [x for x in pool.map(one, faults) if x]
    print(f"{task}: {len(names)} tests, {len(rules)} rules, reference {'passes' if not failed else 'FAILS'}, faults noticed: {len(faults) - len(missed)} of {len(faults)}", flush=True)
    return problems + missed


if __name__ == "__main__":
    bad = [f"{t}: {p}" for t in sys.argv[1:] or ["lending", "demand"] for p in check(t)]
    print("\n".join(bad) or "all good"); sys.exit(bool(bad))
