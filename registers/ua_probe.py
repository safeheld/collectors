"""Find more US state business registers on Socrata (catalog search by state portal domains)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
for dom in ("data.oregon.gov", "data.iowa.gov", "data.wa.gov", "data.texas.gov", "data.delaware.gov", "opendata.maryland.gov", "data.vermont.gov", "data.illinois.gov", "data.michigan.gov", "data.nj.gov", "data.ok.gov", "data.ct.gov"):
    u = "https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": dom, "q": "business", "only": "dataset", "limit": 50})
    try:
        for r in json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())["results"]:
            nm = r["resource"]["name"]
            if any(w in nm.lower() for w in ("active business", "business entit", "corporation", "registered business", "business registry", "business names", "llc")):
                print("us", dom, r["resource"]["id"], nm[:80], (r["resource"].get("data_updated_at") or "")[:10], flush=True)
    except Exception as e: print("us err", dom, type(e).__name__)
