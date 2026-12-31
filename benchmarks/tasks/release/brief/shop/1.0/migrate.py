import sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
if db.execute("PRAGMA user_version").fetchone()[0] < 1:
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, text TEXT NOT NULL)")
    db.execute("PRAGMA user_version=1")
