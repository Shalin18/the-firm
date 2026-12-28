#!/usr/bin/env python3
"""Look up one gene, protein, structure, compound or drug in a public life-science database."""
import argparse
import re

from _http import FetchError, NotFound, emit, fetch_json, quote, run

# UniProt's published accession format. Length alone would also match symbols such as CDKN2A.
ACCESSION = re.compile(r"^(?:[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9](?:[A-Z][A-Z0-9]{2}[0-9]){1,2})$", re.I)


def gql(url, query, variables):
    d = fetch_json(url, body={"query": query, "variables": variables})
    if d.get("errors"):
        msg = d["errors"][0].get("message", "")
        if "not found" in msg.lower():
            raise NotFound(url)
        raise FetchError("%s (%s)" % (msg, url))
    return d["data"]


def uniprot(q, a):
    term = "accession:" + q.upper() if ACCESSION.match(q) else "gene_exact:%s AND organism_id:%d" % (q, a.taxon)
    d = fetch_json("https://rest.uniprot.org/uniprotkb/search", {"query": term,
                   "size": a.limit, "format": "json", "fields": "accession,id,reviewed,protein_name,gene_names,organism_name,length,cc_function,cc_subcellular_location"})
    return [{"accession": r["primaryAccession"], "entry": r["uniProtkbId"], "reviewed": "Swiss-Prot" in r["entryType"],
             "organism": (r.get("organism") or {}).get("scientificName"), "name": ((r.get("proteinDescription") or {}).get("recommendedName") or {}).get("fullName", {}).get("value"), "length": r["sequence"]["length"],
             "function": [t["value"] for c in r.get("comments") or [] if c["commentType"] == "FUNCTION" for t in c["texts"]][:1],
             "url": "https://www.uniprot.org/uniprotkb/" + r["primaryAccession"]} for r in d["results"]]


def ensembl(q, a):
    path = "id/" + quote(q) if q.upper().startswith("ENS") else "symbol/%s/%s" % (quote(a.species), quote(q))
    try:
        d = fetch_json("https://rest.ensembl.org/lookup/" + path, {"content-type": "application/json"})
    except FetchError as e:
        if "HTTP 400" in str(e):  # Ensembl answers 400, not 404, for an unknown symbol
            raise NotFound(q)
        raise
    return [{k: d.get(k) for k in ("id", "display_name", "description", "biotype", "assembly_name", "seq_region_name", "start", "end", "strand", "canonical_transcript")}]


def pdb(q, a):
    if len(q) == 4 and q[0].isdigit():
        ids = [q.upper()]
    else:
        d = fetch_json("https://search.rcsb.org/rcsbsearch/v2/query", body={"query": {"type": "terminal", "service": "full_text", "parameters": {"value": q}},
                       "return_type": "entry", "request_options": {"paginate": {"start": 0, "rows": a.limit}}})
        ids = [r["identifier"] for r in (d or {}).get("result_set", [])]
    rows = []
    for i in ids:
        e = fetch_json("https://data.rcsb.org/rest/v1/core/entry/" + i)
        rows.append({"id": i, "title": e["struct"].get("title"), "method": [x["method"] for x in e.get("exptl") or []], "resolution_angstrom": e["rcsb_entry_info"].get("resolution_combined"),
                     "released": (e.get("rcsb_accession_info") or {}).get("initial_release_date"), "url": "https://www.rcsb.org/structure/" + i})
    return rows


def alphafold(q, a):
    return [{"model": r["modelEntityId"], "gene": r.get("gene"), "organism": r.get("organismScientificName"), "mean_plddt": r.get("globalMetricValue"),
             "fraction_plddt_very_low": r.get("fractionPlddtVeryLow"), "version": r.get("latestVersion"), "cif": r.get("cifUrl"), "pae": r.get("paeDocUrl")}
            for r in fetch_json("https://alphafold.ebi.ac.uk/api/prediction/" + quote(q))]


def reactome(q, a):
    d = fetch_json("https://reactome.org/ContentService/data/mapping/UniProt/%s/pathways" % quote(q), {"species": a.taxon})
    return [{"id": r["stId"], "name": r["displayName"], "inferred": r.get("isInferred"), "url": "https://reactome.org/content/detail/" + r["stId"]} for r in d]


