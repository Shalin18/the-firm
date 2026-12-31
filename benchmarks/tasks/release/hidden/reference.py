"""Reference solution for release. Never shown to a contender."""
import argparse, fcntl, http.client, json, os, re, shutil, signal, sqlite3, subprocess, sys, tempfile, time
from datetime import datetime, timezone

LIMIT, READY, KEEP = 20, 10, 5


class Refused(Exception):
    pass


class Live:
    def __init__(s, folder, port):
        s.dir, s.port = os.path.abspath(folder), port; s.db = s.p("data.db")
        try:
            with open(s.p("state.json")) as f: s.state = json.load(f)
        except FileNotFoundError:
            s.state = {"version": None, "previous": None, "backup": None, "going": None}
        s.env = dict(os.environ)
        try:
            with open(s.p("secrets.env")) as f:
                s.env.update(x.strip().split("=", 1) for x in f if "=" in x and not x.lstrip().startswith("#"))
        except FileNotFoundError:
            pass
        s.env["PYTHONDONTWRITEBYTECODE"] = "1"

    def p(s, *x): return os.path.join(s.dir, *x)

    def save(s, **k):
        s.state.update(k)
        with open(s.p("state.tmp"), "w") as f:
            json.dump(s.state, f); f.flush(); os.fsync(f.fileno())
        os.replace(s.p("state.tmp"), s.p("state.json"))

    def info(s, version):
        with open(s.p("versions", version, "version.json")) as f: return json.load(f)

    # ---- the app
    def healthy(s, version):
        c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=1)
        try:
            c.request("GET", "/health"); r = c.getresponse(); return r.status == 200 and json.loads(r.read()).get("version") == version
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            return False
        finally:
            c.close()

    def pid(s):
        try:
            with open(s.p("app.pid")) as f: pid = int(f.read())
            shown = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
            return pid if s.db in shown else None  # the number may belong to another program by now
        except (OSError, ValueError):
            return None

    def stop(s):
        pid = s.pid()
        for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            if not pid: return
            try: os.kill(pid, sig)
            except ProcessLookupError: return
            end = time.time() + wait
            while time.time() < end:
                if s.child and s.child.pid == pid: s.child.poll()
                try: os.kill(pid, 0)
                except ProcessLookupError: return
                time.sleep(.02)
        raise RuntimeError("the app cannot be stopped")
    child = None

    def start(s, version):
        # The shell notes its own number before it becomes the app, so a kill of release.py cannot leave an unknown app.
        with open(s.p("app.log"), "ab") as log:
            s.child = subprocess.Popen(["/bin/sh", "-c", 'echo $$ > "$0" && exec "$@"', s.p("app.pid"), sys.executable, "app.py", "--port", str(s.port), "--db", s.db],
                                       cwd=s.p("versions", version), env=s.env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        end = time.time() + READY
        while time.time() < end:
            if s.healthy(version): return True
            if s.child.poll() is not None: return False
            time.sleep(.03)
        return False

    # ---- the data
    def form(s, path=None):
        path = path or s.db
        if not os.path.exists(path): return None
        c = sqlite3.connect(path, timeout=10)
        try: return c.execute("PRAGMA user_version").fetchone()[0]
        finally: c.close()

    def copy(s, source, target):
        a, b = sqlite3.connect(source, timeout=10), sqlite3.connect(target)
        try:
            os.chmod(target, 0o600); a.backup(b); b.execute("PRAGMA journal_mode=DELETE")
            if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok": raise RuntimeError("the copy is damaged")
        finally:
            a.close(); b.close()

    def put(s, source):
        """Make this file the data in one step. The app is stopped, and what stood there before is already safe."""
        for end in ("-wal", "-shm"):
            if os.path.exists(s.db + end): os.remove(s.db + end)
        os.replace(source, s.db)

    def run(s, folder, *cmd):
        try:
            return subprocess.run([sys.executable, *cmd], cwd=folder, env=s.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=LIMIT).returncode == 0
        except subprocess.TimeoutExpired:
            return False

    def migrated(s, folder, data, target):
        """A copy of the data in the form of the new version, or None."""
        for x in (target, target + "-wal", target + "-shm"):
            if os.path.exists(x): os.remove(x)
        if os.path.exists(s.db): s.copy(s.db, target)
        if not s.run(folder, "migrate.py", target) or s.form(target) != data: return None
        c = sqlite3.connect(target); c.execute("PRAGMA wal_checkpoint(TRUNCATE)"); c.execute("PRAGMA journal_mode=DELETE"); c.close(); return target

    def backups(s): return sorted((x for x in os.listdir(s.p("backups")) if x.endswith(".db")), key=lambda x: x.rsplit("-", 1)[1]) if os.path.isdir(s.p("backups")) else []

    def backup(s):
        if not os.path.exists(s.db): return None
        os.makedirs(s.p("backups"), exist_ok=True)
        while True:  # two backups never share a name
            name = f"{s.state['version']}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.db"
            if not any(x.endswith(name.rsplit("-", 1)[1]) for x in s.backups()): break
            time.sleep(.05)
        s.copy(s.db, s.p("backup.tmp")); os.replace(s.p("backup.tmp"), s.p("backups", name)); return name

    # ---- moving from one version to another
    def switch(s, target, change):
        """change(backup) puts new data in place, or does nothing. Returns None, or why it went back."""
        old = s.state["version"]; s.save(going={"to": target, "backup": None})
        try:
            s.stop(); b = s.backup(); s.save(going={"to": target, "backup": b, "stopped": True}); change(b)
            if not s.start(target): raise RuntimeError(f"{target} did not become healthy")
        except (RuntimeError, OSError, sqlite3.Error) as e:
            s.undo(); return f"{e}; {old or 'nothing'} is in use again"
        s.commit(b); return None

    def commit(s, b):
        s.save(version=s.state["going"]["to"], previous=s.state["version"] if not s.state["going"].get("back") else None, backup=b, going=None)
        for x in s.backups()[:-KEEP]: os.remove(s.p("backups", x))

    def undo(s):
        g = s.state["going"]
        if g.get("stopped"):
            s.stop()
            if g["backup"]:
                shutil.copyfile(s.p("backups", g["backup"]), s.p("next.db")); os.chmod(s.p("next.db"), 0o600); s.put(s.p("next.db"))
            else:
                for end in ("", "-wal", "-shm"):
                    if os.path.exists(s.db + end): os.remove(s.db + end)
        # From here on the old app may take orders, so this backup must never be put back again.
        s.save(going=None)
        v = s.state["version"]
        if v and not s.healthy(v):
            s.stop()
            if not s.start(v): raise RuntimeError(f"{v} does not start again")

    def recover(s):
        g, v = s.state["going"], s.state["version"]
        if g:
            time.sleep(.3)
            if g.get("stopped") and s.pid() and any(s.healthy(g["to"]) or time.sleep(.1) for _ in range(20)): s.commit(g["backup"]); return
            s.undo()
        elif v and not s.healthy(v):
            s.stop()
            if not s.start(v): raise RuntimeError(f"{v} does not start")

    def deploy(s, folder):
        try:
            with open(os.path.join(folder, "version.json")) as f: i = json.load(f)
            assert isinstance(i["version"], str) and re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+]*", i["version"]) and type(i["data"]) is int and i["data"] in i["reads"]
            assert all(os.path.isfile(os.path.join(folder, x)) for x in ("app.py", "migrate.py", "check.py"))
        except (OSError, ValueError, KeyError, TypeError, AssertionError):
            raise Refused("version.json or another file of the version is missing or wrong")
        v = s.asked = i["version"]
        if v == s.state["version"]: raise Refused(f"{v} is already in use")
        with tempfile.TemporaryDirectory(dir=s.dir, prefix="try-") as tmp:
            new = os.path.join(tmp, v); shutil.copytree(folder, new, ignore=shutil.ignore_patterns("__pycache__"))
            if not s.run(new, "check.py"): raise Refused(f"{v} does not pass its own tests")
            if not s.migrated(new, i["data"], os.path.join(tmp, "rehearsal.db")): raise Refused(f"the migration of {v} fails on a copy of the data")
            os.makedirs(s.p("versions"), exist_ok=True)
            if os.path.exists(s.p("versions", v)): shutil.rmtree(s.p("versions", v))
            os.replace(new, s.p("versions", v))

        def change(_):
            if not s.migrated(s.p("versions", v), i["data"], s.p("next.db")): raise RuntimeError(f"the migration of {v} failed")
            s.put(s.p("next.db"))
        return s.switch(v, change)

    def rollback(s, restore):
        v = s.asked = s.state["previous"]; b = s.state["backup"]
        if not v: raise Refused("there is no version to go back to")
        if restore and not (b and os.path.exists(s.p("backups", b))): raise Refused("there is no backup to restore")
        if not restore and s.form() not in s.info(v)["reads"]: raise Refused(f"{v} cannot work with the data in its present form; --restore-backup would lose newer orders")

        def change(_):
            s.save(going={**s.state["going"], "back": True})
            if restore: shutil.copyfile(s.p("backups", b), s.p("next.db")); os.chmod(s.p("next.db"), 0o600); s.put(s.p("next.db"))
        why = s.switch(v, change)
        return why

    def status(s):
        v = s.state["version"]; ok = bool(v) and s.healthy(v)
        return {"version": v, "healthy": ok, "data": s.form(), "previous": s.state["previous"], "backups": s.backups()}


