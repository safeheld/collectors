"""One step on, for the sanctioned and reported Bitcoin accounts of chain/btcold whose own payments show no exchange: their largest private counterparties (five each way) are read in the same months, and an exchange found right behind one of
them is kept, with the account in between. An account in between that deals with more than 150 others is a business of its own: nothing is said through it. Prints counts only.
Usage: btcold_next.py list   |   btcold_next.py store DIR   (writes src/chain/btcold/onward.jl.gz)"""
import collections, glob, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
from concurrent.futures import ThreadPoolExecutor
ROWS = [json.loads(l) for l in gzip.decompress(store.get("src/chain/btcold/listed.jl.gz")).decode().split("\n") if l]; need = {}
for r in ROWS:
    if any(str(x[5]).startswith("=") for S in r[3:5] for x in S): continue
    for w, S in ((1, r[3]), (0, r[4])):   # 1: it was paid by them, 0: it paid them
        for x in [x for x in S if not x[5]][:5]: need.setdefault(x[0], []).append((r[0], w, x[1], x[3], x[4]))
print("accounts without an exchange", len({q[0] for L in need.values() for q in L}), "accounts in between", len(need), flush=True)
if sys.argv[1] == "list": store.put("src/chain/btcold/next.json", json.dumps(sorted(need)).encode()); sys.exit()
import duckdb
F = sorted(glob.glob(sys.argv[2] + "/**/*.parquet", recursive=True)); print("months", len(F), flush=True)
if len(F) < 60: raise SystemExit("too few months: nothing written")
A = collections.defaultdict(lambda: ([], []))
for a, w, o, v, n, f, z in duckdb.connect().execute(f"select a, way, o, sum(v), sum(n), min(f), max(z) from read_parquet({F}) group by 1, 2, 3").fetchall(): A[a][w].append((o, v, f, z))
look = collections.defaultdict(set)
for a, S in A.items():
    for s in S:
        if len(s) <= 150:
            for x in s: look[hashlib.sha1(x[0].encode()).hexdigest()[:2]].add(x[0])
NAME = {}
def named(k):
    out = {}
    for p in (f"src/chain/published/{k}.jl.gz", f"src/chain/named/btc/{k}.jl.gz"):
        d = store.get(p)
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l: r = json.loads(l); r[0] in look[k] and out.setdefault(r[0], r[1])
    return out
with ThreadPoolExecutor(8) as ex:
    for d in ex.map(named, list(look)): NAME.update(d)
OUT = collections.defaultdict(list)
for via, L in need.items():
    for acct, w, v, f, z in L:
        S = A[via][w] if via in A else []
        if len(S) > 150: continue
        for o, v2, f2, z2 in S:   # the money must be able to have come after (or before) it
            if o in NAME and o != acct and (z2 >= f if w == 0 else f2 <= z): OUT[acct].append([w, via, "=" + NAME[o], round(min(v, v2), 8), f2, z2])
out = [json.dumps([a, sorted(L, key=lambda x: -x[3])[:6]], separators=(",", ":")) for a, L in sorted(OUT.items())]; print("accounts one step from an exchange", len(out), flush=True)
store.put("src/chain/btcold/onward.jl.gz", gzip.compress(("\n".join(out) + "\n").encode()))