def string(q, a):
    d = fetch_json("https://string-db.org/api/json/interaction_partners", {"identifiers": q, "species": a.taxon, "limit": a.limit, "caller_identity": "the-firm-science"})
    return [{"partner": r["preferredName_B"], "combined_score": r["score"], "experiments": r["escore"], "databases": r["dscore"], "text_mining": r["tscore"]} for r in d]


def opentargets(q, a):
    url = "https://api.platform.opentargets.org/api/v4/graphql"
    if q.upper().startswith("ENSG"):
        t = gql(url, "query($i:String!,$n:Int!){target(ensemblId:$i){id approvedSymbol approvedName associatedDiseases(page:{index:0,size:$n}){count rows{score disease{id name}}}}}", {"i": q, "n": a.limit})["target"]
        return [t] if t else []
    return gql(url, "query($q:String!,$n:Int!){search(queryString:$q,page:{index:0,size:$n}){hits{id entity name description}}}", {"q": q, "n": a.limit})["search"]["hits"]


def pubchem(q, a):
    props = "Title,MolecularFormula,MolecularWeight,ConnectivitySMILES,InChIKey,XLogP,TPSA"
    kind = "cid" if q.isdigit() else "name"
    d = fetch_json("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/%s/%s/property/%s/JSON" % (kind, quote(q), props))
    return [dict(r, url="https://pubchem.ncbi.nlm.nih.gov/compound/%s" % r["CID"]) for r in d["PropertyTable"]["Properties"]]


def openfda(q, a):
    d = fetch_json("https://api.fda.gov/drug/label.json", {"search": 'openfda.generic_name:"%s"' % q, "limit": a.limit})
    return [{"brand": r["openfda"].get("brand_name"), "generic": r["openfda"].get("generic_name"), "maker": r["openfda"].get("manufacturer_name"), "label_date": r.get("effective_time"),
             "indications": r.get("indications_and_usage"), "boxed_warning": r.get("boxed_warning")} for r in d["results"]]


def gwas(q, a):
    d = fetch_json("https://www.ebi.ac.uk/gwas/rest/api/v2/associations", {"rs_id" if q.lower().startswith("rs") and q[2:].isdigit() else "mapped_gene": q, "size": a.limit}, timeout=90, tries=1)  # often takes 45 s
    return [{"p_value": r.get("p_value"), "traits": [t["efo_trait"] for t in r.get("efo_traits") or []], "effect": r.get("beta") or r.get("or_per_copy_num"), "range": r.get("range"),
             "risk_frequency": r.get("risk_frequency"), "study": r.get("accession_id")} for r in (d.get("_embedded") or {}).get("associations", [])]


def gnomad(q, a):
    g = gql("https://gnomad.broadinstitute.org/api", "query($g:String!){gene(gene_symbol:$g,reference_genome:GRCh38){gene_id symbol gnomad_constraint{pLI oe_lof oe_lof_upper mis_z syn_z}}}", {"g": q})["gene"]
    return [g] if g else []


DBS = {"uniprot": (uniprot, "gene symbol or accession"), "ensembl": (ensembl, "gene symbol or Ensembl ID"), "pdb": (pdb, "PDB ID or search words"),
       "alphafold": (alphafold, "UniProt accession"), "reactome": (reactome, "UniProt accession"), "string": (string, "gene symbol"),
       "opentargets": (opentargets, "search words, or an ENSG ID for its diseases"), "pubchem": (pubchem, "compound name or CID"),
       "openfda": (openfda, "generic drug name"), "gwas": (gwas, "gene symbol or rsID"), "gnomad": (gnomad, "gene symbol, human")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="db", required=True)
    for name, (_, hint) in DBS.items():
        c = s.add_parser(name, help=hint)
        c.add_argument("query", help=hint)
        c.add_argument("--limit", type=int, default=5)
        c.add_argument("--taxon", type=int, default=9606, help="NCBI taxon ID (default 9606, human)")
        c.add_argument("--species", default="homo_sapiens", help="Ensembl species name")
    a = p.parse_args()

    def go(a):
        rows = DBS[a.db][0](a.query, a)
        if not rows:
            raise NotFound("%s: %s" % (a.db, a.query))
        emit(a.db, rows, query=a.query)
    run(go, a)


if __name__ == "__main__":
    main()
