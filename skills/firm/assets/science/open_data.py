#!/usr/bin/env python3
"""Find public datasets (Zenodo, DataCite) and US federal funding (Grants.gov)."""
import argparse
import html
import re

from _http import emit, fetch_json, quote, run


def text(s, n=400):
    s = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(s or "")).split())
    return s[:n] + ("..." if len(s) > n else "")


def zenodo_row(r):
    m = r["metadata"]
    return {"id": r["id"], "title": m.get("title"), "doi": r.get("doi"), "date": m.get("publication_date"),
            "license": (m.get("license") or {}).get("id"), "access": m.get("access_right"), "description": text(m.get("description")),
            "files": [{"name": f["key"], "bytes": f["size"], "checksum": f.get("checksum"), "url": f["links"]["self"]} for f in r.get("files") or []],
            "url": "https://zenodo.org/records/%s" % r["id"]}


def zenodo(a):
    if a.query.isdigit():
        rows = [zenodo_row(fetch_json("https://zenodo.org/api/records/" + a.query))]
    else:
        d = fetch_json("https://zenodo.org/api/records", {"q": a.query, "size": min(a.limit, 25), "type": "dataset"})
        rows = [zenodo_row(r) for r in d["hits"]["hits"]]
    emit("Zenodo", rows, query=a.query)


def datacite(a):
    d = fetch_json("https://api.datacite.org/dois", {"query": a.query, "page[size]": a.limit, "resource-type-id": "dataset"})
    rows = []
    for r in d["data"]:
        at = r["attributes"]
        rows.append({"doi": r["id"], "title": (at.get("titles") or [{}])[0].get("title"), "publisher": at.get("publisher"), "year": at.get("publicationYear"),
                     "license": [x.get("rightsIdentifier") or x.get("rights") for x in at.get("rightsList") or []], "url": at.get("url")})
    emit("DataCite", rows, query=a.query)


def grants(a):
    d = fetch_json("https://api.grants.gov/v1/api/search2", body={"keyword": a.query, "rows": a.limit, "oppStatuses": a.status})["data"]
    rows = [{"number": o.get("number"), "title": html.unescape(o.get("title") or ""), "agency": o.get("agency"), "status": o.get("oppStatus"), "opens": o.get("openDate"),
             "closes": o.get("closeDate") or None, "url": "https://www.grants.gov/search-results-detail/%s" % quote(str(o.get("id")))} for o in d.get("oppHits") or []]
    emit("Grants.gov", rows, query=a.query, total=d.get("hitCount"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    for name, fn, hint in (("zenodo", zenodo, "search words, or a record number"), ("datacite", datacite, "search words"), ("grants", grants, "keywords")):
        c = s.add_parser(name)
        c.add_argument("query", help=hint)
        c.add_argument("--limit", type=int, default=10)
        if name == "grants":
            c.add_argument("--status", default="posted|forecasted", help="posted, forecasted, closed or archived, joined by |")
        c.set_defaults(fn=fn)
    a = p.parse_args()
    run(a.fn, a)


if __name__ == "__main__":
    main()
