import sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
form = db.execute("PRAGMA user_version").fetchone()[0]
if form < 1:
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, text TEXT NOT NULL)")
if form < 2:
    db.execute("ALTER TABLE orders ADD COLUMN note TEXT NOT NULL DEFAULT ''")
    db.execute("PRAGMA user_version=2")
