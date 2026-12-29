"""resolve-usorg-v1: an American organisation of OpenData.org's free file (usorg-v1, no register) that carries an official number (LEI, SEC number, health care provider number, federal supplier number) tied to our own record that carries the same number in the same register.
Joined only where ALL of these hold: the number belongs to exactly one company of ours; the names agree (today's or a former legal name; the legal form does not contradict it; a kind in NONAME would need no such agreement, and none is there: read by hand, an LEI beside another name is as often another company); the places agree (website, postcode, town, or state for a name with its legal form); the kind of number passed the check by hand (PASSED); and the two do not already stand with two different numbers of one register. Never a person. Buckingham inference, labelled as such. Prints counts only.
Usage: resolve_usorg.py part <j> <n> | join <n> [count | sample] | raw     part: finds the records that carry the numbers. count: writes nothing. sample: counts, and keeps pairs chosen at random (fixed seed) in our own closed storage (src/check/) to be read by hand.
raw: which kinds of number the free file itself gives, in one file in 25."""
import collections, gzip, hashlib, io, json, os, re, sys
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from legalname import legal
from thinkit import place, states, US_FORM
KINDS = ("LEI", "SEC-CIK", "US-NPI", "US-UEI"); PASSED, NONAME = {"LEI", "SEC-CIK", "US-NPI", "US-UEI"}, set(); METH = {"LEI": "usorg_lei+name", "SEC-CIK": "usorg_sec_number+name", "US-NPI": "usorg_npi+name", "US-UEI": "usorg_uei+name"}
OUT = "src/check/usorg-num"; SEED = 20261229; DAY = time.strftime("%Y-%m-%d"); ME = "resolve-usorg-v1"
SKIP = re.compile(r"resolve-|[a-z]{2}-one-|[a-z]{2}-trader-|usshops|mxshops|krshops|krsell|udyam|coshops|exposure|news|address-|usorgx-"); MINE = re.compile(r"usorg-v1-\d")
LOOSE = re.compile(r"US-(NPI|DOT|UEI|FRN|PPP|SBA|MC|EPA|RCRA|CMS|CAGE)|.*(SANCTION|SEC-FUND)")   # one company may hold several of these numbers: two of them do not prove two companies
h64 = lambda s: int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big"); code = lambda s: h64("reg:" + s) & 0xFFFF
IDR = re.compile(r'"id": ?"((?:LEI|SEC-CIK|US-NPI|US-UEI):[^"]+)", ?"bid": ?"(co_[0-9a-f]{16})"(?:, ?"method": ?"([^"]*)")?'); BD = re.compile(r'"bid": ?"(co_[0-9a-f]{16})"'); NUM = re.compile(r'"((?:LEI|SEC-CIK|US-NPI|US-UEI):[^"]+)"')
def tidy(x): a, _, v = x.partition(":"); v = v.strip().upper(); return f"{a}:{v.lstrip('0') if a == 'SEC-CIK' else v}"
def read(b, k, i): d = store.get(f"src/graph/{b}/{k}/{i:03d}.jl.gz") if f"src/graph/{b}/{k}/{i:03d}.jl.gz" in have else None; return gzip.decompress(d).decode() if d else ""
def wanted(t): return np.unique(np.array([h64(tidy(m[1])) for m in IDR.finditer(read(t[0], "ids", t[1]))], dtype="u8"))
def slim(b, e): return {k: v for k, v in {"b": b, "src": (e.get("ev") or {}).get("src"), "kind": e.get("kind"), "one": e.get("one_person"), "name": e.get("name"), "trade": e.get("trading_name"), "former": e.get("former_names"), "local": e.get("name_local"), "en": e.get("name_en"), "country": e.get("country"), "region": e.get("region"), "state": e.get("state"), "formed_in": e.get("formed_in"), "city": e.get("city"), "zip": e.get("postcode"), "address": e.get("address"), "status": e.get("status"), "web": e.get("website"), "ids": e.get("ids"), "what": str(e.get("activity") or "")[:120]}.items() if v}
def one(i):
    st = collections.Counter(); own, carry, F, regs = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list), []
    for b in builds:
        for m in IDR.finditer(read(b, "ids", i)):
            x = tidy(m[1]); at = np.searchsorted(H, h64(x))
            if at < len(H) and H[at] == h64(x): st[f"number lines, {'opendata' if MINE.match(b) else 'ours'}, method {m[3]}"] += 1; (own if MINE.match(b) else carry)[m[2]].add(x)
    for b in builds:
        mine = bool(MINE.match(b))
        for l in read(b, "entities", i).split("\n"):
            m = BD.search(l)
            if not m: continue
            st["records read"] += 1; more = {x for x in map(tidy, NUM.findall(l)) if (at := np.searchsorted(H, h64(x))) < len(H) and H[at] == h64(x)} if not mine else ()
            if m[1] in own or m[1] in carry or more: e = json.loads(l); F[m[1]].append(slim(b, e)); carry[m[1]] |= set(more) if more else set()
            if not mine and '"ids"' in l:
                q = re.search(r'"ids": ?\[([^\]]*)\]', l)
                for x in re.findall(r'"([A-Z][A-Z0-9-]*):([^"]+)"', q[1]) if q else ():
                    if (x[0].startswith("US-") or x[0] in ("LEI", "SEC-CIK")) and not LOOSE.match(x[0]): regs.append((int(m[1][3:], 16), code(re.sub(r"^(US-[A-Z]{2})-SOS$", r"\1", x[0])), h64(re.sub(r"[^A-Z0-9]", "", x[1].upper()).lstrip("0")) & 0xFFFFFFFF))
    return i, {b: (sorted(x), F.get(b, [])) for b, x in own.items()}, {b: (sorted(x), F.get(b, [])) for b, x in carry.items() if x and b not in own}, np.unique(np.array(regs, dtype=RG)), st
