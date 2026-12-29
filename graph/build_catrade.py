"""ca-trade-v1: what each major importer into Canada brings in and from which countries, 2012 on (see trade/canada_importers.py). Innovation, Science and Economic Development Canada, Canadian Importers Database: https://open.canada.ca/data/en/dataset/e5eae1d4-687c-4db2-9273-a8d2d711144c
Licence: Open Government Licence - Canada (business use allowed, source named). The list holds the importers that together make up to 80% of the imports of a product, so a blank is not proof. It gives no value and does not name the foreign seller.
An importer placed in Canada is joined to the federal register only when exactly one registered company carries its legal name. A name whose one match is closed, while the importer was listed in the last two years, stays its own record. So do importers placed in the United States.
"lines" counts the lines published (one a year for each product and country): it is not a number of shipments. Goods that came back to Canada have no origin. Names without a sign of a firm are left out. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
import country_names; from firmname import firm; from legalname import legal, words
SRC = "ca-importers-database"; URL = "https://open.canada.ca/data/en/dataset/e5eae1d4-687c-4db2-9273-a8d2d711144c"; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); T = {}; strange = set()
def key(n):   # the name without its form, the form, and the first word, so that "O International" is never "A&O International"
    k, f = legal("CA", n); w = [x for x in words(n) if x != "THE"]; return (k, w[0] if w else ""), f
def scan(i):   # the companies of the federal register whose name is wanted
    out = []; d = store.get(f"src/graph/ca-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if line:
            e = json.loads(line); k, f = key(e.get("name"))
            if k in WANT: out.append((k, f, e["bid"], str(e.get("status") or "").lower().startswith("active")))
    return out
def find(o, f):   # the one registered company of that name and form, or None. A form that was not written, or that the register does not write, may be missing on one side only
    if not o: return None
    s = o.get(f, set()) if f and f in o else o[None] if f and set(o) == {None} else set().union(*o.values()) if not f else set()
    return next(iter(s)) if len(s) == 1 else None
keys = sorted(k for k, _ in store.ls("oe/ca-importers-") if re.fullmatch(r"oe/ca-importers-20\d\d\.jl\.gz", k)); assert keys, "no year is held"
for k in keys:
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if not line: continue
        r = json.loads(line); n = r["name"]; y = r["year"]; st["importer and country lines"] += 1
        if not firm(n): st["may be a private person: left out"] += 1; continue
        t = T.setdefault((" ".join(words(n)), r.get("province") or "", r.get("country") or ""), {"name": n, "last": 0, "city": None, "y": set(), "p": collections.Counter(), "pl": {}, "h": collections.defaultdict(set), "o": collections.Counter()})
        if y >= t["last"]: t["name"], t["last"], t["city"] = n, y, r.get("city") or t["city"]
        t["y"].add(y); m = len(r["hs6"])
        if r["from"].startswith("Re-Imports"): st["goods that came back to Canada: no origin"] += 1
        else:
            c = country_names.code(r["from"])
            if c: t["o"][c] += m
            else: st["country not known"] += 1; strange.add(r["from"])
        for h in r["hs6"]: t["p"][h] += 1; t["pl"][h] = max(y, t["pl"].get(h, 0))
years = sorted({y for t in T.values() for y in t["y"]}); last = years[-1]; print("years", years, "importers", len(T), "country names not known", sorted(strange)[:20], flush=True)
WANT = {key(t["name"])[0] for (_, _, c), t in T.items() if c == "CA"}; WANT = {k for k in WANT if len(k[0]) >= 4}
reg = collections.defaultdict(dict); live = {}
with get_context("fork").Pool(4) as pool:
    for o in pool.imap_unordered(scan, range(NS)):
        for k, f, b, a in o: reg[k].setdefault(f, set()).add(b); live[b] = a
if len(live) < 1000 and len(WANT) > 20_000: raise SystemExit(f"only {len(live)} names of the register read: nothing written")
D = json.loads(store.get("src/ref/hs4.json") or b"{}"); W = Writer("ca-trade-v1", ["entities", "links"]); G = {}
for (w, prov, c), t in T.items():
    b = None
    if c == "CA":
        k, f = key(t["name"]); o = reg.get(k); b = find(o, f)
        if b and not live[b] and t["last"] >= last - 1: b = None; st["the one match is closed: own record"] += 1
        elif o and not b: st["more than one match, or another legal form: own record"] += 1
    if b: how, cf = "unique_legal_name", 0.88; st["joined"] += 1
    else:
        b, how, cf = company_bid("CA-IMPORTER", f"{prov}|{w}"), "own_record", 1.0; st["own_record"] += 1
        W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": t["name"], "country": c or None, "region": prov or None, "city": t["city"], "identity": "unresolved", "ev": {"src": SRC, "seen": str(t["last"]), "url": URL}}.items() if v})
    g = G.setdefault(b, {"y": set(), "p": collections.Counter(), "pl": {}, "o": collections.Counter(), "how": how, "cf": cf}); g["y"] |= t["y"]; g["p"] += t["p"]; g["o"] += t["o"]
    for h, y in t["pl"].items(): g["pl"][h] = max(y, g["pl"].get(h, 0))
for b, g in G.items():
    H = collections.defaultdict(list)   # the products are given at six digits; they are shown under their heading of four, which has a name
    for h in g["p"]: H[h[:4]].append(h)
    n = {h: sum(g["p"][x] for x in v) for h, v in H.items()}; at = {h: max(g["pl"][x] for x in v) for h, v in H.items()}; top = sorted(H, key=lambda h: (-(at[h] >= last - 1), -n[h], h))[:15]
    W.put("links", b, {"from": b, "to": b, "type": "goods_trade", "flow": "import", "from_date": str(min(g["y"])), "to_date": str(max(g["y"])), "years": len(g["y"]), "lines": sum(g["p"].values()), "status": "active" if max(g["y"]) >= last - 1 else "ended", "product_lines": len(g["p"]),
                       "products": [{"hs4": h, "name": (D.get(h) or "")[:110], "hs6": sorted(H[h], key=lambda x: (-g["p"][x], x))[:8], "lines": n[h], "last": str(at[h])} for h in top], "origins": [{"country": c, "lines": v} for c, v in g["o"].most_common(8)],
                       "basis": "source_states" if g["how"] == "own_record" else "buckingham_infers", "conf": g["cf"], "method": g["how"], "ev": {"src": SRC, "seen": DAY, "url": URL}}); st["companies"] += 1
print("canada", dict(st), flush=True); W.close(dict(st))
