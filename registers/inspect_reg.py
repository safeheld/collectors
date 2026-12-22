import urllib.request, re, json, urllib.parse
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.status, dict(r.headers), r.read(n) if n else r.read()
for n in ("CorporationsDownload", "OfficialsDownload"):
    try: b = g(f"https://www.commerce.alaska.gov/cbp/DBDownloads/{n}.CSV", 3000); print("AK", n, b[1].get("Content-Length"), b[2].decode("utf-8", "replace").split("\n")[0])
    except Exception as e: print("AK", n, repr(e)[:100])

import time
for t in range(6):
    try: p = json.loads(g("https://data.gov.ro/api/3/action/package_search?rows=1&sort=metadata_modified%20desc&q=firme")[2])["result"]["results"][0]; break
    except Exception as e: print("ROretry", repr(e)[:80]); time.sleep(20)
for r in p["resources"]:
    print("ROres", r.get("name"), r.get("size"), r["url"])
    try:
        b = g(r["url"], 1200)[2].decode("utf-8-sig", "replace").split("\n"); print("ROhead", b[0][:500])
        if "REPREZ" not in r["name"].upper(): print("ROrow", b[1][:400])
    except Exception as e: print("ROhead", repr(e)[:100])
