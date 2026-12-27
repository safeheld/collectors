"""United States federal awards of one budget year, added up by firm and awarding office (USAspending award archive, Department of the Treasury, a work of the US government): what build_contracts.py reads.
Kept: the firm's name and federal number, the company above it that it reports, the office, country, amount, number of actions, first and last day. Private persons (no federal number of a firm) are left out by the build.
Prints counts only.   Usage: usasp.py YEAR"""
import collections, csv, gzip, io, json, os, subprocess, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; ASK = "https://api.usaspending.gov/api/v2/bulk_download/list_monthly_files/"; y = int(sys.argv[1]); A = {}; N = {}; st = collections.Counter(); csv.field_size_limit(10 ** 8)
C = ["recipient_name", "recipient_uei", "recipient_parent_uei", "recipient_parent_name", "awarding_agency_name", "awarding_sub_agency_name", "recipient_country_code", "federal_action_obligation", "action_date"]; clean = lambda x: " ".join((x or "").split())
for kind in ("contracts", "assistance"):
    a = json.load(urllib.request.urlopen(urllib.request.Request(ASK, data=json.dumps({"agency": "all", "fiscal_year": y, "type": kind}).encode(), headers={"content-type": "application/json", "User-Agent": UA}), timeout=120)); n = 0
    for f in a.get("monthly_files") or []:
        if f.get("fiscal_year") != y: continue
        subprocess.run(["curl", "-sSfL", "--retry", "5", "-A", UA, "-m", "7000", "-o", "/tmp/aw.zip", f["url"]], check=True); z = zipfile.ZipFile("/tmp/aw.zip"); n += 1; k = kind
        for m in z.namelist():
            if not m.lower().endswith(".csv"): continue
            R = csv.reader(io.TextIOWrapper(z.open(m), "utf-8", "replace", newline="")); H = {c: i for i, c in enumerate(next(R))}; miss = [c for c in C if c not in H]
            if miss: raise SystemExit(f"columns missing, nothing written: {miss}")
            nm, u, pu, pn, ag, su, cc, ob, d = (H[c] for c in C); at = H.get("assistance_type_code")
            for r in R:
                st[kind] += 1
                if len(r) < len(H) or len(r[u]) != 12: st["no federal number"] += 1; continue
                if at is not None and r[at] not in ("02", "03", "04", "05", "F001", "F002"): st["not a grant"] += 1; continue   # grants and cooperative agreements, as in the earlier years
                q = (k, r[u], clean(r[ag]), clean(r[su])); x = A.get(q); v = float(r[ob] or 0); w = r[d][:10]
                if x is None: A[q] = [v, 1, w, w]
                else: x[0] += v; x[1] += 1; x[2] = min(x[2], w); x[3] = max(x[3], w)
                if r[u] not in N or w >= N[r[u]][0]: N[r[u]] = (w, clean(r[nm]), r[pu] if len(r[pu]) == 12 else "", clean(r[pn]), r[cc])
        os.remove("/tmp/aw.zip"); print(kind, "file", n, "lines", len(A), "firms", len(N), dict(st), flush=True)
    if not n: print("no file for", y, kind, flush=True)
if len(A) < (1000 if y > 2026 else 150_000): raise SystemExit(f"too few lines ({len(A)}): nothing written")
out = ["kind\trecipient\tuei\tparent_uei\tparent\tagency\tsub_agency\tcountry\tobligated_usd\ttransactions\tfirst\tlast"] + ["\t".join(map(str, (k, N[u][1], u, N[u][2], N[u][3], ag, su, N[u][4], round(v[0], 2), v[1], v[2], v[3]))) for (k, u, ag, su), v in A.items()]
store.put(f"src/notices/contracts/us/usasp-{y}.tsv.gz", gzip.compress(("\n".join(out) + "\n").encode())); print("saved", y, "lines", len(A), "firms", len(N), "name themselves as the top", sum(1 for u, x in N.items() if x[2] == u), flush=True)
