"""Find ACRA corporate entity datasets on data.gov.sg (collection and dataset ids, sizes)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())
try:
    r = get("https://api-production.data.gov.sg/v2/public/api/datasets?query=" + urllib.parse.quote("ACRA corporate entities") + "&page=1")
    for d in r.get("data", {}).get("datasets", [])[:40]: print("sg", d.get("datasetId"), d.get("name")[:80], d.get("datasetSize"), flush=True)
except Exception as e: print("sg err1", type(e).__name__, str(e)[:150])
try:
    r = get("https://api-production.data.gov.sg/v2/public/api/collections?page=1")
    for c in r.get("data", {}).get("collections", []):
        if "acra" in (c.get("name") or "").lower() or "entit" in (c.get("name") or "").lower(): print("sg coll", c.get("collectionId"), c.get("name"), flush=True)
except Exception as e: print("sg err2", type(e).__name__, str(e)[:150])
