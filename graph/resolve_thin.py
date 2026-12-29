"""resolve-thin-v1: a record from a source that gives a company no number of its own (organisations put together from public filings, open maps, licence lists, contract lists, notices), or known only by its LEI, tied to the same company's record in a register.
Joined only where ALL of these hold: the legal name is the same word for word and so is the legal form ("Inc" is not "LLC"); the country is the same; the postcode is the same, or the town is (in the United States and Canada with its state or province);
exactly one company in that register has that name at that place; neither record is marked closed; and the two do not already stand with two different numbers of one register. Never on a name alone, never a person: a name without a legal form counts only where a word says it is an organisation.
Buckingham inference, labelled as such. Prints counts only.
Usage: resolve_thin.py [count | sample]     count: writes nothing. sample: counts, and keeps 400 joins chosen at random in our own closed storage (src/check/) to be checked by hand."""
import collections, gzip, hashlib, io, json, os, re, sys
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; from thinkit import *
MODE = sys.argv[1] if len(sys.argv) > 1 else ""; assert MODE in ("", "count", "sample"); DAY = time.strftime("%Y-%m-%d"); TMP = "/tmp/resolve-thin"; PARTS = 12
LANDS = {"US", "CA", "GB", "DE", "JP", "AU", "NL", "CH"}; h64 = lambda s: int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdr[ae]w|merged|cancel|delinq|revok|void|expired|struck|removed|closed|ceased|liquidat|deleted|bankrupt|wound|retired|lapsed|no longer|noncompl|failed", re.I)
SKIP = re.compile(r"resolve-|[a-z]{2}-one-|[a-z]{2}-trader-|usshops|mxshops|krshops|krsell|udyam|coshops|exposure|news|address-")   # builds that hold no company records of their own, or one-person businesses
NOTHIN = re.compile(r"sanctions-|pep-|icij-|ofacwho|failed-|us-excluded|us-health-excluded")   # being on such a list is a grave statement: never tied by name and place here
LOOSE = re.compile(r"US-(NPI|DOT|UEI|FRN|PPP|SBA|MC|EPA|RCRA|CMS)|CA-BN|AU-ABN")   # one company may hold several of these numbers: two of them do not prove two companies
OTHER = {"SEC-CIK": "US", "LEI": None}; NOREG = re.compile(r"SANCTION|SEC-FUND|US-PPP|US-SBA")
ROW = np.dtype([("k", "u8"), ("b", "u8"), ("r", "u2"), ("f", "u1"), ("w", "u2")])   # key, record, register or source, marks, build
THIN, SHUT, TOWN, LEI = 1, 2, 4, 8
def code(s): return h64("reg:" + s) & 0xFFFF
CT = re.compile(r'"country": ?"([A-Z]{2})')
def scan(t):
    b, i, w = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); rows, regs, names_, st = [], [], {}, collections.Counter()
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        m = CT.search(line)
        if not m or m[1] not in LANDS or '"one_person"' in line or '"historic"' in line: continue
        e = json.loads(line)
        if e.get("kind") != "company": continue
        c = m[1]; st["records read"] += 1; ids = [str(x).partition(":")[0] for x in e.get("ids") or []]; src = (e.get("ev") or {}).get("src") or b; un = e.get("identity") == "unresolved"
        R = {x if x in OTHER else re.sub(r"^(US-[A-Z]{2})-SOS$", r"\1", x) for x in ids if (x.startswith(c + "-") or x in OTHER) and not NOREG.match(x)} if not un else set(); only = R == {"LEI"}; thin = (only or un or not ids) and not NOTHIN.match(b)
        if not R and not thin: continue
        bid = int(e["bid"][3:], 16)
        for x in R: q = code(x); names_[q] = x; regs.append((bid, q, 0 if LOOSE.match(x) else 1))
        z, t_, s = place(c, e)
        if not z and not (t_ and (s or c not in STATES)): continue
        N = {body(c, e[y]) for y in ("name", "name_local") if e.get(y)} - {None}
        if not N: continue
        shut = SHUT if DEAD.search(str(e.get("status") or "")) or e.get("ended") or e.get("dissolved") else 0; st["with a place, " + ("LEI only" if only else "no number" if thin else "in a register")] += 1; q = code("src:" + src); names_[q] = src
        for n, f in N:
            K = [(h64(f"{c}|{n}|{f}|z{z}"), 0)] * bool(z) + [(h64(f"{c}|{n}|{f}|{s}|t{t_}"), TOWN)] * bool(t_ and (s or c not in STATES) and f != "-")   # a name without a legal form needs the postcode
            for k, how in K:
                if thin: rows.append((k, bid, q, THIN | shut | how | (LEI if only else 0), w))
                for x in R: rows.append((k, bid, code(x), shut | how, w))
    out = []
    if rows:
        a = np.unique(np.array(rows, dtype=ROW)); p = (a["k"] % PARTS).astype(int)
        for j in range(PARTS):
            x = a[p == j]
            if len(x):
                with open(f"{TMP}/{os.getpid()}-{j:02d}.bin", "ab") as fh: fh.write(x.tobytes())
    if regs:
        with open(f"{TMP}/{os.getpid()}-regs.bin", "ab") as fh: fh.write(np.unique(np.array(regs, dtype=[("b", "u8"), ("r", "u2"), ("s", "u1")])).tobytes())
    return names_, st
