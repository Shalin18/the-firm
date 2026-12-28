#!/usr/bin/env python3
"""Search papers and check citations against Crossref, DataCite, doi.org, arXiv and Europe PMC."""
import argparse
import difflib
import html
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from _http import FetchError, NotFound, emit, fetch, fetch_json, quote, run

# Old Wiley "SICI" DOIs contain < and >, which otherwise end a DOI in running text.
DOI_RE = re.compile(r"10\.\d{4,9}/(?:\(SICI\)[^\s\"]+|[^\s\"<>{}]+)", re.I)


def unescape(s):
    return re.sub(r"\\([_&%#$<>])", r"\1", html.unescape(s))


def trim(d):
    """Drop punctuation and markup that follows a DOI in running text."""
    while d:
        if d[-1] in ".,;:'`*|\\\u2019\u201d" or (d[-1] == ")" and d.count(")") > d.count("(")) or (d[-1] == "]" and d.count("]") > d.count("[")):
            d = d[:-1]
        else:
            break
    return d


def dois_in(text):
    """Every DOI in running text, once each."""
    found = {}
    for m in DOI_RE.finditer(unescape(text).replace("](", " ")):
        d = trim(m.group(0))
        found.setdefault(d.lower(), d)
    return list(found.values())


def clean_doi(s):
    """One DOI given on its own, as in a .bib field. Kept whole apart from its prefix."""
    s = urllib.parse.unquote(unescape(s)).strip().strip("{}")
    s = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", s, flags=re.I)
    if re.match(r"10\.\d{4,9}/\S+$", s):
        return trim(s)
    found = dois_in(s)
    return found[0] if found else None


def norm(t):
    t = re.sub(r"<[^>]+>", "", html.unescape(t or ""))
    return " ".join(re.sub(r"[^\w]+", " ", t.lower()).split())


def year_of(item):
    parts = (item.get("issued") or {}).get("date-parts") or [[None]]
    return parts[0][0] if parts[0] else None


def names(people):
    out = [p.get("family") or p.get("name") or "" for p in people or []]
    return out[:5] + (["et al."] if len(out) > 5 else [])


def crossref_row(m):
    # Crossref lists retractions and corrections of a work under "updated-by".
    notices = sorted({u.get("type", "") for u in m.get("updated-by") or []})
    return {"doi": m.get("DOI"), "title": (m.get("title") or [""])[0], "authors": names(m.get("author")),
            "year": year_of(m), "venue": (m.get("container-title") or [""])[0], "type": m.get("type"),
            "cited_by": m.get("is-referenced-by-count"), "notices": notices, "url": "https://doi.org/%s" % m.get("DOI")}


def search(a):
    if a.source == "crossref":
        p = {"query.bibliographic": a.query, "rows": a.limit}
        if a.since:
            p["filter"] = "from-pub-date:%d" % a.since
        rows = [crossref_row(m) for m in fetch_json("https://api.crossref.org/works", p)["message"]["items"]]
    elif a.source == "arxiv":
        q = a.query if re.search(r"\b(all|ti|au|abs|cat):", a.query) else " AND ".join("all:" + w for w in a.query.split())
        if a.since:
            q = "(%s) AND submittedDate:[%d01010000 TO 299912312359]" % (q, a.since)
        root = ET.fromstring(fetch("https://export.arxiv.org/api/query", {"search_query": q, "max_results": a.limit, "sortBy": "relevance"}))
        n = "{http://www.w3.org/2005/Atom}"
        rows = [{"title": " ".join(e.findtext(n + "title", "").split()), "authors": names([{"name": x.findtext(n + "name")} for x in e.findall(n + "author")]),
                 "year": int(e.findtext(n + "published", "0")[:4]), "abstract": " ".join(e.findtext(n + "summary", "").split()),
                 "url": e.findtext(n + "id"), "type": "preprint"} for e in root.findall(n + "entry")]
    else:
        q = a.query + (" AND FIRST_PDATE:[%d-01-01 TO 2999-12-31]" % a.since if a.since else "")
        d = fetch_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search", {"query": q, "format": "json", "pageSize": a.limit, "resultType": "core"})
        rows = [{"doi": r.get("doi"), "pmid": r.get("pmid"), "title": r.get("title"), "authors": r.get("authorString"), "year": r.get("pubYear"),
                 "abstract": r.get("abstractText"), "cited_by": r.get("citedByCount"), "open_access": r.get("isOpenAccess"),
                 "url": "https://europepmc.org/article/%s/%s" % (r.get("source"), r.get("id"))} for r in d["resultList"]["result"]]
    emit(a.source, rows, query=a.query)


