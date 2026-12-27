"""ukgaz-v1: companies of England and Wales, Scotland and Northern Ireland that are no longer on the live register and that no earlier copy of the register's own file held: named, with their number, in the Registrar's weekly lists in the
Gazettes since 2009 (Open Government Licence v3.0; registers/uk_gazette_law.py). Kept: number, last name, earlier names, day formed where the list shows it, first and last day a document was listed. The list does not say when a company was struck off,
so the record says only that it is not on the live register, and when it was last heard of. Prints counts only."""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter()
def lines(k):
    for l in gzip.decompress(store.get(k)).decode().split("\n"):
        if l: yield json.loads(l)
stamps = sorted({k.split("/")[2] for k, _ in store.ls("src/uk-ch/") if k.count("/") >= 3}); skip = set()
for k, _ in store.ls(f"src/uk-ch/{stamps[-1]}/"):
    if k.endswith(".jl.gz"): skip.update((r.get("num") or "").strip().upper() for r in lines(k))
assert len(skip) > 4_000_000; live = len(skip)
for i in range(NS):   # closed companies held already, from earlier copies of the register's file
    d = store.get(f"src/graph/ukgone-v1/ids/{i:03d}.jl.gz")
    skip.update(re.findall(r'"GB-CH:([A-Z0-9]+)"', gzip.decompress(d).decode()) if d else [])
print("on the live register", live, "closed and held already", len(skip) - live, flush=True); assert len(skip) - live > 4_000_000
W = writer("ukgaz-v1"); files = sorted(k for k, _ in store.ls("src/uk-gaz/") if "/week/" in k); print("weekly lists", len(files), flush=True)
if not TEST and len(files) < 700: raise SystemExit("too few weeks read: nothing written")
SHARE = 5
for part in range(SHARE):   # five passes, so that the names fit in memory
    C = {}
    for k in files:
        for r in lines(k):
            n = r["n"]
            if n in skip or sum(map(ord, n)) % SHARE != part: continue
            o = C.get(n)
            if o is None: o = C[n] = [r["name"], r["b"], r["a"], None, None]
            if r["b"] >= o[1]: o[0], o[1] = r["name"], r["b"]
            o[2] = min(o[2], r["a"])
            if "A1" in r["k"] and "ch" not in r: o[3] = min(o[3] or "9", r["k"]["A1"])
            if r.get("ch"): o[4] = (o[4] or []) + [r["ch"]]
    for n, (nm, b_, a_, born, ch) in C.items():
        if "/" in nm: nm = nm.split("/")[-1].strip()
        was = [x.split("/")[0].strip() for x in ch or []]; nm = clean(nm)
        if len(nm) < 2 or not re.search(r"[A-Z]", nm): st["no name"] += 1; continue
        b = company_bid("GB-CH", n); st["companies"] += 1; st["with the day they were formed"] += bool(born); st["with an earlier name"] += bool(was); st["last heard of in " + b_[:4]] += 1
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "former_names": [x for x in dict.fromkeys(was) if x and x != nm][:5], "ids": [f"GB-CH:{n}"], "country": "GB", "status": f"No longer on the live register (last document listed {b_})", "founded": born,
            "last_published": b_, "ev": {"src": "uk-gazette-company-law", "seen": DAY, "as_of": b_, "url": "https://www.thegazette.co.uk/browse-publications"}})); W.put("ids", b, {"id": f"GB-CH:{n}", "bid": b, "method": "official_id"})
    print("pass", part + 1, "companies", st["companies"], flush=True)
print(dict(sorted(st.items())))
if not TEST and st["companies"] < 500_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
