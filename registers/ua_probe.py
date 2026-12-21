"""List Latvian Register of Enterprises open data files (names only)."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
api = "https://data.gov.lv/dati/api/3/action/package_search?rows=50&q=" + urllib.parse.quote("Uzņēmumu reģistrs")
for p in json.loads(urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=120).read())["result"]["results"]:
    for r in p.get("resources", []):
        print("lv", p.get("name", "")[:40], "|", (r.get("url") or "").rsplit("/", 1)[-1][:60], r.get("format"))
