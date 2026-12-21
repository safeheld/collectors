"""Probe Switzerland's Zefix linked open data (LINDAS SPARQL): predicates and count. Prints structure only."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0", "Accept": "application/sparql-results+json"}
def q(s):
    u = "https://ld.admin.ch/query?" + urllib.parse.urlencode({"query": s})
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read())["results"]["bindings"]
try:
    r = q("SELECT ?g (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s a <https://schema.ld.admin.ch/ZefixOrganisation> } } GROUP BY ?g")
    print("ch graphs", [(x["g"]["value"], x["n"]["value"]) for x in r])
    r = q("SELECT ?p (COUNT(*) AS ?n) WHERE { ?s a <https://schema.ld.admin.ch/ZefixOrganisation> ; ?p ?o } GROUP BY ?p")
    print("ch predicates", [(x["p"]["value"], x["n"]["value"]) for x in r])
except Exception as e: print("ch error", type(e).__name__, str(e)[:200])
