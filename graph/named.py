"""The one number: registered companies with a real person named as owner or as director, by country. One pass by slices of the ID (a link is stored under both of its ends, so a slice is complete in itself), then one job adds them up.
Usage: named.py part <j> <n> | named.py sum <n>. Prints counts only."""
import io, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); s = open(H + "/metrics.py").read(); cut = 'ctx = get_context("fork"); W = 4\n'
assert s.count(cut) == 1, "metrics.py has changed: bring this file into line"
s = s[:s.index(cut)]; assert s.count("len(own_n))") == 1; s = s.replace("len(own_n))", "(own_n, shut - open_))")   # which one-person businesses trade under their own name, not only how many
# closed: a register says so (an end date, or a word for it), and no register says the company is open
SHUT = re.compile(r"(?i)^(removed|struck off|dissolved|ended|closed|deregistered|cancelled|terminated|inactive|registration (cancelled|declared void|cancelled)|no longer on|(voluntarily|administratively|judicially|compulsorily) dissolved|withdrawn|revoked|forfeited|merged|liquidated|amalgamated|registrisse kantud|annulled|expired|not active)")
a_ = "            if c: ctry[k] = c\n"; assert s.count(a_) == 1; s = s.replace(a_, a_ + "            if e.get('kind') == 'company' and e.get('identity') != 'unresolved': z = str(e.get('status') or ''); (shut if e.get('ended') or SHUT.match(z) else open_ if z else set()).add(k)\n")
a_ = "    kind, ctry, reg, lst, bad, own_n = "; assert s.count(a_) == 1; s = s.replace(a_, "    shut, open_ = set(), set()\n" + a_)
exec(compile(s, H + "/metrics.py", "exec"), globals())
OUT = "src/graph/named/" + ("live" if os.environ.get("ONLY_LIVE") else "all"); OWN = {"controls", "holds_shares", "beneficial_owner_of"}
TODAY = time.strftime("%Y-%m-%d", time.gmtime())   # marks: 1 owner is a person, 2 officer is a person, 4 any owner, 8 any officer, 16 owner with the share, 32 a person in the past, 128 a registered agent at the company's own address (measured: an owner or officer in 88 of 100)
def one(i):
    n_, ks, kn, kc, cn, cc_, bd, rg, (on, sh) = ents(i); d = np.zeros(len(ks), dtype=np.uint8); acc = collections.defaultdict(list); L = collections.Counter()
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
            L[ty] += 1; k = key(to); p = f.startswith("pe_"); v = (4 | (1 if p else 0) | (16 if any(l.get(x) is not None for x in ("share_pct", "share_band", "pct", "share_from")) else 0)) if own else 8 | (128 if l.get("agent") else 2 if p else 0)
            acc[v].append(k)
    for v, a in acc.items():
        a = np.unique(np.array(a, dtype=np.uint64)); q = np.searchsorted(ks, a); q[q == len(ks)] = 0; q = q[ks[q] == a] if len(ks) else q[:0]; d[q] |= v
    return i, ks, np.array([1 if kn[x] == "company" else 2 if kn[x] == "one_person_business" else 0 for x in kc], dtype=np.uint8) + np.array([int(x) in on for x in ks], dtype=np.uint8) + np.array([8 if int(x) in sh else 0 for x in ks], dtype=np.uint8), np.array([str(([None] + cn)[x] or "")[:2] for x in cc_], dtype="S2"), rg, d, L   # 1 company, 2 one-person business, 3 one-person business under his own name
