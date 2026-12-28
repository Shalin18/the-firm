"""Call every service once, in parallel. Exit 1 if any answer is not as expected."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "firm", "assets", "science")
CASES = [  # arguments, expected exit code, text expected in the output
    ("papers.py search turbulence", 0, '"doi"'), ("papers.py search turbulence --source arxiv --since 2022", 0, "arxiv.org"),
    ("papers.py search BRCA1 --source europepmc --since 2022 --limit 2", 0, "abstract"),
    ("papers.py check 10.1038/s41586-021-03819-2 --title Highly_accurate_protein_structure_prediction_with_AlphaFold", 0, '"OK": 1'),
    ("papers.py check 10.9999/invented.2024.123", 0, '"NOT_FOUND": 1'), ("papers.py check 10.1016/S0140-6736(97)11096-0", 0, '"RETRACTED": 1'),
    ("papers.py check 10.5281/zenodo.3242074", 0, '"EXISTS": 1'),
    ("open_data.py zenodo wind_tunnel --limit 3", 0, "checksum"), ("open_data.py datacite combustion --limit 3", 0, '"doi"'), ("open_data.py grants combustion --limit 3", 0, "grants.gov"),
    ("bio.py uniprot TP53", 0, "P04637"), ("bio.py uniprot P04637", 0, "P04637"), ("bio.py uniprot CDKN2A", 0, "P42771"), ("bio.py uniprot P02340", 0, "Mus musculus"), ("bio.py ensembl TP53", 0, "ENSG00000141510"), ("bio.py ensembl NOTAGENE1", 3, ""),
    ("bio.py pdb 4HHB", 0, "4HHB"), ("bio.py pdb hemoglobin --limit 2", 0, "resolution"), ("bio.py alphafold P04637", 0, "mean_plddt"),
    ("bio.py reactome P04637", 0, "R-HSA"), ("bio.py string TP53", 0, "combined_score"), ("bio.py opentargets ENSG00000141510", 0, "disease"),
    ("bio.py opentargets asthma", 0, "MONDO"), ("bio.py pubchem aspirin", 0, "C9H8O4"), ("bio.py pubchem notacompoundxyz", 3, ""),
    ("bio.py openfda aspirin --limit 1", 0, "indications"), ("bio.py gwas TCF7L2", 0, "p_value"), ("bio.py gnomad TP53", 0, "pLI"),
]


def go(c):
    args = [x.replace("_", " ") if x[0].isalpha() and not x.endswith(".py") else x for x in c[0].split()]
    r = subprocess.run([sys.executable, os.path.join(S, args[0])] + args[1:], capture_output=True, text=True, timeout=100)
    ok = r.returncode == c[1] and c[2] in r.stdout
    return ok, "%s  %s%s" % ("ok  " if ok else "FAIL", c[0], "" if ok else "\n      exit %d %s %s" % (r.returncode, r.stderr[-300:], r.stdout[-300:]))


with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(go, CASES))
print("\n".join(m for _, m in res))
print("%d of %d passed" % (sum(o for o, _ in res), len(res)))
sys.exit(not all(o for o, _ in res))
