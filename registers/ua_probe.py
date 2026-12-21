"""Find Latvian officers, members and stockholders open data files (names only)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
for q in ("officers", "members", "stockholders", "amatpersonas", "dalībnieki"):
    api = "https://data.gov.lv/dati/api/3/action/package_search?rows=20&q=" + urllib.parse.quote(q)
    for p in json.loads(urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=120).read())["result"]["results"]:
        for r in p.get("resources", []):
            if "metadata" not in (r.get("url") or ""): print("lv", q, "|", p.get("name", "")[:40], "|", (r.get("url") or "")[:120], r.get("format"))
