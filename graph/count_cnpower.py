"""What we already hold on China's power stations that burn coal: counts only, writes nothing. 1 the national register of polluting sites (cnplant-v1): companies whose trade is thermal power, and how many of them stand in the group of a listed company (cnlisted-v1). 2 the footprint files of plantown-v1 (Climate TRACE): Chinese companies with coal-fired plants, and whether the names asked for (ASK, fingerprints) are among them."""
import collections, gzip, json, os, re, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from linekit import *
import groups
st = collections.Counter(); ASK = [x for x in (os.environ.get("ASK") or "").split(",") if x]; fp = lambda s: hashlib.sha256(s.encode()).hexdigest()[:12]
def rows(b, kind):
    for i in range(NS):
        d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l: yield json.loads(l)
canon = groups.load(); lead = lambda b: canon.get(b, b); T = {}; trades = collections.Counter()
for e in rows("cnplant-v1", "entities"):
    st["companies in the register of polluting sites"] += "ids" in e; a = str(e.get("activity") or ""); st[f"in {e.get('region')}"] += 1
    if re.search("火力发电|热电联产|44[1l]1|4412|热力生产|电力", a): trades[a[:20]] += 1
    if re.search("火力发电|热电联产|4411|4412", a): T[lead(e["bid"])] = a
st["with thermal power as their trade"] = len(T); print("trades", trades.most_common(12))
NM, UP = {}, collections.defaultdict(set)
for e in rows("cnlisted-v1", "entities"):
    if e["kind"] == "company": NM[lead(e["bid"])] = (e.get("name"), bool(e.get("listed")))
for l in rows("cnlisted-v1", "links"):
    if l.get("type") in ("parent_of", "controls") and str(l["from"]).startswith("co_") and not (l.get("share_pct") or 100) < 50: UP[lead(l["to"])].add(lead(l["from"]))
hit = collections.defaultdict(set)
for b in T:
    see, todo = {b}, [b]
    while todo:
        for p in UP.get(todo.pop(), ()):
            if p not in see: see.add(p); todo.append(p)
    for p in see:
        if NM.get(p, (0, 0))[1]: hit[p].add(b)
st["thermal power companies in a listed group"] = len(set().union(*hit.values())) if hit else 0; st["listed companies that own one"] = len(hit); sub = collections.Counter(p for s in UP.values() for p in s)
for n, h in enumerate(ASK, 1):
    B = [b for b, (x, _) in NM.items() if fp(x or "") == h]
    if B: print("ASKED", n, "listed company held:", NM[B[0]][1], "| companies of its group held:", sum(sub[b] for b in B), "| of them with a power generation name:", sum(bool(re.search("发电|热电|电厂|能源", NM.get(c, ("",))[0] or "")) for c, s in UP.items() if s & set(B)), "| plants from the register:", sum(len(hit.get(b, ())) for b in B))
F = {}
for h in range(64): F.update(json.loads(store.get(f"src/serve/esg/plantnames/{h:02x}.json") or b'{"firms":{}}')["firms"])
CN = {k: f for k, f in F.items() if k[:3] == "CN|" and any("oal-fired" in x["what"] for x in f["by"])}; st["Chinese companies with coal-fired plants in the footprint files, by name"] = len(CN)
for n, h in enumerate(ASK, 1):
    for k, f in F.items():
        if fp(k) == h: print("ASKED", n, "footprint held:", f.get("plants"), "plants, coal-fired", next((x["plants"] for x in f["by"] if "oal-fired" in x["what"]), 0), "year", f.get("year"))
P = {}
for h in range(256): P.update({b: f for b, f in json.loads(store.get(f"src/serve/esg/plants/{h:02x}.json") or b'{"firms":{}}')["firms"].items() if any("oal-fired" in x["what"] for x in f["by"])})
st["records with coal-fired plants in the footprint files"] = len(P); st["of them listed in China"] = sum(bool(NM.get(lead(b), (0, 0))[1]) for b in P)
for n, h in enumerate(ASK, 1):
    for b, (x, _) in NM.items():
        if fp(x or "") == h: print("ASKED", n, "its own record stands in the footprint files:", b in P or lead(b) in P)
print(dict(st), flush=True)
