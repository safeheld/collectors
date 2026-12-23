"""What the SEC publishes for Form ADV and Form D: file names and column names only."""
import re, subprocess, zipfile, io, csv
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.com"
def curl(u, o=None): return subprocess.run(["curl", "-sSL", "--retry", "4", "-A", UA, *(["-o", o] if o else []), u], capture_output=True).stdout
for p in ("https://www.sec.gov/foia-services/frequently-requested-documents/form-adv-data", "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"):
    h = curl(p).decode("utf-8", "replace"); L = list(dict.fromkeys(re.findall(r'href="([^"]+\.zip)"', h))); print(p, len(h), len(L), L[:14], L[-4:], flush=True)
    if "adv-data" in p:
        for u in [x for x in L if "part1" in x or re.search(r"202[56]", x)][:2]:
            u = u if u.startswith("http") else "https://www.sec.gov" + u; curl(u, "/tmp/a.zip")
            try: z = zipfile.ZipFile("/tmp/a.zip")
            except Exception as e: print(u, type(e).__name__); continue
            print(u, [(n, i.file_size) for n, i in ((x.filename, x) for x in z.infolist())][:60], flush=True)
            for n in z.namelist():
                if re.search(r"Schedule_A_B|ADV_Base", n) and n.endswith(".csv"): print(n, next(csv.reader(io.TextIOWrapper(z.open(n), encoding="latin1")))[:30], flush=True)
