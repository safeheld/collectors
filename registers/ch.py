"""Switzerland: every company in the Zefix central business name index, from the federal linked open data service
(LINDAS). UID, legal name, legal form, municipality, postcode, purpose. Saved to src/reg/<day>/ch/ in pages."""
import json, time, gzip, urllib.request, urllib.parse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0", "Accept": "application/sparql-results+json"}
day = time.strftime("%Y-%m-%d")
Q = """PREFIX s: <http://schema.org/>
SELECT ?c ?name ?uid ?form ?muni ?pc ?loc ?purpose WHERE {
  { SELECT ?c WHERE { ?c a <https://schema.ld.admin.ch/ZefixOrganisation> } ORDER BY ?c LIMIT %d OFFSET %d }
  ?c s:legalName ?name .
  OPTIONAL { ?c s:identifier ?i . ?i s:name "CompanyUID" ; s:value ?uid }
  OPTIONAL { ?c s:additionalType ?form }
  OPTIONAL { ?c <https://schema.ld.admin.ch/municipality> ?muni }
  OPTIONAL { ?c s:address ?a . OPTIONAL { ?a s:postalCode ?pc } OPTIONAL { ?a s:addressLocality ?loc } }
  OPTIONAL { ?c s:description ?purpose }
}"""
PAGE, off, page, total = 20000, 0, 0, 0
while True:
    for a in range(6):
        try:
            u = "https://ld.admin.ch/query?" + urllib.parse.urlencode({"query": Q % (PAGE, off)})
            rows = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read())["results"]["bindings"]; break
        except Exception as e:
            print("retry", off, type(e).__name__, flush=True); time.sleep(30 * (a + 1))
    else: raise SystemExit("gave up at offset %d" % off)
    if not rows: break
    out = [{k: v["value"] for k, v in r.items() if k != "purpose"} | {"purpose": (r.get("purpose") or {}).get("value", "")[:300]} for r in rows]
    store.put(f"src/reg/{day}/ch/page{page:03d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in out).encode()))
    total += len(out); page += 1; off += PAGE
    print("ch page", page, "rows", total, flush=True)
print("ch done rows", total, "pages", page, flush=True)
