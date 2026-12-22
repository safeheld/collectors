"""Addresses an exchange publishes and signs as its own (proof of reserves). First-hand, with a date, so it needs no labelling service.
Also tests Buckingham's own naming rule against it: of the accounts the exchange says are its own, how many did the rule name, and how many did it give to somebody else?"""
import collections, csv, gzip, hashlib, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
OKX = "https://static.okx.com/cdn/okx/por/chain/por_csv_"; FILES = [("okx", OKX + f + ".zip", d) for f, d in (("2026120300_V2", "2026-12-03"), ("2026110100_V1", "2026-11-01"), ("2026100300_V4", "2026-10-03"), ("2026090800_V1", "2026-09-08"), ("2026081100_V6", "2026-08-11"), ("2026070700_V3", "2026-07-07"), ("2026061900_V3", "2026-06-19"))]
key = lambda a: a.lower() if re.match(r"(?i)0x|bc1|ltc1", a) else a
A, C, used = {}, collections.Counter(), []
for who, u, day in FILES:
    r = subprocess.run(["curl", "-sSLf", "--retry", "3", "--max-time", "900", "-A", UA, "-o", "/tmp/o.zip", u], capture_output=True)
    if r.returncode or not zipfile.is_zipfile("/tmp/o.zip"): print("not available", day, flush=True); continue
    z = zipfile.ZipFile("/tmp/o.zip"); n = new = 0
    for i in z.infolist():
        if not i.filename.endswith(".csv"): continue
        H = None
        for row in csv.reader(io.TextIOWrapper(z.open(i), encoding="utf8", errors="replace")):
            low = [c.strip().lower() for c in row]
            if "address" in low: H = low; continue
            if not H or len(row) < len(H) - 2: continue
            d = dict(zip(H, row)); a = key((d.get("address") or "").strip()); net = (d.get("network") or "").strip()
            if len(a) < 20 or len(a) > 90: continue
            n += 1; x = A.setdefault((who, a), {"net": set(), "last": day, "first": day})
            if len(x["net"]) == 0: new += 1
            x["net"].add(net); x["first"] = min(x["first"], day); x["last"] = max(x["last"], day)
    used.append(day); print(who, day, "rows", n, "new addresses", new, flush=True)
S = collections.defaultdict(list)
for (who, a), x in A.items():
    for n in x["net"]: C[who, n] += 1
    S[hashlib.sha1(a.encode()).hexdigest()[:2]].append(json.dumps([a, who, sorted(x["net"])[:4], x["first"], x["last"]]))
print("addresses", len(A), "by network", C.most_common(20), flush=True)
for k, v in S.items(): store.put(f"src/chain/published/{k}.jl.gz", gzip.compress(("\n".join(sorted(v)) + "\n").encode()))
store.put("src/chain/published/meta.json", json.dumps({"addresses": len(A), "exchanges": {"okx": "https://www.okx.com/proof-of-reserves"}, "files": used, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
# the test: accounts OKX says are its own, against the name the payments rule gave them without seeing this list
own = {a[2:] for (w, a) in A if re.fullmatch(r"0x[0-9a-f]{40}", a)}; got = collections.Counter()
for k in range(256):
    d = store.get(f"src/chain/named/eth/{k:02x}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if l:
            r = json.loads(l)
            if r[0] in own: got[r[1], "confirmed" if r[2] == 1 else "probable"] += 1
print("Ethereum-style addresses published by OKX", len(own), "of which the payments rule had named", sum(got.values()), "as", dict(got), flush=True)
