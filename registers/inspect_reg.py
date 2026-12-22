import urllib.request, re, json, urllib.parse, time
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None, T=3):
    for t in range(T):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.read(n) if n else r.read()
        except Exception as e: x = e; time.sleep(8)
    raise x
def t(k, u, n=500):
    try: print(k, repr(g(u, n, 2).decode("utf-8", "replace"))[:n + 100], flush=True)
    except Exception as e: print(k, repr(e)[:150], flush=True)
t("IA", "https://mydata.iowa.gov/resource/ez5t-3qay.json?$limit=1", 900)
t("IAn", "https://mydata.iowa.gov/resource/ez5t-3qay.json?$select=count(*)")
for q in ("business entities", "corporations registry", "registered business entities secretary of state", "business registry"):
    try:
        for r in json.loads(g("https://api.us.socrata.com/api/catalog/v1?only=datasets&limit=12&q=" + urllib.parse.quote(q)))["results"]:
            x = r["resource"]; print("SOC", r["metadata"]["domain"], x["id"], x["name"][:80], x.get("updatedAt", "")[:10], (x.get("page_views") or {}).get("page_views_total"), x.get("columns_field_name")[:12], flush=True)
    except Exception as e: print("SOC", repr(e)[:120])
for q in ("nomenclator", "situatii financiare"):
    try:
        for p in json.loads(g("https://data.gov.ro/api/3/action/package_search?rows=8&sort=metadata_modified%20desc&q=" + urllib.parse.quote(q)))["result"]["results"]: print("RO", q, p["name"], p.get("metadata_modified", "")[:10], [(r.get("name"), r.get("url").rsplit("/", 1)[-1], r.get("size")) for r in p["resources"]][:12], flush=True)
    except Exception as e: print("RO", repr(e)[:150])
