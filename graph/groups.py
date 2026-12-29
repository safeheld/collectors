"""Which records are the same company: union of the same_as links made on official numbers, plus partial owner records whose
legal name belongs to exactly one registered company in that country. Returns {record id: leading record id}."""
import gzip, json, collections, re
from array import array
from bisect import bisect_left
try: import numpy as np
except ImportError:   # some jobs run on a bare machine
    import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "numpy"], check=True); import importlib, site; site.addsitedir(site.getusersitepackages()); importlib.invalidate_caches(); import numpy as np   # a folder made after the start is not looked in by itself
from core import store, NS, shard
KIDS = collections.Counter()
STRONG = {"lei_registry_number", "country+full_name_unique_on_the_uk_register", "country+registration_number", "country+registry_number", "official_id_crossref", "us_legal_name+formation_state", "us_legal_name+zip", "us_legal_name+town+state", "us_legal_name+state_register", "us_legal_name+head_office_zip", "us_legal_name+head_office_town", "usorg_lei+name", "usorg_sec_number+name", "usorg_npi+name", "usorg_uei+name", "thin_legal_name+postcode", "thin_legal_name+town", "country+legal_name+postcode", "country+exact_legal_name+postcode", "country+unique_legal_name", "icij_same_company", "name+state+town", "only bank of the name in the state", "country+legal_name_unique"}
PLACE = {"place_name+postcode", "place_name+town", "place_full_legal_name"}   # a place of business and the company behind it: the place never leads
STUB = {"country+exact_legal_name_unique", "country+web_domain_name_unique"} | PLACE
BUILDS = ("uk-v1", "uk-hmrc-v1", "resolve-v1", "resolve-people-v1", "resolve-foreign-v1", "resolve-us-v1", "resolve-lei-v1", "resolve-abroad-v1", "es-v1", "sec-v1", "contracts-v1", "usown-v1", "usmore-v1", "de-v1", "icij-v1", "usx-v1", "charity-v1", "reg3-v1", "mx-psm-v1", "usbank-v1", "resolve-usnum-v1", "resolve-kr-v1", "resolve-leidup-v1", "resolve-seclei-v1", "resolve-ushq-v1", "resolve-thin-v1", "resolve-usorg-v1", "resolve-conduct-v1", "resolve-places-v1", "us5500-v1", "itrui-v1", "frforeign-v1", "usabroad-v1", "cnlisted-v1", "resolve-hr-v1", "itpa-v1", "torlobby-v1", "bclobby-v1", "usfunds-v1", "escat-v1", "nlcare-v1", "atpublic-v1")   # the builds that write same_as
class Canon:   # record id -> leading record id, in sorted lists of numbers: a dictionary of forty million names no longer fits beside the work (26 December 2026)
    def __init__(self, maps, rest): self.m, self.rest = maps, rest
    def get(self, x, d=None):
        m = self.m.get(x[:3]) if x else None
        if m is None: return self.rest.get(x, d) if x else d
        try: k = int(x[3:], 16)
        except ValueError: return self.rest.get(x, d)
        i = bisect_left(m[0], k); return f"{x[:3]}{m[1][i]:016x}" if i < len(m[0]) and m[0][i] == k else self.rest.get(x, d) if self.rest else d
    def __contains__(self, x): return self.get(x) is not None
    def __getitem__(self, x):
        y = self.get(x)
        if y is None: raise KeyError(x)
        return y
    def __len__(self): return sum(len(k) for k, _ in self.m.values()) + len(self.rest)
    def items(self):
        for p, (K, L) in self.m.items():
            for k, l in zip(K, L): yield f"{p}{k:016x}", f"{p}{l:016x}"
        yield from self.rest.items()
    def arrays(self, p="co_"):   # record numbers and the numbers of their leading records, as numpy lists
        K, L = self.m.get(p, (array("Q"), array("Q"))); return np.frombuffer(K, "u8") if len(K) else np.zeros(0, "u8"), np.frombuffer(L, "u8") if len(L) else np.zeros(0, "u8")
