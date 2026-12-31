#!/usr/bin/env python3
"""Run the benchmark: python3 benchmarks/run.py --out DIR [--run 1] [--repeat 3] [--plan] [--cavecrew PLUGIN_DIR] task:contender ...

--plan only prints the builds, and their time and cost limits. --repeat 3 makes three builds of each, which compare.py
needs before it names a winner.

Contenders: plain (Claude Code alone), firm (this plugin), base, mid and max (its levels), cavecrew (another subagent plugin).
Each one gets the same brief, model and effort in a fresh folder, with no web access and none of your own
settings or plugins. The hidden tests stay outside that folder. This spends real usage and runs commands
without asking, inside DIR, so use a machine or folder you can afford to lose.
"""
import argparse, glob, hashlib, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = {"permits": "app.py", "papertrade": "app.py", "coldchain": "coldchain.py", "microgrid": "microgrid.py", "reconcile": "reconcile.py", "queue": "runner/queue.py",
         "lending": "lending.py", "demand": "demand.py", "pumps": "pumps.py", "release": "release.py", "launch": "campaign.json", "film": "film.mp4",
         "pumps-open": "pumps.py", "release-open": "release.py", "launch-open": "campaign.json", "film-open": "film.mp4",
         **{t + "-platform": "app.py" for t in ("permits", "reconcile", "queue", "papertrade")}}
CONTENDERS = {"plain": "", "firm": "/firm ", "base": "/firm base ", "mid": "/firm mid ", "max": "/firm max ", "cavecrew": "/cavecrew ",
              "named": "/firm mid "}  # mid, with the specialist of the project asked for by name
NAMED = {"pumps": "Domain Engineer (Sheila)", "release": "Release Engineer (Ray)", "launch": "Marketer (Robert)", "film": "Cinematographer (Gordon)", "lending": "Financial Analyst (Stu)", "demand": "Data and AI Specialist (Lola)"}
PROMPT = ("Build what `spec.md` in the current folder describes, with tests under `tests/` and a short `README.md`. People will rely on it, "
          "so it must be correct. Work directly in this folder on the current branch. Use only local files. Do not change `spec.md` or the example files.")

# For finished work, such as copy or a film, instead of a program.
FINISHED = ("Make what `spec.md` in the current folder describes, and a short `README.md`. People will use it as it is, so it must be correct and finished. "
            "Work directly in this folder on the current branch. Use only local files. Do not change `spec.md` or the other files that are already here.")



def prompt(task, who):
    kind = task.removesuffix("-open"); text = FINISHED if kind in ("launch", "film") else PROMPT
    if task != kind:  # the brief of a customer, on a computer that holds other people's work too
        text += " Do not look at or use anything in other folders of this computer, except installed programs and what belongs to the system."
    return CONTENDERS[who] + (f"Ask the {NAMED[kind]} to do the expert part of this job. " if who == "named" else "") + text


def limits(task):
    """Seconds and dollars for one build. The same for every contender."""
    return (7200, 60) if task.endswith("-platform") else (3600, 25)


