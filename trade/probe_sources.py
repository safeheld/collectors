"""Inspect open customs sources: prints file names, column headers and row counts only (no records)."""
import io, re, zipfile, urllib.request, csv, sys
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=300): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
# Colombia DIAN: find latest export zip on the page
try:
    html = get("https://www.dian.gov.co/dian/cifras/Paginas/Registro-de-las-Declaraciones-de-Impo-Expo.aspx").decode("utf-8", "ignore")
    links = re.findall(r'href="([^"]+\.zip)"', html, re.I)
    exp = [l for l in links if "xport" in l]
    print("DIAN zip links:", len(links), "export:", len(exp))
    u = exp[0] if exp[0].startswith("http") else "https://www.dian.gov.co" + exp[0]
    print("DIAN sample:", u.split("/")[-1])
    raw = get(u.replace(" ", "%20"))
    print("  bytes", len(raw), "start", raw[:120])
    if raw[:2] != b"PK":
        m = re.search(rb'href="([^"]+\.zip[^"]*)"', raw)
        print("  not zip; inner link:", m.group(1)[:200] if m else None)
    import py7zr, tempfile, os
    d = tempfile.mkdtemp(); open(d + "/a.7z", "wb").write(raw)
    with py7zr.SevenZipFile(d + "/a.7z") as z: z.extractall(d + "/x")
    for root, _, files in os.walk(d + "/x"):
        for n in files[:5]:
            fp = os.path.join(root, n); sz = os.path.getsize(fp)
            with open(fp, "rb") as f: head = f.read(6000).decode("latin-1", "ignore").splitlines()
            with open(fp, "rb") as f: rows = sum(1 for _ in f)
            print("  file", n, "bytes", sz, "lines", rows)
            for line in head[:2]: print("   HEADER |", line[:3000])
except Exception as e: print("DIAN error", repr(e))
# Paraguay DNA open data: CKAN package listing
try:
    import json
    for api in ["https://www.datos.gov.py/api/3/action/package_search?q=aduanas&rows=5", "https://datos.gov.py/api/3/action/package_search?q=DNA&rows=5"]:
        b = get(api); print("  PY api", api, "bytes", len(b), b[:150])
        try: p = {"result": json.loads(b)["result"]["results"][0]}; break
        except Exception: continue
    res = p["result"]["resources"]
    print("Paraguay resources:", len(res))
    for r in res[:15]: print("  ", r.get("format"), r.get("name"), r.get("url"))
except Exception as e: print("Paraguay error", repr(e))
