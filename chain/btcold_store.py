"""The months of btcold_month.py put together: for each sanctioned or reported Bitcoin account, what it received and paid before 2023, from and to whom, and which of them is an exchange or a listed party. Writes src/chain/btcold/listed.jl.gz, one
line an account. Prints counts only.   Usage: btcold_store.py DIR"""
import collections, glob, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store, duckdb
from concurrent.futures import ThreadPoolExecutor
F = sorted(glob.glob(sys.argv[1] + "/**/*.parquet", recursive=True)); months = sorted(os.path.basename(f)[-15:-8] for f in F); print("months", len(F), months[0], months[-1], flush=True)
if len(F) < 60: raise SystemExit("too few months: nothing written")
c = duckdb.connect(); T = c.execute(f"select a, way, o, sum(v), sum(n), min(f), max(z) from read_parquet({F}) group by 1, 2, 3").fetchall(); A = collections.defaultdict(lambda: ([], []))
for a, w, o, v, n, f, z in T: A[a][w].append((o, v, n, f, z))
need = collections.defaultdict(set)
for a, S in A.items():
    for L in S:
        L.sort(key=lambda x: -x[1])
        for x in L: need[hashlib.sha1(x[0].encode()).hexdigest()[:2]].add(x[0])
NAME = {}
def named(k):
    out = {}
    for p in (f"src/chain/published/{k}.jl.gz", f"src/chain/named/btc/{k}.jl.gz"):
        d = store.get(p)
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l: r = json.loads(l); r[0] in need[k] and out.setdefault(r[0], r[1])
    return out
with ThreadPoolExecutor(8) as ex:
    for d in ex.map(named, list(need)): NAME.update(d)
LIST = {}
for r in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l): LIST.setdefault(r["a"], ("ransomware", r["n"]))
for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]:
    if w["c"] == "XBT": LIST[w["a"]] = ("listed", w["n"])
st = collections.Counter(); out = []
for a in sorted(A):
    row = [a]; sv = False
    for L in (A[a][1], A[a][0]): row.append([round(sum(x[1] for x in L), 8), sum(x[2] for x in L), len(L), min(x[3] for x in L), max(x[4] for x in L)] if L else None)
    for L in (A[a][1], A[a][0]):
        tag = lambda x: ("=" + NAME[x[0]]) if x[0] in NAME else f"!{LIST[x[0]][0]}|{LIST[x[0]][1]}" if x[0] in LIST and x[0] != a else 0
        G = [(x, tag(x)) for x in L]; sv |= any(g and g[0] == "=" for _, g in G); top = [q for q in G if q[1]][:15] + [q for q in G if not q[1]][:10]; row.append([[x[0], round(x[1], 8), x[2], x[3], x[4], g] for x, g in top])
    out.append(json.dumps(row, separators=(",", ":"), ensure_ascii=False)); st["accounts"] += 1; st["with an exchange named"] += sv; st["sanctioned"] += LIST.get(a, ("",))[0] == "listed"; st["sanctioned, with an exchange named"] += sv and LIST.get(a, ("",))[0] == "listed"
print(dict(st), flush=True); store.put("src/chain/btcold/listed.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); store.put("src/chain/btcold/meta.json", json.dumps({"from": months[0], "to": months[-1], "months": len(months), **st, "built": time.strftime("%Y-%m-%d")}).encode())
