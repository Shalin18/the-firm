import os, py_compile, sys, tempfile
for name in ("app.py", "migrate.py"):
    py_compile.compile(name, cfile=os.path.join(tempfile.mkdtemp(), "x"), doraise=True)
sys.exit(0 if os.environ.get("SHOP_KEY") else "SHOP_KEY is missing")
