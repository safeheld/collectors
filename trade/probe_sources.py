"""Address lists that exchanges publish as proof of their reserves. Prints column names, networks and counts only."""
import collections, csv, io, subprocess, zipfile
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
u = "https://static.okx.com/cdn/okx/por/chain/por_csv_2026120300_V2.zip"
r = subprocess.run(["curl", "-sSL", "--max-time", "600", "-A", UA, "-o", "/tmp/o.zip", "-w", "%{http_code} %{size_download}", u], capture_output=True); print("P okx", r.stdout)
z = zipfile.ZipFile("/tmp/o.zip"); print("P files", [(i.filename, i.file_size) for i in z.infolist()])
for i in z.infolist():
    if not i.filename.endswith(".csv"): continue
    t = io.TextIOWrapper(z.open(i), encoding="utf8", errors="replace"); R = csv.reader(t); C = collections.Counter(); hdr = None; ex = {}
    for row in R:
        if hdr is None or (row and row[0].lower() in ("coin", "asset")): hdr = [c.strip().lower() for c in row]; print("P header", hdr); continue
        if len(row) < 3: C["short"] += 1; continue
        C[row[0], row[1] if len(row) > 1 else ""] += 1; ex.setdefault((row[0], row[1]), [len(x) for x in row][:9])
    print("P", i.filename, sum(C.values()), C.most_common(60)); print("P lengths", list(ex.items())[:12])