def lookup_doi(doi):
    try:
        return crossref_row(fetch_json("https://api.crossref.org/works/" + quote(doi))["message"])
    except NotFound:
        pass
    try:
        at = fetch_json("https://api.datacite.org/dois/" + quote(doi))["data"]["attributes"]
        return {"doi": doi, "title": (at.get("titles") or [{}])[0].get("title", ""), "authors": names([{"family": c.get("familyName"), "name": c.get("name")} for c in at.get("creators") or []]),
                "year": at.get("publicationYear"), "venue": at.get("publisher"), "type": (at.get("types") or {}).get("resourceTypeGeneral"), "notices": [], "url": "https://doi.org/" + doi}
    except NotFound:
        pass
    # Registered with another agency: it exists, but there is no metadata to compare.
    fetch_json("https://doi.org/api/handles/" + quote(doi))
    return {"doi": doi, "title": None, "notices": [], "url": "https://doi.org/" + doi}


def check_one(ref):
    out = {"cited": ref}
    try:
        rec = lookup_doi(ref["doi"])
    except NotFound:
        return dict(out, status="NOT_FOUND", detail="No registry knows this DOI. Treat the citation as wrong until shown otherwise.")
    except FetchError as e:
        return dict(out, status="COULD_NOT_CHECK", detail=str(e))
    out["record"] = rec
    issues = []
    if ref.get("title"):
        if rec["title"] is None:
            issues.append("registry gives no title to compare")
        else:
            a, b = norm(ref["title"]), norm(rec["title"])
            same = difflib.SequenceMatcher(None, a, b).ratio() >= 0.85 or (len(a) > 20 and b.startswith(a)) or (len(b) > 20 and a.startswith(b))
            if not same:
                issues.append("title differs")
    if ref.get("year") and rec.get("year") and abs(int(ref["year"]) - int(rec["year"])) > 1:
        issues.append("year differs")
    if any("retract" in n or "withdraw" in n for n in rec["notices"]):
        return dict(out, status="RETRACTED", detail="; ".join(rec["notices"] + issues))
    if issues:
        return dict(out, status="MISMATCH", detail="; ".join(issues))
    return dict(out, status="OK" if ref.get("title") and rec["title"] else "EXISTS", detail="" if ref.get("title") else "DOI exists. No cited title was given, so check that this is the intended paper.")


def bib_field(entry, name):
    m = re.search(r"\b%s\s*=\s*" % name, entry, re.I)
    if not m:
        return None
    rest = entry[m.end():]
    if rest[:1] == "{":
        depth = 0
        for i, c in enumerate(rest):
            depth += (c == "{") - (c == "}")
            if depth == 0:
                return re.sub(r"[{}]", "", rest[1:i]).strip()
    m = re.match(r'"([^"]*)"|(\w+)', rest)
    return re.sub(r"[{}]", "", m.group(1) or m.group(2) or "").strip() if m else None


def read_refs(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    refs, missing = [], []
    if path.lower().endswith(".bib"):
        for entry in re.split(r"(?m)^\s*(?=@)", text):
            if not entry.startswith("@") or re.match(r"@(comment|string|preamble)", entry, re.I):
                continue
            year = re.search(r"\d{4}", bib_field(entry, "year") or bib_field(entry, "date") or "")
            title, doi = bib_field(entry, "title"), clean_doi(bib_field(entry, "doi") or "")
            if doi:
                refs.append({"doi": doi, "title": title, "year": year.group(0) if year else None})
            else:
                missing.append({"cited": {"title": title}, "status": "NO_DOI", "detail": "Search for it by title."})
    else:
        refs = [{"doi": d} for d in dois_in(text)]
    return refs, missing


def check(a):
    refs, missing = ([], [])
    if a.file:
        refs, missing = read_refs(a.file)
    for d in a.doi or []:
        c = clean_doi(d)
        if c:
            refs.append({"doi": c, "title": a.title, "year": a.year})
        else:
            missing.append({"cited": {"doi": d}, "status": "NOT_A_DOI", "detail": "This text is not shaped like a DOI."})
    if not refs and not missing:
        sys.exit("No citations with a DOI were found.")
    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(check_one, refs)) + missing
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    emit("Crossref, DataCite, doi.org", rows, summary=counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("search")
    q.add_argument("query")
    q.add_argument("--source", choices=["crossref", "arxiv", "europepmc"], default="crossref")
    q.add_argument("--limit", type=int, default=10)
    q.add_argument("--since", type=int, help="earliest publication year")
    q.set_defaults(fn=search)
    c = s.add_parser("check", help="check that cited DOIs exist and match")
    c.add_argument("doi", nargs="*")
    c.add_argument("--file", help=".bib file, or any text file containing DOIs")
    c.add_argument("--title", help="title as cited, for a single DOI")
    c.add_argument("--year", type=int)
    c.set_defaults(fn=check)
    a = p.parse_args()
    if a.cmd == "check" and a.title and len(a.doi) != 1:
        p.error("--title needs exactly one DOI")
    run(a.fn, a)


if __name__ == "__main__":
    main()