RG = np.dtype([("b", "u8"), ("r", "u2"), ("n", "u4")])
def part(j, n):
    global builds, have, H
    have = {k for k, _ in store.ls("src/graph/")}; builds = sorted({k.split("/")[2] for k in have if k.endswith("meta.json") and k.count("/") == 3 and not SKIP.match(k.split("/")[2])}); us = [b for b in builds if MINE.match(b)]; assert len(us) == 8; print("builds", len(builds), flush=True)
    with get_context("fork").Pool(8) as p: H = np.unique(np.concatenate(list(p.imap_unordered(wanted, [(b, i) for b in us for i in range(NS)], chunksize=8))))
    print("numbers in the free file", len(H), flush=True); O, C, R, st = {}, {}, [], collections.Counter()
    with get_context("fork").Pool(4, maxtasksperchild=2) as p:
        for i, o, c, r, s in p.imap_unordered(one, range(j, NS, n)): O.update(o); C.update(c); R.append(r); st.update(s); print("done", i, len(O), len(C), flush=True)
    store.put(f"{OUT}/{j:02d}.json.gz", gzip.compress(json.dumps({"O": O, "C": C, "st": st}).encode(), 6)); f = io.BytesIO(); np.savez_compressed(f, r=np.concatenate(R)); store.put(f"{OUT}/{j:02d}.npz", f.getvalue()); print(dict(st), flush=True)
def forms(recs):   # {name without its legal form: the forms it is written with}: today's legal name and former ones. A trading name does not count: a hospital district trades as the nursing home it owns, and is not the company that runs it
    out = {}
    for r in recs:
        for n in (r.get("name"), r.get("local"), r.get("en"), *(r.get("former") if isinstance(r.get("former"), list) else [r.get("former")])):
            if isinstance(n, dict): n = n.get("name")
            if not n: continue
            n = " ".join(norm(re.sub(r"\s*/[A-Z]{2,3}/?\s*$", "", str(n)))); n = re.sub(r"\bP L L C$", "PLLC", re.sub(r"\bP C$", "PC", re.sub(r"\bP A$", "PA", n))); w = n.rsplit(" ", 1)   # the SEC writes the state behind some names: "Acme Corp /DE/"
            b, f = (w[0], w[1]) if len(w) > 1 and w[1] in US_FORM else legal("US", n)
            if b: out.setdefault(b, set()).add(f)
    return out
