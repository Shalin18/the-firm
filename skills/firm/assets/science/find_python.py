#!/usr/bin/env python3
"""Print a Python interpreter that has the needed packages. Never touches a global install."""
import argparse
import glob
import os
import shutil
import subprocess
import sys

VENV = os.path.expanduser("~/.venvs/the-firm-science")
DEFAULT = ["numpy", "scipy", "pandas", "matplotlib", "statsmodels"]
PIP_NAMES = {"sklearn": "scikit-learn", "PIL": "pillow", "yaml": "pyyaml", "cv2": "opencv-python"}


def has(py, mods):
    code = "import importlib.util as u,sys;sys.exit(any(u.find_spec(m) is None for m in sys.argv[1:]))"
    try:
        return subprocess.run([py, "-c", code] + mods, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modules", nargs="*", help="import names (default: %s)" % " ".join(DEFAULT))
    p.add_argument("--create", action="store_true", help="make %s and install what is missing there" % VENV)
    a = p.parse_args()
    mods = a.modules or DEFAULT
    home = os.path.expanduser("~")
    seen = []
    found = [os.path.join(os.getcwd(), ".venv/bin/python"), os.environ.get("VIRTUAL_ENV", "") + "/bin/python", VENV + "/bin/python", shutil.which("python3"), shutil.which("python"),
             "/opt/anaconda3/bin/python", home + "/anaconda3/bin/python", home + "/miniconda3/bin/python"] + sorted(glob.glob("/opt/homebrew/bin/python3.*[0-9]"))
    for py in found:
        if py and py not in seen and os.path.exists(py):
            seen.append(py)
            if has(py, mods):
                print(py)
                return
    if not a.create:
        sys.exit("No interpreter has all of: %s. Run again with --create to install them in %s." % (" ".join(mods), VENV))
    if not os.path.exists(VENV + "/bin/python"):
        subprocess.run([sys.executable, "-m", "venv", VENV], check=True, stdout=sys.stderr)
    subprocess.run([VENV + "/bin/python", "-m", "pip", "install", "-q"] + [PIP_NAMES.get(m, m) for m in mods], check=True, stdout=sys.stderr)
    print(VENV + "/bin/python")


if __name__ == "__main__":
    main()
