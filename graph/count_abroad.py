"""How many companies of one country can be seen from outside it: companies named in other countries' records, those whose directors or owners are named anywhere, those that own a company abroad, and how many of those companies abroad name
their directors. Counts only, nothing is written.   Usage: count_abroad.py CN"""
import collections, gzip, json, os, re, sys
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
C = sys.argv[1]; OUT = ("br-one-", "au-one-", "ru-one-", "ua-one-", "cz-one-", "sk-one-", "ro-one-", "dk-one-", "usppp-", "usloans-", "fr-full-", "resolve-", "places-", "usorg-"); OWN = {"controls", "holds_shares", "beneficial_owner_of", "parent_of", "ultimate_parent_of"}; num = lambda b: int(b[3:], 16)
def read(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def ents(t):
    out = []
    for l in read(t[0], "entities", t[1]):
        if f'"country":"{C}"' in l and '"kind":"company"' in l: out.append(num(json.loads(l)["bid"]))
    return t[0], np.array(out, dtype=np.uint64)
def hit(x): return NEED[min(np.searchsorted(NEED, x), len(NEED) - 1)] == x
def links(t):
    own, off, sub, pof = set(), set(), {}, set()
    for l in read(t[0], "links", t[1]):
        if not l or not re.search(r'"type":"(officer_of|controls|holds_shares|beneficial_owner_of|parent_of|ultimate_parent_of)"', l): continue
        r = json.loads(l); a, b = r.get("from") or "", r.get("to") or ""   # some link files leave a side empty when the name could not be placed
        if not b.startswith("co_"): continue
        y = num(b)
        if r["type"] == "officer_of": pof.add(y); hit(np.uint64(y)) and off.add(y)
        elif r["type"] in OWN:
            if hit(np.uint64(y)): own.add(y)
            if a.startswith("co_") and hit(np.uint64(num(a))) and not hit(np.uint64(y)): sub.setdefault(num(a), set()).add(y)
    return own, off, sub, np.array(sorted(pof), dtype=np.uint64)
if __name__ == "__main__":
    builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}); builds = [b for b in builds if not b.startswith(OUT)]; T = [(b, i) for b in builds for i in range(NS)]
    by = collections.Counter(); E = []
    with get_context("fork").Pool(4, maxtasksperchild=60) as p:
        for b, x in p.imap_unordered(ents, T, chunksize=8): by[b] += len(x); E.append(x)
    NEED = np.unique(np.concatenate(E)); print(C, "companies named", len(NEED), "by source", by.most_common(25), flush=True)
    own, off, sub, P = set(), set(), {}, []
    with get_context("fork").Pool(4, maxtasksperchild=60) as p:
        for a, b, c, d in p.imap_unordered(links, T, chunksize=8):
            own |= a; off |= b; P.append(d)
            for k, v in c.items(): sub.setdefault(k, set()).update(v)
    P = np.unique(np.concatenate(P)); S = {y for v in sub.values() for y in v}; named = {y for y in S if P[min(np.searchsorted(P, np.uint64(y)), len(P) - 1)] == y}
    print("with an owner named", len(own), "| with a director named", len(off), "| either", len(own | off), "| that own a company abroad", len(sub), "| companies abroad they own", len(S), "| of those with directors named", len(named), "| parents reached through named directors abroad", sum(bool(v & named) for v in sub.values()))
    print("parents or companies with a person or owner reached in any of these ways", len(own | off | {k for k, v in sub.items() if v & named}))