def agree(a, b):   # how far the names of two sets of records agree
    A, B = forms(a), forms(b); best = "names share nothing"
    for x in A.keys() & B.keys():
        if None in A[x] or None in B[x] or A[x] & B[x]: return "same name"
        best = "same name, other legal form"
    if best != "names share nothing": return best
    sq = lambda x: "".join(sorted(x.split()))
    near_ = [(x, y) for x in A for y in B if x.replace(" ", "") == y.replace(" ", "") or sq(x) == sq(y)]
    if any(None in A[x] or None in B[y] or A[x] & B[y] for x, y in near_): return "same name, spaced or ordered otherwise"
    if near_: return "same name, other legal form"
    wa, wb = [set(x.split()) for x in A], [set(x.split()) for x in B]
    if any(x <= y or y <= x for x in wa for y in wb): return "one name is part of the other"
    return "names share a word" if any({w for w in x & y if len(w) > 2} for x in wa for y in wb) else best
GOOD = {"same name", "same name, spaced or ordered otherwise"}
def web(r): return re.sub(r"^(https?://)?(www\.)*|[/?#].*$", "", str(r.get("web") or "").lower())
def near(a, b):   # how far the places agree. The free file gives its numbers by the name of the organisation, sometimes to a namesake in another state, so a number and a name are not enough
    if any(web(x) and web(x) == web(y) for x in a for y in b): return "same website"
    P = lambda R: [(place("US", {**r, "postcode": r.get("zip"), "address": None}), states("US", {**r, "address": None})) for r in R]; A, B = P(a), P(b); best = 9
    for (z, t, s), sa in A:
        for (y, u, v), sb in B:
            sa_, sb_ = sa | {s} - {""}, sb | {v} - {""}
            if z and z == y: return "same postcode"
            best = min(best, 1 if t and t == u and s and s == v else 2 if sa_ & sb_ else 4 if sa_ and sb_ else 3)
    return {1: "same town", 2: "same state", 3: "place not given", 4: "another state", 9: "place not given"}[best]
def fits(k, a, p, u, o):   # the rule
    if a not in GOOD and k not in NONAME: return False
    if p in ("same website", "same postcode", "same town"): return True
    return p == "same state" and any(f for R in (u, o) for F in forms(R).values() for f in F)   # a state lets one company alone carry a legal name with its form; a name without one ("First Baptist Church") may stand twice in a state