def pairs(a, lead):   # one part: every record without a number against the registers, whole arrays at a time
    st = collections.Counter(); a = np.unique(a); L = lead(a["b"]); thin = (a["f"] & THIN) > 0; g = a[~thin]; gl = L[~thin]; o = np.lexsort((g["b"], gl, g["r"], g["k"])); g, gl = g[o], gl[o]
    new = np.ones(len(g), bool); new[1:] = (g["k"][1:] != g["k"][:-1]) | (g["r"][1:] != g["r"][:-1]); at = np.nonzero(new)[0]; other = np.zeros(len(g), int); other[1:] = ~new[1:] & (gl[1:] != gl[:-1]); many = np.add.reduceat(other, at) > 0 if len(at) else np.zeros(0, bool); shut = np.maximum.reduceat((g["f"] & SHUT) > 0, at) if len(at) else many
    st["name and place of several companies in one register: left apart"] += int(many.sum()); st["register entries marked closed: never joined to"] += int((shut & ~many).sum()); G = g[at[~many & ~shut]]; GL = gl[at[~many & ~shut]]
    t, tl = a[thin], L[thin]; ok = (t["f"] & SHUT) == 0; t, tl = t[ok], tl[ok]; o = np.lexsort((tl, t["k"])); t, tl = t[o], tl[o]
    le = (t["f"] & LEI) > 0; x, xl = t["k"][le], tl[le]; twice = np.unique(x[1:][(x[1:] == x[:-1]) & (xl[1:] != xl[:-1])]) if len(x) > 1 else x[:0]; bad = le & np.isin(t["k"], twice); st["one name and place of two LEIs: left apart"] += int(bad.sum()); t, tl = t[~bad], tl[~bad]
    lo, hi = np.searchsorted(G["k"], t["k"], "left"), np.searchsorted(G["k"], t["k"], "right"); n = hi - lo; I = np.repeat(np.arange(len(t)), n); J = np.arange(len(I)) - np.repeat(np.cumsum(n) - n, n) + np.repeat(lo, n)
    keep = (t["b"][I] != G["b"][J]) & ~(((t["f"][I] & LEI) > 0) & (G["r"][J] == code("LEI"))); I, J = I[keep], J[keep]; st["records without a number that fit one company in a register"] += len(np.unique(t["b"][I])); same = tl[I] == GL[J]; st["pairs joined already"] += int(same.sum()); I, J = I[~same], J[~same]
    out = np.zeros(len(I), dtype=[("t", "u8"), ("g", "u8"), ("src", "u2"), ("r", "u2"), ("f", "u1"), ("tw", "u2"), ("gw", "u2")]); out["t"], out["g"], out["src"], out["r"], out["f"], out["tw"], out["gw"] = t["b"][I], G["b"][J], t["r"][I], G["r"][J], t["f"][I], t["w"][I], G["w"][J]; return out, st
