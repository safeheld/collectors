"""How much a join of thin records to the records that name directors is worth, before it is built. For each test case answered without directors (measure_thin.json: scrambled numbers only, no names) it finds every other record of the same country
and the same legal name in the whole store, how far the places agree, and whether that record carries officers or owners. Prints counts only; the detail goes to our own closed storage (src/check/), never to the log.
Usage: measure_thin.py part <j> <n> | sum <n>"""
import collections, gzip, hashlib, json, os, re, sys
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; from thinkit import *
h = lambda s: hashlib.blake2b(s.encode(), digest_size=8).hexdigest(); T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "measure_thin.json"))); OUT = "src/check/thin-measure"
WANT = {k for t in T for k in t["k"]}; BIDS = {t["b"]: t["n"] for t in T}; HEAD = set(T[0]["heads"]); LANDS = {t["c"] for t in T}
NM = re.compile(r'"name(?:_local|_en)?": ?"([^"]{1,12})'); CT = re.compile(r'"country": ?"([A-Z]{2})'); BD = re.compile(r'"bid": ?"(co_[0-9a-f]{16})"')
def head(n): return h("".join(re.sub(r"^(THE|DE) ", "", " ".join(norm(n)) or str(n)).split())[:3])
def read(b, kind, i): d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def one(i):
    F = {}; st = collections.Counter(); seen = {}
    for b in builds:
        if (f"src/graph/{b}/entities/{i:03d}.jl.gz") not in have: continue
        for line in read(b, "entities", i):
            m = CT.search(line)
            if not m or m[1] not in LANDS: continue
            st["records read"] += 1; hit = False
            for n in NM.findall(line):
                q = n[:7]
                if q not in seen:
                    if len(seen) > 400_000: seen.clear()
                    seen[q] = head(n) in HEAD
                hit = hit or seen[q]
            x = BD.search(line)
            if not x or not hit and h(x[1]) not in BIDS: continue
            e = json.loads(line)
            if e.get("kind") != "company": continue
            c = land(e); K = [(h(k), f) for k, f in names(c, e)]
            if not any(k in WANT for k, _ in K) and h(e["bid"]) not in BIDS: continue
            F.setdefault(e["bid"], []).append({"build": b, "src": (e.get("ev") or {}).get("src"), "c": c, "k": K, "zip": post(c, e.get("postcode")) or post(c, e.get("address")), "town": town(e), "st": sorted(states(c, e)), "addr": " ".join(norm(e.get("address") or "")), "ids": [str(y).split(":")[0] for y in e.get("ids") or []], "status": e.get("status"), "un": e.get("identity") == "unresolved", "one": bool(e.get("one_person"))})
    L = {}
    for b in builds:
        if (f"src/graph/{b}/links/{i:03d}.jl.gz") not in have: continue
        for line in read(b, "links", i):
            if '"officer_of"' not in line and not any(f'"{o}"' in line for o in OWN): continue
            m = re.search(r'"to": ?"(co_[0-9a-f]{16})"', line)
            if not m or m[1] not in F: continue
            l = json.loads(line); L.setdefault(m[1], collections.Counter())[("officer" if l["type"] == "officer_of" else "owner") + ("_past" if l.get("status") in ("ended", "ceased", "former", "historic") or l.get("ended") or l.get("to_date") else "") + "|" + b] += 1
    return i, F, {k: dict(v) for k, v in L.items()}, st
def agree(a, b):   # how far two records' places agree
    if a["st"] and b["st"] and not set(a["st"]) & set(b["st"]): return "other state"
    if a["zip"] and b["zip"] and a["zip"] == b["zip"]: return "same postcode"
    if a["town"] and b["town"] and a["town"] == b["town"] or a["town"] and f" {a['town']} " in f" {b['addr']} " or b["town"] and f" {b['town']} " in f" {a['addr']} ": return "same town"
    if (a["zip"] or a["town"] or a["addr"]) and (b["zip"] or b["town"] or b["addr"]): return "other place"
    return "same state only" if a["st"] and b["st"] else "place not given"
