"""Which companies in the registers have, among their directors and owners, close family of a person on a sanctions list (whole name and birth month the same). Prints counts only; the pairs go to src/serve/family/companies.json.gz for our own look."""
import collections, gzip, json, os, re, sys, unicodedata
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
J = json.loads(gzip.decompress(store.get("src/serve/family/listed.json.gz"))); T = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "PROF"}
kp = lambda n: " ".join(sorted(w for w in re.findall(r"[A-Z]+", "".join(c for c in unicodedata.normalize("NFKD", str(n)) if not unicodedata.combining(c)).upper().replace("'", "").replace("’", "").replace("-", " ")) if w not in T))
M = collections.defaultdict(set)
for x in J["rows"]:
    if x["d"]:
        for k in [x["k"], *x["a"]]: M[k].add(x["d"][:7])
B = ["uk-v1", "fr-v1", "cz-v1", "lv-v1", "no-v1", "ro-v1", "ee-v1", "sk-v1", "fi-v1", "ukofficers-v1"]; P = {}
def lines(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def find(t):
    out = []
    for l in lines(t[0], "entities", t[1]):
        if '"kind":"person"' not in l: continue
        e = json.loads(l); b = birth7(e.get("birth")) or ""; k = kp(e.get("name"))
        if len(b) == 7 and b in M.get(k, ()): out.append((e["bid"], e["name"], b))
    return out
def roles(t):
    out = []
    for l in lines(t[0], "links", t[1]):
        p = l.find('"from":"pe_')
        if p < 0 or l[p + 8:p + 27] not in P: continue
        x = json.loads(l)
        if x.get("type") in ("officer_of", "controls", "beneficial_owner_of") and str(x.get("to"))[:3] == "co_": out.append((x["from"], x["to"], x["type"], x.get("status")))
    return out
with get_context("fork").Pool(4) as p:
    for o in p.imap_unordered(find, [(b, i) for b in B for i in range(NS)], chunksize=2):
        for bid, n, b in o: P[bid] = (n, b)
print("people", len(P), flush=True); R = set()
with get_context("fork").Pool(4) as p:
    for o in p.imap_unordered(roles, [(b, i) for b in B for i in range(NS)], chunksize=2): R.update(o)
live = [r for r in R if r[3] not in ("ended", "historic")]; print("ties to companies", len(R), "current", len(live), "companies", len({r[1] for r in live}), "people with one", len({r[0] for r in live}), dict(collections.Counter(r[2] for r in live)), flush=True)
store.put("src/serve/family/companies.json.gz", gzip.compress(json.dumps([[*P[a], b, t, s] for a, b, t, s in sorted(R)]).encode()))
