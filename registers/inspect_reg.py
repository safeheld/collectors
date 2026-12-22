import subprocess, functools, re, json, urllib.parse
print = functools.partial(print, flush=True)
def g(u, n=1500, t=60, r=None):
    c = ["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-D", "/tmp/h", "-o", "/tmp/o", "-w", "%{http_code} %{size_download}"] + (["-r", r] if r else []) + [u]
    x = subprocess.run(c, capture_output=True); return x.stdout.decode(), open("/tmp/o", errors="replace").read()[:n] if x.returncode in (0, 28, 18) else x.stderr.decode()[:120]
for f in ("JAR_IREGISTRUOTI.csv", "JAR_ISREGISTRUOTI.csv", "JAR_FA_RODIKLIAI_BLNS_2024.csv", "JAR_FA_RODIKLIAI_PLNA_2024.csv", "JAR_FA_RODIKLIAI_BLNS_2025.csv", "JAR_FA_RODIKLIAI_PLNA_2025.csv", "JAR_PAVADINIMAI.csv"): print("LT", f, g("https://www.registrucentras.lt/aduomenys/?byla=" + f, 500, 30))
c, b = g("https://www.registrucentras.lt/p/1094", 200000); print("LT page", c, sorted(set(re.findall(r"byla=([A-Za-z0-9_.]+)", b)))[:60])
for u in ("https://www.data.gov.cy/api/3/action/package_search?q=companies&rows=5", "https://data.gov.cy/api/3/action/package_search?q=companies&rows=5", "https://www.data.gov.cy/el/api/3/action/package_search?q=registrar&rows=5", "https://www.data.gov.cy/"): print("CY", u, g(u, 500))
for q in ("rcs", "registre de commerce"):
    c, b = g("https://data.public.lu/api/1/datasets/?page_size=6&q=" + urllib.parse.quote(q), 400000)
    try: print("LU", q, [(d["title"][:70], [(r["title"][:40], r["url"][:120], r.get("filesize")) for r in d["resources"][:3]]) for d in json.loads(b)["data"]])
    except Exception as e: print("LU", q, c, b[:150])
print("BG", g("https://data.egov.bg/data/view/2df0c2af-e769-4397-be33-fcbe269806f3", 300)); print("HR", g("https://sudreg-data.gov.hr/api/javni/subjekti?offset=0&limit=2", 300)); print("SI", g("https://podatki.gov.si/api/3/action/package_search?q=poslovni+register&rows=3", 1500))
print("IS", g("https://www.skatturinn.is/fyrirtaekjaskra/", 200)); print("TH", g("https://data.go.th/api/3/action/package_search?q=นิติบุคคล&rows=3".encode("ascii", "ignore").decode(), 500))