RANK = ["same postcode", "same town", "same state only", "place not given", "other place", "other state"]
def main():
    global builds, have
    if sys.argv[1] == "part":
        j, n = int(sys.argv[2]), int(sys.argv[3]); have = {k for k, _ in store.ls("src/graph/")}; builds = sorted({k.split("/")[2] for k in have if k.endswith("meta.json") and k.count("/") == 3 and not re.match(r"resolve-|[a-z]{2}-one-|usshops|mxshops|krshops|udyam", k.split("/")[2])}); print("builds", len(builds), flush=True)
        R, Q, st = {}, {}, collections.Counter()
        with get_context("fork").Pool(4, maxtasksperchild=2) as pool:
            for i, F, L, s in pool.imap_unordered(one, range(j, NS, n)): R.update(F); Q.update(L); st.update(s); print("done", i, "found", len(R), flush=True)
        store.put(f"{OUT}/{j:02d}.json.gz", gzip.compress(json.dumps({"F": R, "L": Q, "st": st}).encode())); print(dict(st), "records of the wanted names", len(R)); return
    n = int(sys.argv[2]); F, L, st = {}, {}, collections.Counter()
    for j in range(n): d = json.loads(gzip.decompress(store.get(f"{OUT}/{j:02d}.json.gz"))); F.update(d["F"]); L.update(d["L"]); st.update(d["st"])
    if st["records read"] < 100_000_000: raise SystemExit(f"only {st['records read']} records read")
    import groups
    now = groups.load(skip=("resolve-ushq-v1", "resolve-thin-v1")); G1 = {b: now.get(b, b) for b in F}; TL = {t["n"]: None for t in T}; W = {}
    ids = {h(b): b for b in F}; del now; nxt = groups.load(skip=("resolve-thin-v1",)); G2 = {b: nxt.get(b, b) for b in F}; del nxt
    named = lambda b, past=False: any(past or not k.split("|")[0].endswith("_past") for k in L.get(b, {})); tab = collections.defaultdict(collections.Counter); pairs = collections.defaultdict(collections.Counter); det = []
    for t in T:
        c = t["c"]; tab[c]["cases"] += 1; b = ids.get(t["b"])
        if not b: tab[c]["our record not found in the store"] += 1; continue
        own1 = {x for x in F if G1[x] == G1[b]}; own2 = {x for x in F if G2[x] == G2[b]}; mine = [r for x in own1 for r in F[x]]; mk = {tuple(k) for r in F[b] for k in r["k"]}
        if any(named(x) for x in own1): tab[c]["our own group already names somebody"] += 1
        if any(named(x) for x in own2 - own1): tab[c]["gained by resolve-ushq-v1"] += 1
        best = {}
        for x, rs in F.items():
            if x in own2: continue
            for r in rs:
                if r["c"] != c or r["one"]: continue
                form = "form same" if any(tuple(k) in mk for k in r["k"]) else "form differs" if any(k[0] == m[0] and k[1] and m[1] for k in r["k"] for m in mk) else "form missing" if any(k[0] == m[0] for k in r["k"] for m in mk) else None
                if not form: continue
                p = min((agree(m, r) for m in mine), key=RANK.index); best[x] = min(best.get(x, (9, 9, "", "", "")), (["form same", "form missing", "form differs"].index(form), RANK.index(p), form, p, f"{F[b][0]['src']} + {r['src']}"))
        det.append({"n": t["n"], "c": c, "bid": b, "own": sorted(own2), "twins": {x: [*v[2:], F[x], L.get(x)] for x, v in best.items()}})
        if best: tab[c]["another record of the name exists"] += 1
        D = {x: v for x, v in best.items() if named(x)}
        if D:
            tab[c]["one of them names somebody"] += 1; v = min(D.values()); tab[c][f"best: {v[2]}, {v[3]}"] += 1
            for y in {(v[4], v[2], v[3]) for v in D.values()}: pairs[c][" | ".join(y)] += 1
        elif any(named(x, True) for x in best): tab[c]["one of them names somebody of the past only"] += 1
    for c in sorted(tab, key=lambda c: -tab[c]["cases"]):
        print("COUNTRY", c, dict(tab[c]), flush=True)
        for k, v in pairs[c].most_common(40): print("   ", c, v, k, flush=True)
    store.put(f"{OUT}/detail.json.gz", gzip.compress(json.dumps(det).encode())); print("records read", st["records read"], flush=True)
if __name__ == "__main__": main()
