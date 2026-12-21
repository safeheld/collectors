"""Probe Switzerland's Zefix linked open data (LINDAS SPARQL): predicates and count. Prints structure only."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0", "Accept": "application/sparql-results+json"}
def q(s):
    u = "https://ld.admin.ch/query?" + urllib.parse.urlencode({"query": s})
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read())["results"]["bindings"]
try:
    r = q("SELECT ?s ?p ?o ?p2 ?o2 WHERE { { SELECT ?s WHERE { ?s a <https://schema.ld.admin.ch/ZefixOrganisation> } LIMIT 2 } ?s ?p ?o . OPTIONAL { ?o ?p2 ?o2 } }")
    for x in r: print("ch", x["s"]["value"][-20:], x["p"]["value"].rsplit("/",1)[-1], x["o"]["value"][:80], x.get("p2",{}).get("value","").rsplit("/",1)[-1], x.get("o2",{}).get("value","")[:80])
except Exception as e: print("ch error", type(e).__name__, str(e)[:200])
