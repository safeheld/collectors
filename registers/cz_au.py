"""Czech Republic (Ministry of Justice public register open data, current extracts by company type and court) and
Australia (ABN bulk extract). Raw snapshots to src/reg/<day>/ for graph loaders. Prints names and sizes only."""
import os, sys, time, json, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
day = time.strftime("%Y-%m-%d")
def get(u, t=1800):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except Exception as e:
            if a == 3: raise
            time.sleep(20 * (a + 1))
def save(name, data):
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/{name}.part{i:02d}", p)
    print(name, "bytes", len(data), "parts", len(parts), flush=True)
which = sys.argv[1]
if which == "cz":
    yr = time.strftime("%Y")
    names = json.loads(get("https://dataor.justice.cz/api/3/action/package_list", 120))["result"]
    # current ("actual") extracts for trading companies: s.r.o., a.s., v.o.s., k.s., SE, branches of foreign firms
    want = [n for n in names if "-actual-" in n and n.endswith(yr) and n.split("-")[0] in ("sro", "as", "vos", "ks", "evrspol", "zahrfos", "zahrpo", "odstep")]
    print("cz files", len(want), flush=True)
    for n in want:
        try: save(f"cz/{n}.xml.gz", get(f"https://dataor.justice.cz/api/file/{n}.xml.gz"))
        except Exception as e: print("cz failed", n, type(e).__name__, flush=True)
if which == "se":
    import subprocess, zipfile
    u, f = "https://vardefulla-datamangder.bolagsverket.se/bolagsverket/bolagsverket_bulkfil.zip", "/tmp/se.zip"
    for a in range(12):   # the server drops long transfers: resume until complete
        if subprocess.run(["curl", "-sSfL", "-C", "-", "--retry", "5", "-A", UA["User-Agent"], "-o", f, u]).returncode == 0: break
        time.sleep(15)
    data = open(f, "rb").read(); save("se/bolagsverket_bulkfil.zip", data)
    z = zipfile.ZipFile(f)
    for n in z.namelist(): print("se file", n, "columns:", z.open(n).readline().decode("utf-8", "ignore").strip()[:400], flush=True)
if which == "sk":
    import re
    B = "https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo/"
    ks = re.findall(r"<Key>(batch-init/init_[0-9-]+_\d+\.json\.gz)</Key>", get(B, 120).decode())
    latest = sorted({k.split("_")[1] for k in ks})[-1]
    for k in sorted(k for k in ks if f"_{latest}_" in k): save("sk/" + k.rsplit("/", 1)[-1], get(B + k, 1800))
    print("sk snapshot", latest, flush=True)
if which.startswith("au"):
    base = "https://data.gov.au/data/dataset/5bd7fcab-e315-42cb-8daf-50b7efc2027e/resource/"
    f = {"au1": "0ae4d427-6fa8-4d40-8e76-c6909b5a071b/download/public_split_1_10.zip",
         "au2": "635fcb95-7864-4509-9fa7-a62a6e32b62d/download/public_split_11_20.zip"}[which]
    save(f"au/{f.rsplit('/', 1)[-1]}", get(base + f, 3600))