ROW = re.compile(r'^\{"from": ?"([a-z]{2}_)([0-9a-f]{16})", ?"to": ?"([a-z]{2}_)([0-9a-f]{16})", ?"type": ?"same_as"[^\n]*?"method": ?"([^"\n]*)"', re.M)
WEIGHT = {**{m: 2 if m in ("lei_registry_number", "country+registration_number", "us_legal_name+formation_state") else 1 for m in STRONG}, **{m: 0 if m in PLACE else 3 for m in STUB}}; MN = {m: i for i, m in enumerate(sorted(WEIGHT))}; MW = [WEIGHT[m] for m in sorted(WEIGHT)]; MS = [m in STUB for m in sorted(WEIGHT)]
def _file(t):   # one file of links: the pairs that say "the same company", as numbers
    b, i = t; d = store.get(f"src/graph/{b}/links/{i:03d}.jl.gz"); kids = collections.Counter(); P = collections.defaultdict(lambda: ([], [], [])); odd = []
    if not d: return kids, {}, odd
    t = gzip.decompress(d).decode()
    if b == "uk-v1":   # how many companies each group parent stands over: used to rank search results
        for line in t.split("\n"):
            if '"type":"ultimate_parent_of"' in line:
                l = json.loads(line)
                if shard(l["from"]) == i: kids[l["from"]] += 1
    n = 0; want = sum('"same_as"' in x for x in t.split("\n")) if '"same_as"' in t else 0
    if want:
        R = ROW.findall(t); n = len(R)
        if n != want:   # a build that writes its lines in another order: line by line
            R = []
            for line in t.split("\n"):
                if '"same_as"' not in line or b == "uk-v1" and '"type":"ultimate_parent_of"' in line: continue
                try: l = json.loads(line)
                except ValueError: continue
                f, o, m = l.get("from"), l.get("to"), l.get("method")
                if f and o: R.append((f[:3], f[3:], o[:3], o[3:], m or ""))
        for p, f, q, o, m in R:
            j = MN.get(m)
            if j is None: continue
            if p != q or len(f) != 16 or len(o) != 16 or p not in ("co_", "pe_"): odd.append((p + f, q + o, j)); continue
            a = P[p]; a[0].append(f); a[1].append(o); a[2].append(j)
    num = lambda L: np.frombuffer(bytes.fromhex("".join(L)), ">u8").astype("u8")
    return kids, {p: (num(a[0]), num(a[1]), np.array(a[2], "u1")) for p, a in P.items()}, odd
def _join(n, a, b, p=None):   # which nodes hang together: every node ends with the smallest number of its group
    p = np.arange(n, dtype=np.int64) if p is None else p
    while len(a):
        x, y = p[a], p[b]; m = x != y; a, b, x, y = a[m], b[m], x[m], y[m]
        if not len(a): break
        np.minimum.at(p, np.maximum(x, y), np.minimum(x, y))
        while True:
            q = p[p]
            if (q == p).all(): break
            p = q
    return p
def load(skip=()):
    from multiprocessing import get_context
    A, odd = collections.defaultdict(list), []; KIDS.clear()
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for kids, P, o in pool.imap_unordered(_file, [(b, i) for b in BUILDS if b not in skip for i in range(NS)], chunksize=4):
            KIDS.update(kids); odd += o
            for p, x in P.items(): A[p].append(x)
    if len(odd) > 200_000: raise SystemExit(f"{len(odd)} joins between records of different kinds: not expected")
    maps, total, groups_, big = {}, 0, 0, []; W, S = np.array(MW, "i8"), np.array(MS, bool)
    for p in sorted(A):
        F, T, M = (np.concatenate([x[k] for x in A[p]]) for k in range(3)); A[p] = None; ids = np.unique(np.concatenate([F, T])); f, t = np.searchsorted(ids, F), np.searchsorted(ids, T); del F, T; n = len(ids); s = S[M]; w = W[M]
        seen = np.zeros(n, bool); seen[f[~s]] = True; seen[t[~s]] = True; root = _join(n, f[~s], t[~s])
        use = s & ~seen[f]; root = _join(n, f[use], t[use], root); total += int((~s).sum() + use.sum())   # a name only speaks for a record its number has not already placed: Zurich Insurance Group is not Zurich Insurance Company
        on = ~s | use; score = np.bincount(t[on], weights=w[on], minlength=n).astype("i8"); there = seen.copy(); there[f[use]] = True; there[t[use]] = True; del f, t, M, s, w, on, use, seen   # the "to" end is the register's own record
        if p == "co_" and KIDS:   # of two that stand equal, the one with companies under it leads: Walmart Inc., not its registration as a foreign company in Virginia
            kk = np.fromiter((int(x[3:], 16) for x in KIDS if x[:3] == "co_"), "u8"); kv = np.fromiter((min(v, 999) for x, v in KIDS.items() if x[:3] == "co_"), "i8"); at = np.minimum(np.searchsorted(ids, kk), n - 1); ok = ids[at] == kk; score *= 1000; score[at[ok]] += kv[ok]
        o = np.lexsort((np.arange(n), score, root)); r = root[o]; last = np.ones(n, bool); last[:-1] = r[1:] != r[:-1]; lead = np.zeros(n, np.int64); lead[r[last]] = o[last]; L = ids[lead[root]]; size = np.bincount(root[there], minlength=1); groups_ += int((size > 0).sum())
        for g in np.argsort(size)[::-1][:12]:
            if size[g]: big.append((int(size[g]), f"{p}{int(ids[lead[g]]):016x}"))
        K, L = ids[there], L[there]; k, l = array("Q"), array("Q"); k.frombytes(K.tobytes()); l.frombytes(L.tobytes()); maps[p] = (k, l); del ids, root, score, lead, K, L, there, o, r, last
    rest = {}
    if odd: rest = _odd(odd, Canon(maps, {}))
    canon = Canon(maps, rest); print("groups", groups_, "records", len(canon), "links", total, "largest", sorted(big, reverse=True)[:12], flush=True); return canon
def _odd(odd, canon):   # joins between ids of different kinds: a handful, by hand
    par = {}
    def find(x):
        while par.get(x, x) != x: x = par[x]
        return x
    for f, t, j in odd:
        a, c = find(canon.get(f, f)), find(canon.get(t, t))
        if a != c: par[a] = c
    return {x: find(canon.get(x, x)) for f, t, _ in odd for x in (f, t)}
