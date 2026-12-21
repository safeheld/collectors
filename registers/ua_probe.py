"""Find the ACRA corporate entities collection on data.gov.sg and list its datasets."""
import json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())
found = None
for page in range(1, 40):
    try: r = get(f"https://api-production.data.gov.sg/v2/public/api/collections?page={page}")
    except Exception as e: print("sg err", page, type(e).__name__); break
    cs = r.get("data", {}).get("collections", [])
    if not cs: break
    for c in cs:
        if "acra" in (c.get("name") or "").lower() or "corporate entit" in (c.get("name") or "").lower():
            print("sg coll", c.get("collectionId"), c.get("name"), flush=True); found = c.get("collectionId")
if found:
    m = get(f"https://api-production.data.gov.sg/v2/public/api/collections/{found}/metadata")
    ds = m.get("data", {}).get("collectionMetadata", {}).get("childDatasets", [])
    print("sg datasets", len(ds), ds[:40], flush=True)
