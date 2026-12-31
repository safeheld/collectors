"""How far our shipment records reach the makers named in forced labour lists: which companies bought from a maker on the Uyghur Forced Labor Prevention Act Entity List or under a US customs order. Counts only; the pairs go to src/serve/family/behind.json.gz for our own tests."""
import collections, gzip, json, os, re, sys, unicodedata
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
FORM = set("CO LTD LIMITED INC CORP CORPORATION COMPANY LLC GMBH SA SAS SRL PTE PVT PRIVATE PLC AG DOO CV DE THE AND GROUP".split()) - {"GROUP"}
def ks(n): return frozenset(w for w in re.findall(r"[A-Z0-9]+", "".join(c for c in unicodedata.normalize("NFKD", str(n)) if not unicodedata.combining(c)).upper().replace(".", "")) if w not in FORM)
N = {}
for l in gzip.decompress(store.get("src/serve/sanctions/index.jl.gz")).decode().split("\n"):
    if '"UFLPA"' in l:
        r = json.loads(l)
        for n in [r["n"], *r["a"]]:
            if len(ks(n)) >= 2: N[ks(n)] = "UFLPA"
for r in json.loads(store.get("src/watchlists/import_bans.json"))["rows"]:
    for n in r["n"]:
        if len(ks(n)) >= 2: N.setdefault(ks(n), "ORDER")
B = sys.argv[1:]; P = {}; print("names", len(N), "batches", B, flush=True)
def lines(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def find(t):
    out = []
    for l in lines(t[0], "entities", t[1]):
        if not l or '"kind":"person"' in l: continue
        e = json.loads(l); w = N.get(ks(e.get("name") or ""))
        if w: out.append((e["bid"], e["name"], e.get("country"), w))
    return out
def ln(t):
    out = []
    for l in lines(t[0], "links", t[1]):
        if '"shipped_to"' not in l and '"buys_from"' not in l: continue
        x = json.loads(l)
        if x["from"] in P or x["to"] in P: out.append((x["from"], x["to"], x["type"], (x.get("ev") or {}).get("src")))
    return out
T = [(b, i) for b in B for i in range(NS)]
with get_context("fork").Pool(4) as p:
    for o in p.imap_unordered(find, T, chunksize=4):
        for b, n, c, w in o: P[b] = (n, c, w)
print("records that carry a listed name", len(P), dict(collections.Counter((v[1], v[2]) for v in P.values()).most_common(12)), flush=True); R = set()
with get_context("fork").Pool(4) as p:
    for o in p.imap_unordered(ln, T, chunksize=4): R.update(o)
print("shipment links", len(R), "of makers", len({y for r in R for y in r[:2] if y in P}), "buyers", len({y for r in R for y in r[:2] if y not in P}), dict(collections.Counter(r[3] for r in R)), flush=True)
store.put("src/serve/family/behind.json.gz", gzip.compress(json.dumps({"p": P, "r": sorted(R, key=str)}).encode()))
