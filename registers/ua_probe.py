"""Find US state business-entity registers published on Socrata open data portals (catalog search; names, ids, row counts)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
seen = set()
for q in ("business entities", "active corporations", "business entity registry", "corporations", "registered businesses"):
    u = "https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"q": q, "only": "dataset", "limit": 100})
    for r in json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())["results"]:
        res = r["resource"]; dom = r["metadata"]["domain"]
        if (dom, res["id"]) in seen: continue
        seen.add((dom, res["id"]))
        nm = res["name"]
        if any(w in nm.lower() for w in ("corporat", "business entit", "entities", "registered business", "business registr", "llc")):
            print("us", dom, res["id"], nm[:70], res.get("data_updated_at", "")[:10], flush=True)
