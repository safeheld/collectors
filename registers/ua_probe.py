"""Find Corporations Canada federal corporation bulk data on open.canada.ca (resource names and URLs)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
for q in ("federal corporations Corporations Canada", "federal corporation data"):
    u = "https://open.canada.ca/data/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 8})
    for p in json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())["result"]["results"]:
        print("ca pkg", p["id"], p["title"]["en"] if isinstance(p["title"], dict) else p.get("title"), flush=True)
        for r in p.get("resources", [])[:6]: print("ca   res", r.get("format"), (r.get("name") or {}).get("en") if isinstance(r.get("name"), dict) else r.get("name"), r.get("url"))
