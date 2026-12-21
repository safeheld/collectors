"""US state business registers published as open data (Socrata): Colorado, New York (all filings), Connecticut, Pennsylvania.
Full CSV exports to src/reg/<day>/us/<state>-<dataset>.csv.gz in 90MB parts. Prints sizes and header row only."""
import os, sys, time, gzip, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
day = time.strftime("%Y-%m-%d")
SETS = {"co": [("data.colorado.gov", "4ykn-tg5h")], "ny": [("data.ny.gov", "63wc-4exh"), ("data.ny.gov", "2tms-hftb"), ("data.ny.gov", "3gg2-jgnp")],
        "ct": [("data.ct.gov", "n7gp-d28j")], "pa": [("data.pa.gov", "xvd7-5r2c")]}
which = sys.argv[1]
for dom, ds in SETS[which]:
    f = f"/tmp/{which}-{ds}.csv"
    for a in range(6):
        if subprocess.run(["curl", "-sSfL", "--retry", "5", "-C", "-", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f, f"https://{dom}/api/views/{ds}/rows.csv?accessType=DOWNLOAD"]).returncode == 0: break
        time.sleep(30)
    print("us", which, ds, "header:", open(f, encoding="utf-8", errors="ignore").readline().strip()[:600], flush=True)
    data = gzip.compress(open(f, "rb").read(), 5); os.remove(f)
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/us/{which}-{ds}.csv.gz.part{i:02d}", p)
    print("us", which, ds, "gz bytes", len(data), "parts", len(parts), flush=True)
