"""Check one platform's hidden tests: python3.12 benchmarks/tasks/_platform/check.py permits-platform [--broken]

Runs the tests against the reference solution, and confirms that every numbered rule has a test and every test a rule.
With --broken, it then breaks one rule at a time in a copy of the reference and expects a test to notice."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); TASK = os.path.join(HERE, "..", sys.argv[1]); TESTS = TASK + "/hidden/test_hidden.py"


def run(target, names=(), fast=False):
    r = subprocess.run([sys.executable, "-B", TESTS, "-v", *(["-f"] if fast else []), *names], env={**os.environ, "TARGET": target}, capture_output=True, text=True)
    return re.findall(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M), r.stderr


source = open(TESTS).read() + open(HERE + "/harness.py").read(); names = re.findall(r"def (test_\w+)", source); rules = set(re.findall(r"\*\*([A-Z]\d+) ", open(TASK + "/brief/spec.md").read()))
covered = {re.sub(r"([A-Z])0*(\d+)", r"\1\2", n.split("_")[1]) for n in names}
print(len(names), "tests,", len(rules), "rules; rules without a test:", sorted(rules - covered), "; tests without a rule:", sorted(covered - rules))
groups = [names[i::4] for i in range(4)]
with ThreadPoolExecutor(4) as pool: results = list(pool.map(lambda g: run(os.path.abspath(TASK + "/hidden/reference"), ["T." + n for n in g]), groups))
for failed, log in results:
    if failed or "\nOK" not in log: print("REFERENCE FAILS", failed, log[-3000:])
if not any(f for f, _ in results): print("reference passes all", len(names))
if "--broken" in sys.argv:
    def one(item):
        name, old, new, tests = item; d = tempfile.mkdtemp(); code = open(TASK + "/hidden/reference/app.py").read(); base = open(HERE + "/refbase.py").read()
        assert (code + base).count(old) == 1, (name, (code + base).count(old))
        code = code.replace('os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_platform")', repr(d))
        open(d + "/app.py", "w").write(code.replace(old, new)); open(d + "/refbase.py", "w").write(base.replace(old, new)); failed, log = run(d, ["T." + t for t in tests], True); shutil.rmtree(d); return name, failed
    items = json.load(open(TASK + "/hidden/broken.json"))
    with ThreadPoolExecutor(4) as pool: out = list(pool.map(one, items))
    print("broken rules noticed:", sum(bool(f) for _, f in out), "of", len(out), "; missed:", [n for n, f in out if not f])
