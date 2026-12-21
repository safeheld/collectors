import urllib.request, json
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read()
seen = set()
for q in ["business entities", "active corporations", "registered businesses", "business registry", "corporations"]:
    try:
        d = json.loads(get("https://api.us.socrata.com/api/catalog/v1?only=dataset&limit=60&q=" + urllib.parse.quote(q) if False else "https://api.us.socrata.com/api/catalog/v1?only=dataset&limit=60&q=" + q.replace(" ", "%20")))
        for r in d.get("results", []):
            res = r["resource"]; k = (r["metadata"]["domain"], res["id"])
            if k in seen: continue
            seen.add(k)
            dl = res.get("download_count"); upd = res.get("data_updated_at", "")[:10]
            print("DS", k[0], k[1], upd, "|", res["name"][:90])
    except Exception as e: print("ERR", q, repr(e)[:150])
