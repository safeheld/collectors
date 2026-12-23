"""Puts the issuers' own freeze records into one list per account: when each coin's issuer froze it, released it or destroyed the coins. Usage: frozen_build.py DIR"""
import collections, glob, gzip, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
A = collections.defaultdict(list); n = 0; seen = set()
for f in glob.glob(sys.argv[1] + "/**/frozen.jsonl", recursive=True):
    for l in open(f):
        r = json.loads(l); k = tuple(map(str, r))
        if k in seen: continue
        seen.add(k); A[r[0]].append(r[1:]); n += 1
out = []; c = collections.Counter()
for a, E in A.items():
    E.sort(key=lambda e: e[2]); st = {}
    for coin, what, at, amt, tx in E:
        s = st.setdefault(coin, {"c": coin, "f": None, "r": None, "d": None, "x": 0.0, "t": None})
        if what == "frozen": s["f"], s["r"], s["t"] = at[:10], None, tx
        elif what == "released": s["r"] = at[:10]
        else: s["d"], s["x"] = at[:10], round(s["x"] + (amt or 0), 2)
    for s in st.values(): c["Tron" if a[0] == "T" else "Ethereum", s["c"], "released" if s["r"] else "frozen now"] += 1
    out.append(json.dumps([a, [s for s in st.values()]], separators=(",", ":")))
print("events", n, "accounts", len(A), dict(c), "destroyed usd", round(sum(e[3] or 0 for E in A.values() for e in E if e[1] == "destroyed")), flush=True); assert len(A) > 1000
store.put("src/chain/frozen.jl.gz", gzip.compress(("\n".join(sorted(out)) + "\n").encode())); store.put("src/chain/frozen_meta.json", json.dumps({"accounts": len(A), "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "to": max(e[2] for E in A.values() for e in E)[:10]}).encode())
