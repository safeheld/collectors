import urllib.request, re, json, urllib.parse
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.status, dict(r.headers), r.read(n) if n else r.read()
def t(name, u, n=1500):
    try:
        s, hd, b = g(u, n); print(name, s, {k: v for k, v in hd.items() if k.lower() in ("content-length", "content-type", "last-modified")}, repr(b[:n].decode("utf-8", "replace")).replace("\\n", " | ")[:n], flush=True)
    except Exception as e: print(name, repr(e)[:200], flush=True)
t("CO", "https://www.datos.gov.co/api/views/c82u-588k.json", 600)
try:
    d = json.loads(g("https://www.datos.gov.co/api/views/c82u-588k.json")[2]); print("COcols", d.get("name"), d.get("rowsUpdatedAt"), [(c["fieldName"], (c.get("cachedContents") or {}).get("non_null")) for c in d["columns"]])
except Exception as e: print("COcols", e)
t("COn", "https://www.datos.gov.co/resource/c82u-588k.json?$select=organizacion_juridica,count(*)&$group=organizacion_juridica&$order=count(*)%20desc&$limit=30".replace(" ", "%20"), 3000)
for q in ("firme", "operatori economici ONRC", "registrul comertului"):
    try:
        for p in json.loads(g("https://data.gov.ro/api/3/action/package_search?rows=6&sort=metadata_modified%20desc&q=" + urllib.parse.quote(q))[2])["result"]["results"]: print("RO", p["name"], p.get("metadata_modified", "")[:10], [(r.get("name"), r.get("url"), r.get("size")) for r in p["resources"]][:7])
    except Exception as e: print("RO", repr(e)[:150])
for q in ("companies register", "registrar of companies", "organisations"):
    try:
        for p in json.loads(g("https://www.data.gov.cy/api/3/action/package_search?rows=6&q=" + urllib.parse.quote(q))[2])["result"]["results"]: print("CY", p["name"], [(r.get("name"), r.get("url")) for r in p["resources"]][:7])
    except Exception as e: print("CY", repr(e)[:150])
t("CY2", "https://www.data.gov.cy/dataset/mitroo-eggegrammenon-etaireion", 300)
t("IA", "https://data.iowa.gov/api/catalog/v1?q=business%20entities&limit=5", 2500)
t("AK", "https://www.commerce.alaska.gov/cbp/DBDownloads/CorporationsDownload.CSV", 600)
t("WA", "https://data.wa.gov/api/catalog/v1?q=corporations&limit=5", 1200)
t("MD", "https://date.gov.md/ckan/api/3/action/package_search?q=registrul%20de%20stat%20al%20unitatilor%20de%20drept&rows=3", 2000)
t("HR", "https://sudreg-data.gov.hr/", 300)
t("DE", "https://daten.offeneregister.de/", 1200)
t("HK", "https://data.gov.hk/en-data/api/3/action/package_search?q=companies%20registry&rows=5", 1500)
