import subprocess, functools, re, json, urllib.parse
print = functools.partial(print, flush=True)
def g(u, n=1500, t=60):
    x = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", "/tmp/o", "-w", "%{http_code} %{size_download}", u], capture_output=True); return x.stdout.decode(), open("/tmp/o", errors="replace").read()[:n]
c, b = g("https://podatki.gov.si/api/3/action/package_search?q=poslovni+register&rows=19", 9000000)
for p in json.loads(b)["result"]["results"]: print("SI", p["name"], p.get("metadata_modified", "")[:10], [(r.get("name"), r.get("url"), r.get("size"), r.get("format")) for r in p["resources"]][:3])
for u in ("https://www.data.gov.cy/el/search/site/companies", "https://www.data.gov.cy/en/search/site/registrar%20of%20companies", "https://www.data.gov.cy/node/4016?language=en", "https://www.data.gov.cy/search/type/dataset?query=companies"):
    c, b = g(u, 900000); print("CY", u, c, [x for x in dict.fromkeys(re.findall(r'href="([^"]+)"', b)) if re.search(r"compan|etaire|registr|organisation|\.csv|dataset", x, re.I)][:20])
c, b = g("https://data.public.lu/api/1/datasets/?page_size=20&q=entreprises", 900000)
try: print("LU", [(d["title"][:80], d.get("page")) for d in json.loads(b)["data"]])
except Exception as e: print("LU", c, b[:200])
