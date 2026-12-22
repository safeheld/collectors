import urllib.request, re, json, urllib.parse
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.status, dict(r.headers), r.read(n) if n else r.read()
d = json.loads(g("https://www.datos.gov.co/api/views/c82u-588k.json")[2])
for c in d["columns"]: print("COcol", c["fieldName"], (c.get("cachedContents") or {}).get("non_null"), [t["item"] for t in (c.get("cachedContents") or {}).get("top", [])][:6] if not re.search("nombre|apellido|represent|identificacion|razon", c["fieldName"]) else "")
r = json.loads(g("https://www.datos.gov.co/resource/c82u-588k.json?$limit=3&$where=" + urllib.parse.quote("organizacion_juridica='SOCIEDAD LIMITADA'"))[2])
for x in r: print("COrow", {k: v for k, v in x.items() if not re.search("represent|apellido|nombre", k)})
p = json.loads(g("https://data.gov.ro/api/3/action/package_show?id=firme-03-12-2026")[2])["result"]
for r in p["resources"]:
    print("ROres", r.get("name"), r.get("size"), r["url"])
    try:
        b = g(r["url"], 1200)[2].decode("utf-8-sig", "replace").split("\n"); print("ROhead", b[0][:500])
        if "REPREZ" not in r["name"].upper(): print("ROrow", b[1][:400])
    except Exception as e: print("ROhead", repr(e)[:100])
for n in ("CorporationsDownload", "OfficialsDownload"):
    try: b = g(f"https://www.commerce.alaska.gov/cbp/DBDownloads/{n}.CSV", 3000); print("AK", n, b[1].get("Content-Length"), b[2].decode("utf-8", "replace").split("\n")[0])
    except Exception as e: print("AK", n, repr(e)[:100])
