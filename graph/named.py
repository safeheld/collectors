"""The one number: registered companies with a real person named as owner or as director, by country. One pass by slices of the ID (a link is stored under both of its ends, so a slice is complete in itself), then one job adds them up.
Usage: named.py part <j> <n> | named.py sum <n>. Prints counts only."""
import io, os, sys
H = os.path.dirname(os.path.abspath(__file__)); s = open(H + "/metrics.py").read(); cut = 'ctx = get_context("fork"); W = 4\n'
assert s.count(cut) == 1, "metrics.py has changed: bring this file into line"
exec(compile(s[:s.index(cut)], H + "/metrics.py", "exec"), globals())
OUT = "src/graph/named/" + ("live" if os.environ.get("ONLY_LIVE") else "all"); OWN = {"controls", "holds_shares", "beneficial_owner_of"}
TODAY = time.strftime("%Y-%m-%d", time.gmtime())   # marks: 1 owner is a person, 2 officer is a person, 4 any owner, 8 any officer, 16 owner with the share
def one(i):
    n_, ks, kn, kc, cn, cc_, bd, rg, on = ents(i); d = np.zeros(len(ks), dtype=np.uint8); acc = collections.defaultdict(list); L = collections.Counter()
    for b in builds:
        for line in read(b, "links", i):
            if '"officer_of"' not in line and '"controls"' not in line and '"holds_shares"' not in line and '"beneficial_owner_of"' not in line: continue
            try: l = json.loads(line)
            except ValueError: continue
            ty, f, to = l.get("type"), str(l.get("from") or ""), l.get("to"); own = ty in OWN
            if not (own or ty == "officer_of") or not to: continue
            try:
                if shard(to) != i: continue
            except ValueError: continue
            if l.get("status") in ("ended", "ceased", "former", "historic") or l.get("ended") or (l.get("to_date") and str(l["to_date"])[:10] <= TODAY): L[ty + "_past"] += 1; f.startswith("pe_") and acc[32].append(key(to)); continue
            L[ty] += 1; k = key(to); p = f.startswith("pe_"); v = (4 | (1 if p else 0) | (16 if any(l.get(x) is not None for x in ("share_pct", "share_band", "pct", "share_from")) else 0)) if own else 8 | (2 if p else 0)
            acc[v].append(k)
    for v, a in acc.items():
        a = np.unique(np.array(a, dtype=np.uint64)); q = np.searchsorted(ks, a); q[q == len(ks)] = 0; q = q[ks[q] == a] if len(ks) else q[:0]; d[q] |= v
    return i, ks, np.array([kn[x] == "company" for x in kc], dtype=bool), np.array([([None] + cn)[x] or "" for x in cc_], dtype="U5"), rg, d, L
if sys.argv[1] == "part":
    j, n = int(sys.argv[2]), int(sys.argv[3]); I = [i for i in range(NS) if i * n // NS == j]; BRW = ONE.br_words(store.get); T = collections.Counter()
    with get_context("fork").Pool(3, maxtasksperchild=4) as pool: R = sorted(pool.imap_unordered(one, I), key=lambda r: r[0])
    for r in R: T.update(r[6])
    K = np.concatenate([r[1] for r in R]); C = np.concatenate([r[2] for r in R]); CT = np.concatenate([r[3] for r in R]); RG = np.concatenate([r[4] for r in R]); D = np.concatenate([r[5] for r in R]); keep = C & (RG > 0)
    f = io.BytesIO(); np.savez_compressed(f, k=K[keep], c=CT[keep], r=RG[keep], d=D[keep]); store.put(f"{OUT}/{j:02d}.npz", f.getvalue()); store.put(f"{OUT}/{j:02d}.json", json.dumps(T).encode()); print("kept", int(keep.sum()), dict(T), flush=True); store.ls("src/graph/none/")
else:
    n = int(sys.argv[2]); P = [np.load(io.BytesIO(store.get(f"{OUT}/{j:02d}.npz"))) for j in range(n)]; T = collections.Counter()
    for j in range(n): T.update(json.loads(store.get(f"{OUT}/{j:02d}.json")))
    KEYS = np.concatenate([p["k"] for p in P]); CT = np.concatenate([p["c"] for p in P]); RG = np.concatenate([p["r"] for p in P]) == 2; D = np.concatenate([p["d"] for p in P]); del P; assert (KEYS[1:] > KEYS[:-1]).all()
    import groups
    canon = groups.load(); K_, L_ = canon.arrays("co_"); m_ = K_ != L_; low = np.uint64(0xFFFFFFFFFFFFFFFC); a, b = pos(K_[m_] & low), pos(L_[m_] & low); ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]
    np.bitwise_or.at(D, b, D[a]); np.logical_or.at(RG, b, RG[a]); first = RG.copy(); first[a] = False; d, c = D[first], CT[first]; tot = len(d); print("links, current ones", dict(T), flush=True)
    rows = {"companies": np.ones(tot, bool), "a person named, owner or director": (d & 3) > 0, "owner is a named person": (d & 1) > 0, "director or officer is a named person": (d & 2) > 0, "any owner, person or company": (d & 4) > 0, "any owner or director at all": (d & 15) > 0, "a person named, today or while it lived": (d & 35) > 0, "owner with the share stated": (d & 16) > 0}
    for k, v in rows.items(): print(f"NAMED {k}: {int(v.sum())} = {100 * v.sum() / tot:.1f}%", flush=True)
    U, inv = np.unique(c, return_inverse=True); N = np.bincount(inv); A = np.bincount(inv, weights=(d & 3) > 0).astype(int); E = np.bincount(inv, weights=(d & 35) > 0).astype(int); O = np.bincount(inv, weights=(d & 1) > 0).astype(int); Q = np.bincount(inv, weights=(d & 4) > 0).astype(int); o = np.argsort(-N)
    for x in o[:90]: print("COUNTRY", U[x] or "none", N[x], "person", A[x], "ever", E[x], "owner person", O[x], "any owner", Q[x], flush=True)
    store.put(f"{OUT}/result.json", json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "links": T, "world": {k: int(v.sum()) for k, v in rows.items()}, "by_country": {str(U[x]) or "none": [int(N[x]), int(A[x]), int(O[x]), int(Q[x]), int(E[x])] for x in o}}).encode())