def main():
    os.makedirs(TMP, exist_ok=True); [os.remove(f"{TMP}/{f}") for f in os.listdir(TMP)]; have = {k for k, _ in store.ls("src/graph/")}
    builds = sorted({k.split("/")[2] for k in have if k.endswith("meta.json") and k.count("/") == 3 and not SKIP.match(k.split("/")[2])}); print("builds read", len(builds), flush=True); jobs = [(b, i, w) for w, b in enumerate(builds) for i in range(NS) if f"src/graph/{b}/entities/{i:03d}.jl.gz" in have]
    NAME, st = {}, collections.Counter()
    with get_context("fork").Pool(4) as pool:
        for n, (nm, s) in enumerate(pool.imap_unordered(scan, jobs, chunksize=4)):
            for q, x in nm.items():
                if NAME.setdefault(q, x) != x: st["two registers under one code"] += 1
            st.update(s)
            if n % 8000 == 0: print("files read", n, "of", len(jobs), dict(st), flush=True)
    print(dict(st), flush=True)
    if st["records read"] < 150_000_000 or st["two registers under one code"]: raise SystemExit(f"only {st['records read']} records read, or two registers under one code: nothing written")
    import groups; canon = groups.load(skip=("resolve-thin-v1",)); K, LD = canon.arrays("co_")
    def lead(x): p = np.minimum(np.searchsorted(K, x), len(K) - 1); return np.where(K[p] == x, LD[p], x)
    P = []
    for j in range(PARTS):
        fs = [f"{TMP}/{f}" for f in os.listdir(TMP) if f.endswith(f"-{j:02d}.bin")]; a = np.concatenate([np.fromfile(f, dtype=ROW) for f in fs]); [os.remove(f) for f in fs]; p, s = pairs(a, lead); P.append(p); st.update(s); print("part", j + 1, "of", PARTS, "rows", len(a), "new pairs", len(p), flush=True); del a
    print("REGISTERS", sorted({NAME[int(r)] for p in P for r in np.unique(p["r"])}), flush=True); P = np.concatenate(P); P = P[np.lexsort((P["g"], P["t"], P["f"] & TOWN))]   # the postcode speaks first
    tl, gl = lead(P["t"]), lead(P["g"]); touched = np.unique(np.concatenate([tl, gl])); own = collections.defaultdict(lambda: collections.defaultdict(set))
    for f in os.listdir(TMP):   # the numbers each company already stands with
        if not f.endswith("-regs.bin"): continue
        x = np.fromfile(f"{TMP}/{f}", dtype=[("b", "u8"), ("r", "u2"), ("s", "u1")]); x = x[x["s"] == 1]; l = lead(x["b"]); q = np.minimum(np.searchsorted(touched, l), max(0, len(touched) - 1)); m = touched[q] == l if len(touched) else np.zeros(len(l), bool)
        for b, r, y in zip(x["b"][m].tolist(), x["r"][m].tolist(), l[m].tolist()): own[y][r].add(b)
    par = {}
    def find(x):
        while par.get(x, x) != x: par[x] = par.get(par[x], par[x]); x = par[x]
        return x
    W = None if MODE else Writer("resolve-thin-v1", ["links"]); done = []; by = collections.Counter(); METH = (("thin_legal_name+postcode", 0.9), ("thin_legal_name+town", 0.86))
    for n, (t, g, s, r, f, a, b) in enumerate(zip(tl.tolist(), gl.tolist(), P["src"].tolist(), P["r"].tolist(), P["f"].tolist(), P["t"].tolist(), P["g"].tolist())):
        t, g = find(t), find(g)
        if t == g: st["joined already by another of these joins"] += 1; continue
        A, B = own.get(t) or {}, own.get(g) or {}
        if any(A[x].isdisjoint(B[x]) for x in A.keys() & B.keys()): st["the two stand with different numbers of one register: left apart"] += 1; continue
        par[t] = g
        if A:
            for x, v in A.items(): own[g][x] |= v
        meth, conf = METH[(f & TOWN) > 0]; st["joined by " + meth] += 1; by[f"{NAME[s]} -> {NAME[r]}"] += 1; done.append(n)
        if W:
            x, y = f"co_{a:016x}", f"co_{b:016x}"; l = {"from": x, "to": y, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": meth, "ev": {"src": "buckingham-resolver", "seen": DAY}}; W.put("links", x, l)
            if shard(x) != shard(y): W.put("links", y, l)
    st["joins"] = len(done); print(dict(st), flush=True)
    for k, v in by.most_common(80): print("PAIR", v, k, flush=True)
    D = P[done]; gain(D, st, find, lead, K, LD)
    if MODE == "sample":
        rng = np.random.default_rng(int.from_bytes(os.urandom(8), "big")); q = rng.permutation(len(D))[:400]; store.put("src/check/thin-sample.json", json.dumps([{"t": f"co_{int(x['t']):016x}", "g": f"co_{int(x['g']):016x}", "tb": builds[int(x["tw"])], "gb": builds[int(x["gw"])], "src": NAME[int(x["src"])], "r": NAME[int(x["r"])], "by": METH[(int(x["f"]) & TOWN) > 0][0]} for x in D[q]]).encode()); print("sample kept", len(q), flush=True)
    if W: W.close({k: int(v) for k, v in st.items()})
def gain(D, st, find, lead, K, LD):   # what it is worth: how many of the joined records stand beside a named director or owner only now, and how many of the test cases do
    KS, DS = [], []
    for j in range(64):
        d = store.get(f"src/graph/named/live/{j:02d}.npz")
        if not d: break
        z = np.load(io.BytesIO(d)); m = (z["d"] & 3) > 0; KS.append(z["k"][m])
    if KS and len(D):
        k = np.sort(np.concatenate(KS)); low = np.uint64(0xFFFFFFFFFFFFFFFC); named = np.unique(np.concatenate([lead_of(k, K, LD, low), k & low])); on = lambda x: named[np.minimum(np.searchsorted(named, x & low), len(named) - 1)] == (x & low)
        a, b = on(lead(D["t"])), on(lead(D["g"])); st["the thin record gains a named person"] = int((~a & b).sum()); st["the registered record gains one"] = int((a & ~b).sum()); print("GAIN", {x: int(v) for x, v in st.items() if "gains" in x}, "records that name a person", len(k), flush=True)
    here = os.path.dirname(os.path.abspath(__file__)); T = json.load(open(f"{here}/measure_thin.json")); F, L = {}, {}
    for j in range(8): d = json.loads(gzip.decompress(store.get(f"src/check/thin-measure/{j:02d}.json.gz"))); F.update({b: None for b in d["F"]}); L.update(d["L"])
    h = lambda s: hashlib.blake2b(s.encode(), digest_size=8).hexdigest(); B = {h(b): b for b in F}; ids = list(F); l0 = dict(zip(ids, lead(np.array([int(b[3:], 16) for b in ids], dtype="u8")).tolist())); l1 = {b: find(x) for b, x in l0.items()}
    has = lambda g: {g[b] for b in L if any(not k.split("|")[0].endswith("_past") for k in L[b])}; h0, h1 = has(l0), has(l1); C = collections.Counter()
    for t in T:
        b = B.get(t["b"]); C[t["c"] + " cases"] += 1
        if b: C[t["c"] + " in the store"] += 1; C[t["c"] + " named before"] += l0[b] in h0; C[t["c"] + " named after"] += l1[b] in h1
    print("TEST CASES", dict(C), flush=True)
def lead_of(k, K, LD, low):   # the marks are kept without the last two bits of a record's number
    q = K & low; p = np.minimum(np.searchsorted(q, k & low), len(q) - 1); return np.where(q[p] == (k & low), LD[p] & low, k & low)
if __name__ == "__main__": main()
