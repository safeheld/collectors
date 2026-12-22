"""Consumer complaints about US financial firms, from the Consumer Financial Protection Bureau's public database (public domain): how many
each year, about what, and how the firm answered. One record per company; no complaint text and no consumer data is read into the product.
A firm is joined on its full legal name: first among LEI holders and SEC filers, then in the state registers. Prints counts only."""
import collections, csv, gzip, io, json, os, subprocess, sys, time, zipfile
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_us import name as usname
import groups
csv.field_size_limit(10 ** 9); DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); C = {}
r = subprocess.run(["curl", "-sSfL", "--retry", "5", "--max-time", "3000", "-o", "/tmp/c.zip", "-A", "Buckingham-Intelligence/1.0", "https://files.consumerfinance.gov/ccdb/complaints.csv.zip"], capture_output=True)
if r.returncode: raise SystemExit("download " + r.stderr.decode()[-200:])
z = zipfile.ZipFile("/tmp/c.zip")
for x in csv.DictReader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.endswith(".csv"))), encoding="utf-8", errors="replace")):
    co = " ".join((x.get("Company") or "").split()); d = (x.get("Date received") or "")[:10]
    if not co or not d.startswith("20"): continue
    c = C.setdefault(co, {"y": collections.Counter(), "p": collections.Counter(), "i": collections.Counter(), "t": 0, "r": 0, "last": ""}); y = d[:4]; a = (x.get("Company response to consumer") or "").lower(); c["y"][y] += 1; c["last"] = max(c["last"], d); st["complaints"] += 1
    if y >= str(int(DAY[:4]) - 1): c["p"][x.get("Product") or ""] += 1; c["i"][x.get("Issue") or ""] += 1; c["t"] += x.get("Timely response?") == "Yes"; c["r"] += "relief" in a and "without" not in a
print("firms", len(C), dict(st), flush=True); want = {usname(n) for n in C} - {None, ""}
def scan(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"US"' not in line or '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line)
        if e.get("country") == "US" and usname(e.get("name")) in want: out.append((usname(e["name"]), 0 if b != "us-v1" else 1, e["bid"], bool(e.get("tickers"))))
    return out
canon = groups.load(); N = collections.Counter(); H = collections.defaultdict(lambda: [set(), set(), set()])
with get_context("fork").Pool(4) as pool:
    for o in pool.imap_unordered(scan, [(b, i) for b in ("uk-v1", "sec-v1", "us-v1") for i in range(NS)]):
        for n, k, b, listed in o: H[n][k].add(canon.get(b, b)); listed and H[n][2].add(canon.get(b, b)); N[(n, canon.get(b, b))] += 1
W = Writer("cfpb-v1", ["entities", "links"]); now = int(DAY[:4])
for co, c in C.items():
    h = H.get(usname(co)) or [set(), set(), set()]; pick = next((s for s in (h[2], h[0], h[1]) if len(s) == 1), None)
    if not pick:   # one name in several states: the company registered in clearly the most of them; otherwise the firm stands under the regulator's own name for it
        r = sorted(((N[(usname(co), b)], b) for b in h[0] | h[1]), reverse=True)
        if r and (len(r) == 1 or r[0][0] > r[1][0]): pick = {r[0][1]}; st["joined_most_states"] += 1
        elif sum(c["y"].values()) >= 5: b = company_bid("US-CFPB", co); pick = {b}; W.put("entities", b, {"bid": b, "kind": "company", "name": co, "country": "US", "identity": "unresolved", "ev": {"src": "us-cfpb-complaints", "seen": DAY}}); st["own_record"] += 1
        else: st["not_joined"] += 1; st["complaints_not_joined"] += sum(c["y"].values()); continue
    b = next(iter(pick)); two = sum(v for y, v in c["y"].items() if int(y) >= now - 1); st["joined"] += 1
    W.put("links", b, {"from": b, "to": b, "type": "consumer_complaints", "by_year": {str(y): c["y"].get(str(y), 0) for y in range(now - 4, now + 1)}, "total": sum(c["y"].values()), "products": [p for p, _ in c["p"].most_common(3) if p], "issues": [i for i, _ in c["i"].most_common(3) if i],
                       "answered_on_time": round(c["t"] / two, 3) if two else None, "closed_with_relief": round(c["r"] / two, 3) if two else None, "to_date": c["last"], "status": "active" if c["last"] >= str(now - 1) else "ended", "named_as": co, "basis": "buckingham_infers", "conf": 0.9, "method": "full_legal_name",
                       "ev": {"src": "us-cfpb-complaints", "url": "https://www.consumerfinance.gov/data-research/consumer-complaints/", "seen": DAY}})
print("complaints", dict(st), flush=True); W.close(dict(st))