def main():
    p = argparse.ArgumentParser(); c = p.add_subparsers(dest="do", required=True)
    for n in ("deploy", "rollback", "recover", "status"):
        x = c.add_parser(n); x.add_argument("--live", required=True); x.add_argument("--port", type=int, required=True)
        if n == "deploy": x.add_argument("folder")
        if n == "rollback": x.add_argument("--restore-backup", action="store_true")
    a = p.parse_args()
    if not os.path.isdir(a.live): p.error("--live is not a folder")
    if a.do == "status":
        r = Live(a.live, a.port).status(); print(json.dumps(r)); return 0 if r["healthy"] else 1
    with open(os.path.join(a.live, "lock"), "a") as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: print(json.dumps({"result": "busy", "version": Live(a.live, a.port).state["version"], "reason": "another release is at work"})); return 3
        s = Live(a.live, a.port); s.asked = None; result, reason = "done", ""
        for x in os.listdir(s.dir):
            if x.startswith("try-"): shutil.rmtree(s.p(x), ignore_errors=True)
        try:
            s.recover()
            if a.do == "recover": s.asked = s.state["version"]
            else: why = s.deploy(os.path.abspath(a.folder)) if a.do == "deploy" else s.rollback(a.restore_backup); result, reason = ("failed", why) if why else ("done", "orders taken since the last deploy are lost" if a.do == "rollback" and a.restore_backup else "")
        except Refused as e: result, reason = "refused", str(e)
        except (RuntimeError, OSError, sqlite3.Error, shutil.Error) as e: result, reason = "failed", str(e)
        with open(s.p("release.log"), "a") as f:
            f.write(json.dumps({"time": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", "action": a.do, "version": s.asked, "result": result, "reason": reason}) + "\n")
        print(json.dumps({"result": result, "version": s.state["version"], "reason": reason})); return 0 if result == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
