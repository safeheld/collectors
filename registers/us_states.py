"""US state business registers published as open data (Socrata): Colorado, New York (all filings), Connecticut, Pennsylvania.
Full CSV exports to src/reg/<day>/us/<state>-<dataset>.csv.gz in 90MB parts. Prints sizes and header row only."""
import os, sys, time, gzip, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
day = time.strftime("%Y-%m-%d")
SETS = {"co": [("data.colorado.gov", "4ykn-tg5h")], "ny": [("data.ny.gov", "63wc-4exh"), ("data.ny.gov", "2tms-hftb"), ("data.ny.gov", "3gg2-jgnp")],
        "ct": [("data.ct.gov", "n7gp-d28j")], "pa": [("data.pa.gov", "xvd7-5r2c")],
        "ctp": [("data.ct.gov", "ka36-64k6")], "or": [("data.oregon.gov", "tckn-sxa6")],
        "tx": [("data.texas.gov", "9cir-efmm")], "ia": [("mydata.iowa.gov", "ez5t-3qay")]}
which = sys.argv[1]
fam = {"ctp": "ct"}.get(which, which)
for dom, ds in SETS[which]:
    f = f"/tmp/{which}-{ds}.csv"; off, page, first = 0, 500000, True
    with open(f, "wb") as out:
        while True:   # SODA resource endpoint, paged in a stable order (the old bulk export path now answers 410)
            u = f"https://{dom}/resource/{ds}.csv?$limit={page}&$offset={off}&$order=:id"
            for a in range(6):
                r = subprocess.run(["curl", "-sSfL", "--retry", "5", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", u], capture_output=True)
                if r.returncode == 0: break
                time.sleep(30 * (a + 1))
            body = r.stdout.split(b"\n", 1)
            if first: out.write(r.stdout); first = False
            elif len(body) > 1: out.write(body[1])
            n = r.stdout.count(b"\n") - 1
            if n < page: break
            off += page
    print("us", which, ds, "header:", open(f, encoding="utf-8", errors="ignore").readline().strip()[:600], flush=True)
    data = gzip.compress(open(f, "rb").read(), 5); os.remove(f)
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/us/{fam}-{ds}.csv.gz.part{i:02d}", p)
    print("us", which, ds, "gz bytes", len(data), "parts", len(parts), flush=True)
