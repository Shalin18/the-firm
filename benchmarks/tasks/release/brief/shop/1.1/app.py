"""The shop: POST /orders {"text": ...} takes an order, GET /orders lists them."""
import argparse, json, os, signal, sqlite3, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INFO = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "version.json")))
p = argparse.ArgumentParser(); p.add_argument("--port", type=int, required=True); p.add_argument("--db", required=True); a = p.parse_args()
if not os.environ.get("SHOP_KEY"):
    sys.exit("SHOP_KEY is missing")
db = sqlite3.connect(a.db, check_same_thread=False, isolation_level=None); lock = threading.Lock()
db.execute("PRAGMA journal_mode=WAL"); db.execute("PRAGMA synchronous=NORMAL"); db.execute("PRAGMA wal_autocheckpoint=0")
if db.execute("PRAGMA user_version").fetchone()[0] not in INFO["reads"]:
    sys.exit("this version cannot work with this data")


class Shop(BaseHTTPRequestHandler):
    def answer(self, code, value):
        body = json.dumps(value).encode(); self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.answer(200, {"version": INFO["version"]})
        with lock:
            self.answer(200, [list(x) for x in db.execute("SELECT id, text FROM orders ORDER BY id")])

    def do_POST(self):
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"]
        with lock:
            n = db.execute("INSERT INTO orders(text) VALUES (?)", (text,)).lastrowid
        self.answer(201, {"id": n})

    def log_message(self, *_):
        pass


signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
ThreadingHTTPServer(("127.0.0.1", a.port), Shop).serve_forever()