def join(n, mode):
    O, C, RR, st = {}, {}, [], collections.Counter()
    for j in range(n): d = json.loads(gzip.decompress(store.get(f"{OUT}/{j:02d}.json.gz"))); O.update(d["O"]); C.update(d["C"]); st.update(d["st"]); RR.append(np.load(io.BytesIO(store.get(f"{OUT}/{j:02d}.npz")))["r"])
    print(dict(st), flush=True)
    if st["records read"] < 150_000_000 or len(O) < 1_500_000: raise SystemExit(f"only {st['records read']} records read: nothing written")
    import groups; canon = groups.load(skip=(ME,)); lead = lambda b: canon.get(b, b); K, LD = canon.arrays("co_"); I = lambda b: int(b[3:], 16)
    by = collections.defaultdict(list); T = collections.defaultdict(collections.Counter); same = collections.defaultdict(list)
    for b, (nums, recs) in C.items():
        for x in nums: by[x].append(b)
    kinds = collections.Counter(x.partition(":")[0] for nums, _ in O.values() for x in nums); print("records of the free file with a number", len(O), "with several kinds", sum(len({x.partition(':')[0] for x in v[0]}) > 1 for v in O.values()), "by kind", dict(kinds), flush=True); cand = []
    for u, (nums, recs) in O.items():
        if not recs: st["number without a record"] += 1; continue
        for x in nums:
            k = x.partition(":")[0]; t = T[k]; t["records"] += 1; B = by.get(x, []); firm = [b for b in B if any(r.get("kind") == "company" and not r.get("one") for r in C[b][1])]
            if not firm: t["none: " + ("number held by a person or one-person business only" if any(C[b][1] for b in B) else "no other record")] += 1; continue
            G = {lead(b) for b in firm}; t["exactly one record" if len(firm) == 1 else "several records, already one company" if len(G) == 1 else "more than one company"] += 1
            if len(G) > 1:
                fit = [b for b in firm if agree(recs, C[b][1]) in GOOD]; t["more than one company: the name fits " + ("one" if len({lead(b) for b in fit}) == 1 else "none" if not fit else "several")] += 1; continue
            own = company_bid(*x.split(":", 1)); o = own if own in firm else sorted(firm)[0]; a = max((agree(recs, C[b][1]) for b in firm), key=("names share nothing", "names share a word", "one name is part of the other", "same name, other legal form", "same name, spaced or ordered otherwise", "same name").index)
            if lead(u) == lead(o): t["joined already"] += 1; t["joined already, " + a] += 1; continue
            R_ = [r for b in firm for r in C[b][1]]; p = near(recs, R_); ok = fits(k, a, p, recs, R_); g_ = "names agree" if a in GOOD else "names disagree"; t["new: " + a] += 1; t[f"new, {g_}, {p}"] += 1; t[f"new, {g_}, " + ("KEPT" if ok else "not kept")] += 1; cand.append((k, u, o, x, a, p, ok))
    for k in KINDS: print("KIND", k, dict(sorted(T[k].items())), flush=True)
    if mode == "sample":
        import random; rng = random.Random(SEED); cand.sort(); keep = []
        for k in KINDS:
            every = [c for c in cand if c[0] == k]; good = [c for c in every if c[6] and c[4] in GOOD]; bad = [c for c in every if c[4] not in GOOD and (c[6] or k not in NONAME)]; far = [c for c in every if c[4] in GOOD and c[5] == "another state"]
            for tag, L, m in (("any", every, 30), ("kept", good, 40), ("names disagree", bad, 40), ("another state", far, 20)): keep += [{"set": tag, "k": c[0], "x": c[3], "a": c[4], "p": c[5], "u": c[1], "o": c[2], "ur": O[c[1]][1], "or": C[c[2]][1]} for c in rng.sample(L, min(m, len(L)))]
        store.put("src/check/usorg-sample.json", json.dumps(keep).encode()); print("sample kept", len(keep), flush=True)
    cand = [c for c in cand if c[0] in PASSED and c[6]]; cand.sort(key=lambda c: (c[4] not in GOOD, KINDS.index(c[0]), c[1]))
    touched = np.unique(np.array([I(lead(b)) for c in cand for b in c[1:3]], dtype="u8")); own = collections.defaultdict(lambda: collections.defaultdict(set)); LL = lambda x: np.where(K[p := np.minimum(np.searchsorted(K, x), len(K) - 1)] == x, LD[p], x)
    for r in RR:   # the numbers each company already stands with
        l = LL(r["b"]); m = touched[np.minimum(np.searchsorted(touched, l), len(touched) - 1)] == l
        for y, c, v in zip(l[m].tolist(), r["r"][m].tolist(), r["n"][m].tolist()): own[y][c].add(v)
    par = {}
    def find(x):
        while par.get(x, x) != x: par[x] = par.get(par[x], par[x]); x = par[x]
        return x
    W = None if mode else Writer(ME, ["links"]); J = []; res = collections.defaultdict(collections.Counter)
    for k, u, o, x, a, p, _ in cand:
        s, g = find(I(lead(u))), find(I(lead(o)))
        if s == g: res[k]["joined already by another of these joins"] += 1; continue
        A, B = own.get(s) or {}, own.get(g) or {}
        if any(A[r].isdisjoint(B[r]) for r in A.keys() & B.keys()): res[k]["the two stand with different numbers of one register: left apart"] += 1; continue
        par[s] = g
        for r, v in A.items(): own[g][r] |= v
        res[k]["JOINED, " + a] += 1; J.append((I(u), I(o)))
        if W:
            l = {"from": u, "to": o, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95 if a in GOOD else 0.9, "method": METH[k], "ev": {"src": "opendata-org", "seen": DAY, "url": "https://opendata.org/data/", "id": x}}; W.put("links", u, l)
            if shard(u) != shard(o): W.put("links", o, l)
    for k in KINDS: print("JOIN", k, dict(res[k]), flush=True)
    st = collections.Counter({f"{k}, {a}": v for k in KINDS for a, v in res[k].items()}); st["joins"] = len(J); print("JOINS", len(J), flush=True); worth(J, find, LL, K, LD, O)
    if W and len(J) < 100_000: raise SystemExit("too few: nothing written")
    if W: W.close({k: int(v) for k, v in st.items()})
