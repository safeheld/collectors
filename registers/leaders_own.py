"""Companies that say their own web address and that nobody is named behind yet, for leaders_batch.py, which reads who runs a company from its own site. One company a line; a site shared by more than three companies is left out.
Output src/names/leaders/firms/NN.jl.gz (40 parts, split by site, companies held in a register first). Prints counts only.   Usage: leaders_own.py part <job> <jobs> | merge   (each machine reads its share of the store, the last one puts the shares together)"""
import collections, gzip, hashlib, io, json, os, re, sys
from multiprocessing import get_context
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")]
from core import *
from build_sites import site
import numpy as np
PART = sys.argv[1:4] if sys.argv[1:2] == ["part"] else None; MERGE = sys.argv[1:2] == ["merge"]
CC = set((sys.argv[4:] if PART else sys.argv[2:] if MERGE else sys.argv[1:]) or "US AU CA NL IT SE CH BE IE SG HK IL NZ ZA IN AE MY AT FI PT HU LU MT CY LT SI HR GR PH TH ID MX CL PE JP KR QA SA KW".split())
key = lambda b: (int(b[3:19], 16) & ~3)
def named():
    A = []
    for j in range(16):
        z = np.load(io.BytesIO(store.get(f"src/graph/named/live/{j:02d}.npz"))); A.append(z["k"][(z["d"] & 3) > 0])
    return np.concatenate(A)
def read(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"website"' not in x or '"kind":"company"' not in x or '"historic":true' in x: continue
        try: e = json.loads(x)
        except ValueError: continue
        c = str(e.get("country") or "")[:2].upper()
        if c not in CC or e.get("one_person") or int(e.get("outlets") or 1) > 3 or re.search(r"dissol|closed|removed|ceased|terminat|struck|inactive", str(e.get("status") or "").lower()): continue
        k = np.uint64(key(e["bid"])); p = np.searchsorted(NAMED, k)   # a plain Python number would turn the whole list of 67 million into another kind at every question: 200 minutes lost twice on 28 December 2026
        if p < len(NAMED) and NAMED[p] == k: continue
        for u in (e["website"] if isinstance(e.get("website"), list) else [e.get("website")])[:1]:
            s = site(u); n = (e.get("ids") or [None])[0]
            if s and e.get("name"): out.append((s, e["bid"], e["name"], c, n.split(":", 1)[1] if n else None, e.get("city"), 0 if n else 1))
    return b, out
if __name__ == "__main__" and PART:
    NAMED = named(); print("companies with a person already", len(NAMED), flush=True); j, n = int(PART[1]), int(PART[2])
    B = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}); T = [(b, i) for b in B for i in range(NS)][j::n]; C = collections.Counter(); O = []
    with get_context("fork").Pool(4) as pool:
        for q, (b, L) in enumerate(pool.imap_unordered(read, T, chunksize=4)):
            O += L; C[b] += len(L)
            if q % 500 == 499: print(q + 1, "of", len(T), len(O), flush=True)
    store.put(f"src/names/leaders/own/{j:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode())); print("part", j, "companies with a website and nobody named", len(O), C.most_common(10), flush=True)
elif __name__ == "__main__" and MERGE:
    S = collections.defaultdict(dict); L_ = collections.Counter(); K = sorted(k for k, _ in store.ls("src/names/leaders/own/")); print("parts", len(K), flush=True)
    for k in K:
        for l in gzip.decompress(store.get(k)).decode().split("\n"):
            if not l: continue
            s, *r = json.loads(l)
            if len(S[s]) < 5: S[s][r[0]] = r
    O = collections.defaultdict(list); reg = 0
    for s, R in S.items():
        if not R or len(R) > 3: continue
        for bid, name, c, num, town, w in R.values(): O[int(hashlib.sha1(s.encode()).hexdigest()[:8], 16) % 40].append((w, json.dumps({k: v for k, v in {"id": bid, "name": name, "country": c, "site": s, "number": num, "town": town}.items() if v}, ensure_ascii=False))); L_[c] += 1; reg += w == 0
    for k in range(40): store.put(f"src/names/leaders/firms/{k:02d}.jl.gz", gzip.compress("\n".join(x for _, x in sorted(O[k], key=lambda t: t[0])).encode()))
    print("websites", len(S), "companies to read", sum(map(len, O.values())), "held in a register", reg, "by country", L_.most_common(40), flush=True)
