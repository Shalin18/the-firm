#!/usr/bin/env python3
"""Extract a PDF to text with page markers, so every quote can name its page. Needs pdftotext (poppler)."""
import argparse
import re
import shutil
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--find", help="also list the pages matching this regular expression")
    a = p.parse_args()
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext is missing. On macOS: brew install poppler. Or use the Read tool with its pages option.")
    r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", a.pdf, "-"], capture_output=True)
    if r.returncode:
        sys.exit("pdftotext failed: " + r.stderr.decode("utf-8", "replace").strip())
    pages = r.stdout.decode("utf-8", "replace").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    with open(a.out, "w", encoding="utf-8") as f:
        for i, t in enumerate(pages, 1):
            f.write("===== PDF page %d =====\n%s\n" % (i, t.rstrip()))
    print("%d pages written to %s" % (len(pages), a.out))
    thin = [i for i, t in enumerate(pages, 1) if len("".join(t.split())) < 100]
    if thin:
        print("Little or no text on pages %s. They may be scans or figures: view them with the Read tool." % ", ".join(map(str, thin)))
    if a.find:
        print("Matches on pages: %s" % (", ".join(str(i) for i, t in enumerate(pages, 1) if re.search(a.find, t, re.I)) or "none"))


if __name__ == "__main__":
    main()