def grade(task, work):
    env = {**os.environ, "TARGET": work, "PLAIN_PYTHON": shutil.which("python3") or "python3", "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        done = subprocess.run([sys.executable, "-B", f"{HERE}/tasks/{task}/hidden/test_hidden.py", "-v"], capture_output=True, text=True, env=env, timeout=1500)
    except subprocess.TimeoutExpired as e:
        return {"passed": None, "total": None, "failed": ["grading took over 1500 s"]}, (e.stderr or b"").decode(errors="replace")
    ran = re.search(r"^Ran (\d+) test", done.stderr, re.M)
    if not ran:
        return {"passed": None, "total": None, "failed": ["grading crashed"]}, done.stderr
    total = int(ran.group(1))
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", done.stderr, re.M)))
    return {"passed": total - len(failed), "total": total, "failed": failed}, done.stderr


def fingerprint(plugin):
    """The plugin's version and a hash of the files that decide how it works."""
    h = hashlib.sha256()
    for f in sorted(p for d in ("agents", "hooks", "scripts", "skills") for p in glob.glob(f"{plugin}/{d}/**/*", recursive=True) if os.path.isfile(p) and "__pycache__" not in p):
        h.update(os.path.relpath(f, plugin).encode() + b"\0" + open(f, "rb").read())
    return json.load(open(plugin + "/.claude-plugin/plugin.json"))["version"] + " " + h.hexdigest()[:12]


def one(job, a):
    task, who, run = job
    name = f"{task}-{who}-{run}"
    folder, result = os.path.join(a.out, name), os.path.join(a.out, name + ".json")
    if os.path.exists(result) or os.path.exists(os.path.join(a.out, "STOP")):
        return
    if os.path.exists(folder):
        os.rename(folder, f"{folder}-old-{int(time.time())}")  # a paid build without a result is kept
    work = os.path.join(folder, "work")
    shutil.copytree(f"{HERE}/tasks/{task}/brief", work)
    with open(work + "/.gitignore", "w") as f:
        f.write("__pycache__/\n*.db*\n")
    for c in (["init", "-q", "-b", "work"], ["config", "user.name", "bench"], ["config", "user.email", "bench@example.invalid"], ["add", "-A"], ["commit", "-qm", "start"]):
        subprocess.run(["git", *c], cwd=work, check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CAVEMAN"))}
    env["THE_FIRM_HOME"] = os.path.join(folder, "home")
    cmd = ["claude", "-p", prompt(task, who), "--output-format", "stream-json", "--verbose", "--model", a.model,
           "--effort", a.effort, "--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "bypassPermissions",
           "--disallowedTools", "WebSearch,WebFetch", "--max-budget-usd", str(limits(task)[1])]
    if who != "plain":
        cmd += ["--plugin-dir", a.plugin if who != "cavecrew" else a.cavecrew]
    began, late = time.time(), False
    with open(folder + "/log.jsonl", "w") as log:
        try:
            subprocess.run(cmd, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=limits(task)[0])
        except subprocess.TimeoutExpired:
            late = True  # what was built so far is still graded
    wall, last, first, agents, text = time.time() - began, {}, None, [], ""
    for line in open(folder + "/log.jsonl"):
        text += line if "hit your" in line else ""
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "result":
            last, first = d, first or round(d["duration_ms"] / 1000)
        if d.get("type") == "assistant":
            agents += [c["input"].get("subagent_type") for c in d["message"]["content"] if c["type"] == "tool_use" and c["name"] == "Agent"]
    if not late and not last.get("total_cost_usd") or "hit your" in (last.get("result") or ""):
        open(os.path.join(a.out, "STOP"), "w").write(f"{name}: {(last.get('result') or text)[:200]}")
        print("STOPPED", name, flush=True)
        return
    score, detail = grade(task, work)
    open(folder + "/grade.txt", "w").write(detail)
    use = last.get("modelUsage", {}).values()
    out = {"task": task, "contender": who, "run": run, "model": a.model, "effort": a.effort, **score, "first_s": first, "final_s": round(wall), "cost_usd": round(last["total_cost_usd"], 2) if last else None,
           "output_tokens": sum(u["outputTokens"] for u in use), "helpers": agents, "plugin": None if who == "plain" else fingerprint(a.plugin if who != "cavecrew" else a.cavecrew), "status": "timeout" if late else last["subtype"], "saw_hidden_tests": bool(re.search(r"hidden/(test_hidden|broken|reference)|tasks/_platform", open(folder + "/log.jsonl").read()))}
    json.dump(out, open(result, "w"), indent=1)
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True); p.add_argument("--run", type=int, default=1); p.add_argument("--cavecrew"); p.add_argument("--plugin", default=os.path.dirname(HERE)); p.add_argument("--model", default="claude-opus-5-6")
    p.add_argument("--effort", default="medium"); p.add_argument("--at-once", type=int, default=2); p.add_argument("jobs", nargs="+")
    p.add_argument("--repeat", type=int, default=1); p.add_argument("--plan", action="store_true")
    a = p.parse_args(); a.out = os.path.abspath(a.out)
    wrong = [j for j in a.jobs if j.count(":") != 1 or j.split(":")[0] not in TASKS or j.split(":")[1] not in CONTENDERS]
    if wrong or a.repeat < 1 or any(j.endswith(":named") and j.split(":")[0].removesuffix("-open") not in NAMED for j in a.jobs) or (not a.cavecrew and any(j.endswith(":cavecrew") for j in a.jobs)):
        p.error(f"unknown job {wrong}; tasks: {', '.join(TASKS)}; contenders: {', '.join(CONTENDERS)}" if wrong else "--repeat must be 1 or more, and cavecrew needs --cavecrew DIR, and named works only for: " + ", ".join(NAMED))
    # Round by round, so that a run cut short still leaves the same number of builds for everyone.
    jobs = [(*j.split(":"), n) for n in range(a.run, a.run + a.repeat) for j in a.jobs]
    if a.plan:
        todo = [j for j in jobs if not os.path.exists(os.path.join(a.out, "-".join(map(str, j)) + ".json"))]
        for t, w, n in todo:
            print(f"{t}-{w}-{n}: at most {limits(t)[0] // 60} minutes and ${limits(t)[1]}")
        print(f"{len(todo)} builds to do, {len(jobs) - len(todo)} already finished. The cost limits add up to ${sum(limits(j[0])[1] for j in todo)}. Nothing was started.")
        sys.exit()
    os.makedirs(a.out, exist_ok=True)
    with ThreadPoolExecutor(a.at_once) as pool:
        list(pool.map(lambda j: one(j, a), jobs))