def worth(J, find, LL, K, LD, O):   # groups before and after, the largest of them, and the records that stand beside a named person only now
    ends = np.unique(np.array(J, dtype="u8").ravel()); new = ends[K[np.minimum(np.searchsorted(K, ends), len(K) - 1)] != ends]; R = np.concatenate([K, new]); L0 = np.concatenate([LD, new]); U, inv, n0 = np.unique(L0, return_inverse=True, return_counts=True)
    F = np.array([find(x) for x in U.tolist()], dtype="u8"); V, iv, = np.unique(F, return_inverse=True); n1 = np.bincount(iv, weights=n0).astype(int); L1 = F[inv]
    print("GROUPS before", int(len(np.unique(LD))), "after", int((n1 > 1).sum()), "records in them", len(K), len(R), "largest before", np.sort(n0)[::-1][:12].tolist(), "after", np.sort(n1)[::-1][:12].tolist(), flush=True)
    parts = np.bincount(iv); print("GROWN largest groups made of several, (records, companies put together)", sorted(zip(n1[parts > 1].tolist(), parts[parts > 1].tolist()), reverse=True)[:12], "most companies put together", sorted(parts.tolist(), reverse=True)[:12], flush=True); KS = []
    for j in range(64):
        d = store.get(f"src/graph/named/live/{j:02d}.npz")
        if not d: break
        z = np.load(io.BytesIO(d)); KS.append(z["k"][(z["d"] & 3) > 0])
    k = np.unique(np.concatenate(KS)); low = np.uint64(0xFFFFFFFFFFFFFFFC); q = np.searchsorted(k, R & low); has = k[np.minimum(q, len(k) - 1)] == (R & low)   # the marks are kept without the last two bits of a record's number
    h0 = np.bincount(inv, weights=has) > 0; h1 = np.bincount(iv, weights=h0) > 0; gain = h1[iv][inv] & ~h0[inv]; free = np.isin(R, np.array([int(b[3:], 16) for b in O], dtype="u8")); print("GAIN records that gain a named person", int(gain.sum()), "of the free file", int((gain & free).sum()), "of our other records", int((gain & ~free).sum()), "companies that gain one", int((h1[iv] & ~h0).sum()), "records that name a person", len(k), flush=True)
def compare():   # the real thing: the groups as groups.py makes them, without and with this build
    import groups; a = groups.load(skip=(ME,)).arrays("co_"); a = (a[0].copy(), a[1].copy()); b = groups.load().arrays("co_"); p = np.searchsorted(b[0], a[0]); x, y = a[1], b[1][p]; print("records whose leading record is another now", int((x != y).sum()), "of", len(x), flush=True)
    s = lambda z: np.sort(np.unique(z, return_counts=True)[1])[::-1][:12].tolist(); print("largest before", s(a[1]), "largest after", s(b[1]), flush=True)
def raw():
    import zipfile; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_usorg.py")).read(); g = {"io": io, "store": store}; exec(compile(src[src.index("class Parts"):src.index("def lines():")], "parts", "exec"), g); src = src[src.index("def flat(r):"):src.index("LEX = ")]; exec(compile(src, "flat", "exec"), g)
    z = zipfile.ZipFile(io.BufferedReader(g["Parts"](sorted(store.ls("src/names/usorg/"))), 1 << 22)); st = collections.Counter()
    for m in sorted(m for m in z.namelist() if re.search(r"\.(jsonl?|ndjson|txt)$", m, re.I))[::25]:
        with z.open(m) as f:
            for l in io.TextIOWrapper(f, "utf-8", "replace"):
                l = l.strip().rstrip(",")
                if not l.startswith("{"): continue
                st["records"] += 1; F = g["flat"](json.loads(l)); st.update({"other: " + re.sub(r"[^A-Za-z_ -]", "", str(x["OTHER_ID_TYPE"]))[:40] for x in F if x.get("OTHER_ID_TYPE")} | {k for x in F for k, v in x.items() if v and re.search(r"NUMBER|_ID$", k)})
    print("RAW", dict(st.most_common(60)), flush=True)
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "part": part(int(a[1]), int(a[2]))
    elif a[0] == "join": assert (a[2:] or [""])[0] in ("", "count", "sample"); join(int(a[1]), (a[2:] or [""])[0])
    elif a[0] == "compare": compare()
    elif a[0] == "raw": raw()
