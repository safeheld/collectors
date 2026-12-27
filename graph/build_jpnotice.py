"""jpnotice-v1: who represents Japanese companies today, as each company states it in the company profile on its own website (read by registers/asia_fetch.py). The National Tax Agency's register names every company and no person.
A page counts only when its company is found in that register: by the corporate number printed on the page, or by the full name together with the prefecture and city printed beside it, and only one company fits. Kept: company, web address, representative
directors with the day read. Prints counts only.   Usage: build_jpnotice.py [test]"""
import collections, gzip, json, os, re, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); R = []; OLD = str.maketrans("澤齋齊邊邉髙﨑濱國廣櫻壽德惠榮藏", "沢斎斉辺辺高崎浜国広桜寿徳恵栄蔵")
def rd(o): return [r for r in (json.loads(l) for l in gzip.decompress(store.get(o)).decode().split("\n") if l) if r.get("names")]
with ThreadPoolExecutor(8) as ex:
    for L in ex.map(rd, sorted(o for o, _ in store.ls("src/names/asia/read/jp/"))): R += L
key = lambda n: re.sub(r"[\s・.\-‐－ー&＆'’]", "", unicodedata.normalize("NFKC", n or "")).upper(); print("sites that name a company", len(R), flush=True)
NEED = {key(n) for r in R for n in r["names"]}; NUM = {r["num"] for r in R if r.get("num")}; AT = collections.defaultdict(list); BY = {}
def names(i):
    out = []; d = store.get(f"src/graph/jp-v1/entities/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"JP-CN:' not in x: continue
        e = json.loads(x); k = key(e.get("name")); n = e["ids"][0][6:]
        if k in NEED or n in NUM: out.append((k, e["bid"], n, (e.get("region") or "") + (e.get("city") or ""), not e.get("dissolved"), e["name"]))
    return out
with ThreadPoolExecutor(4) as ex:
    for L in ex.map(names, range(NS)):
        for k, b, n, at, live, nm in L: AT[k].append((b, n, at, live, nm)); BY[n] = (b, n, at, live, nm)
print("names needed", len(NEED), "names in the register", len(AT), flush=True)
W = writer("jpnotice-v1"); made, seen = set(), set()
for r in sorted(R, key=lambda r: r["d"]):
    hit = BY.get(r.get("num")); how = "number"
    if not hit:
        P = [unicodedata.normalize("NFKC", p) for p in r.get("places") or []]
        for n in r["names"][:5]:
            C = [c for c in AT.get(key(n), []) if c[3] and c[2] and any(p.startswith(unicodedata.normalize("NFKC", c[2])) or p.startswith(re.sub(r"^.{2,3}郡", "", c[2])) for p in P)]
            if len(C) == 1: hit = C[0]; how = "name and city"; break
            if len(C) > 1: st["several companies of the name in the city"] += 1; break
    if not hit: st["not found in the register with a second fact"] += 1; continue
    b, num, at, live, nm = hit
    if not live: st["the company is closed"] += 1; continue
    st["companies found by " + how] += 1; ev = {"src": "company-legal-notice", "url": r["u"], "seen": r["day"], "as_of": r["day"]}
    if b not in made: made.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"JP-CN:{num}"], "country": "JP", "website": r["d"], "ev": ev}); W.put("ids", b, {"id": f"JP-CN:{num}", "bid": b, "method": "official_id"})
    for n, post in r.get("people") or []:
        w = re.sub(r"\s+", "", n).translate(OLD); x = person_bid(f"JP-LOCAL:{b}|{w}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev}); st["people"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": post, "status": "active", "as_of": r["day"], "basis": "source_states", "conf": .85, "method": "company_states", "ev": ev}); st["posts"] += 1
    st["companies with a person named"] += bool(r.get("people"))
print(dict(st), flush=True)
if not TEST and len(made) < 5000: raise SystemExit("too few: nothing written")
W.close(dict(st))