if sys.argv[1] == "part":
    j, n = int(sys.argv[2]), int(sys.argv[3]); I = [i for i in range(NS) if i * n // NS == j]; BRW = ONE.br_words(store.get); T = collections.Counter()
    with get_context("fork").Pool(3, maxtasksperchild=4) as pool: R = sorted(pool.imap_unordered(one, I), key=lambda r: r[0])
    for r in R: T.update(r[6])
    K = np.concatenate([r[1] for r in R]); C = np.concatenate([r[2] for r in R]); CT = np.concatenate([r[3] for r in R]); RG = np.concatenate([r[4] for r in R]); D = np.concatenate([r[5] for r in R]); keep = ((C & 3) > 1) | ((C & 3) == 1) & (RG > 0)
    f = io.BytesIO(); np.savez_compressed(f, k=K[keep], c=CT[keep], r=RG[keep], d=D[keep], o=C[keep]); store.put(f"{OUT}/{j:02d}.npz", f.getvalue()); store.put(f"{OUT}/{j:02d}.json", json.dumps(T).encode()); print("kept", int(keep.sum()), dict(T), flush=True); store.ls("src/graph/none/")
else:
    n = int(sys.argv[2]); P = [np.load(io.BytesIO(store.get(f"{OUT}/{j:02d}.npz"))) for j in range(n)]; T = collections.Counter()
    for j in range(n): T.update(json.loads(store.get(f"{OUT}/{j:02d}.json")))
    KEYS = np.concatenate([p["k"] for p in P]); CT = np.concatenate([p["c"] for p in P]); KD = np.concatenate([p["o"] for p in P]); CL = KD >= 8; KD &= 3; RG = (np.concatenate([p["r"] for p in P]) == 2) & (KD == 1); D = np.concatenate([p["d"] for p in P]); P.clear(); assert (KEYS[1:] > KEYS[:-1]).all()
    import groups
    canon = groups.load(); K_, L_ = canon.arrays("co_"); m_ = K_ != L_; low = np.uint64(0xFFFFFFFFFFFFFFFC); a, b = pos(K_[m_] & low), pos(L_[m_] & low); ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]
    np.bitwise_or.at(D, b, D[a]); op = ~CL; np.logical_or.at(op, b, op[a]); CL = ~op; np.logical_or.at(RG, b, RG[a]); first = RG.copy(); first[a] = False; other = (KD == 1) & ~RG; other[a] = False; ones = KD > 1; per = (D & 131) > 0; weak = per & ((D & 3) == 0) & (KD != 3); B = {"registered": (int(first.sum()), int((first & per).sum())), "on other lists": (int(other.sum()), int((other & per).sum())), "one person": (int(ones.sum()), int((ones & (per | (KD == 3))).sum()))}; B["all"] = tuple(map(sum, zip(*B.values()))); last = CL & ((D & 32) > 0) & ~per; B["registered, and for a company that has closed the last person on record"] = (int(first.sum()), int((first & (per | last)).sum())); B["registered and open"] = (int((first & ~CL).sum()), int((first & ~CL & per).sum())); B["registered and closed"] = (int((first & CL).sum()), int((first & CL & (per | last)).sum())); B["all, and for a company that has closed the last person on record"] = (B["all"][0], B["all"][1] + int((last & (first | other | ones)).sum()))
    for k, (x, y) in B.items(): print(f"BEHIND {k}: {y} of {x} businesses have a named person = {100 * y / max(1, x):.1f}%", flush=True)
    print("BEHIND of these, by the registered agent alone:", int((weak & (first | other | ones)).sum()), flush=True); who = per | (KD == 3) | last; every = first | other | ones; U, inv = np.unique(CT[every], return_inverse=True); N, A = np.bincount(inv), np.bincount(inv, weights=who[every]).astype(int)
    for x in np.argsort(-N)[:120]: print("ALLCOUNTRY", U[x].decode() or "none", N[x], "person", A[x], flush=True)
    d, c = D[first], CT[first].astype("U2"); tot = len(d); print("links, current ones", dict(T), flush=True)
    rows = {"companies": np.ones(tot, bool), "a person named, owner or director": (d & 3) > 0, "a person named, registered agents at the company's own address included": (d & 131) > 0, "owner is a named person": (d & 1) > 0, "director or officer is a named person": (d & 2) > 0, "any owner, person or company": (d & 4) > 0, "any owner or director at all": (d & 15) > 0, "a person named, today or while it lived": (d & 35) > 0, "owner with the share stated": (d & 16) > 0}
    for k, v in rows.items(): print(f"NAMED {k}: {int(v.sum())} = {100 * v.sum() / tot:.1f}%", flush=True)
    U, inv = np.unique(c, return_inverse=True); N = np.bincount(inv); A = np.bincount(inv, weights=(d & 131) > 0).astype(int); E = np.bincount(inv, weights=(d & 163) > 0).astype(int); O = np.bincount(inv, weights=(d & 1) > 0).astype(int); Q = np.bincount(inv, weights=(d & 4) > 0).astype(int); o = np.argsort(-N)
    for x in o[:90]: print("COUNTRY", U[x] or "none", N[x], "person", A[x], "ever", E[x], "owner person", O[x], "any owner", Q[x], flush=True)
    store.put(f"{OUT}/result.json", json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "links": T, "behind": B, "world": {k: int(v.sum()) for k, v in rows.items()}, "by_country": {str(U[x]) or "none": [int(N[x]), int(A[x]), int(O[x]), int(Q[x]), int(E[x])] for x in o}}).encode())
