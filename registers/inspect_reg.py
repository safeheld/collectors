import urllib.request, re, json, urllib.parse, time
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None):
    for t in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.read(n) if n else r.read()
        except Exception as e: x = e; time.sleep(15)
    raise x
for q in ("nomenclator firme stare", "situatii financiare", "situatii_financiare_2025", "bilant 2024"):
    try:
        for p in json.loads(g("https://data.gov.ro/api/3/action/package_search?rows=8&sort=metadata_modified%20desc&q=" + urllib.parse.quote(q)))["result"]["results"]: print("RO", q, p["name"], p.get("metadata_modified", "")[:10], [(r.get("name"), r.get("url").rsplit("/", 1)[-1], r.get("size")) for r in p["resources"]][:12])
    except Exception as e: print("RO", repr(e)[:150])
