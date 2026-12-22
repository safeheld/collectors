"""Peru's customs declarations: where the weekly files are and how they are laid out. Prints addresses, field names and counts only."""
import re, subprocess, zipfile, struct, datetime
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def get(u, *a, t=120): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
def head(u): return [x.strip()[:120] for x in get(u, "-I", t=60).stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-(type|length)|last-mod)", x, re.I)][-4:]
found = []
for u in ("http://www.aduanet.gob.pe/aduanas/informae/presentacion_bases_web.htm", "http://www.aduanet.gob.pe/aduanas/informae/aepr_ano.htm", "http://www.aduanet.gob.pe/aduanas/informae/", "http://www.aduanet.gob.pe/estad-comExt/modelo_web/web_estadistica.htm", "https://www.sunat.gob.pe/estad-comExt/modelo_web/web_estadistica.htm", "http://www.aduanet.gob.pe/aduanas/informae/bases_sem.htm"):
    r = get(u); t = r.stdout.decode("latin-1"); L = sorted(set(re.findall(r'(?:href|src|action)\s*=\s*"?([^"\s>]+)', t, re.I))); print("P", u, len(t), r.stderr[:120], len(L), L[:40]); found += [x for x in L if x.lower().endswith(".zip")]
print("P zips", len(found), found[:12], found[-12:])
base = datetime.date(2026, 12, 21)
for pre in ("x", "ma", "mb"):
    for k in range(0, 21): 
        d = base - datetime.timedelta(days=k); u = f"http://www.aduanet.gob.pe/aduanas/informae/{pre}{d:%d%m%y}.zip"; h = head(u)
        if any("200" in x for x in h[:1]) and not any("text/html" in x for x in h): print("P file", u, h); break
