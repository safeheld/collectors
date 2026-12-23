"""The whole Bitcoin record by group: every address that ever signed a payment with another, the group it belongs to, what the group paid and received, its dealings with
each named exchange, and its dealings with accounts on a sanctions list or reported as ransomware. An address is stored only as a 64-bit number: a lookup works for someone who
already has the address, and nothing here lists addresses. Runs inside chain/btcf_name.py, which has the groups and the exchanges in memory. Prints counts only.
Stored under src/chain/btcg/: a/XXX.bin (4,096 files: address number u64, group u32, sorted), g/NNNNN.bin (20,000 groups a file, 32 bytes each), d/NNNNN.bin (dealings, 16 bytes each), crime.jl.gz, meta.json"""
import collections, ctypes, gc, gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, store
PER = 20_000; BIG = 5_000   # a group larger than BIG that holds a reported address may be a service with many customers: only the address itself is marked then
def run(G_):
    L, c, U, N, S, Pf, EX, LB, ph, eid, say, cols, u8 = (G_[k] for k in ("L", "c", "U", "N", "S", "Pf", "EX", "LB", "ph", "eid", "say", "cols", "u8"))
    for k in ("R", "size", "idx", "big", "H1", "E1", "G1", "tb", "sl", "C", "to", "tn", "out", "cnt", "gr", "ks", "q", "seen", "a", "t", "ga", "gt", "m"): G_.pop(k, None)
    gc.collect(); c.execute("drop table if exists x"); c.execute("set memory_limit='2GB'"); NO = 0xFFFFFFFF; D = np.dtype([("g", "<u4"), ("x", "u1"), ("used", "u1"), ("z", "<u2"), ("v", "<f4"), ("n", "<u4")]); assert D.itemsize == 16
    for f, r in (("uf_rank", ctypes.c_uint32), ("uf_part", ctypes.c_uint64), ("pay", ctypes.c_uint64), ("dl_used", ctypes.c_uint64), ("dl_dump", ctypes.c_uint64)): getattr(L, f).restype = r
    g_n = int(L.uf_rank()); say("groups", g_n); size = np.zeros(g_n, "<u4"); L.uf_sizes(U(size)); lb = np.full(g_n, 255, np.uint8); L.uf_label(U(np.ascontiguousarray(LB if len(LB) >= int(L.uf_cap()) else np.pad(LB, (0, int(L.uf_cap()) - len(LB)), constant_values=255))), U(lb)); G_.pop("LB", None); del LB; gc.collect()
    gid = lambda k: (lambda o: (L.uf_gid(U(k), U(o), N(len(k))), o)[1])(np.empty(len(k), np.uint32))
    # who is listed or reported
    W = [(w["a"], "listed", f"{w['l']}|{w['u']}", w["n"], w.get("d")) for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"]
    W += [(w["a"], "ransomware", w["n"], w["n"], None) for w in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l) if "ransom" in w["t"] and not w["a"].startswith("0x")]
    hv = u8(np.array([c.execute("select hash(?::varchar)", [w[0]]).fetchone()[0] for w in W], dtype=np.uint64)); wg = gid(hv); PT = {}; mark = np.zeros(g_n, np.uint8); of_g, of_a = collections.defaultdict(set), collections.defaultdict(set); st = collections.Counter()
    for w, h, g in zip(W, hv.tolist(), wg.tolist()):
        p = PT.setdefault((w[1], w[2]), len(PT)); of_a[h].add(p)
        if g != NO and size[g] <= BIG and lb[g] == 255: of_g[g].add(p); mark[g] = 1; st["address and its group"] += 1
        else: st["address alone"] += 1; st["held at a named exchange"] += g != NO and lb[g] != 255; st["in a very large group"] += g != NO and size[g] > BIG
    say("listed or reported", len(W), "parties", len(PT), dict(st), "groups marked", len(of_g), "addresses in them", int(size[list(of_g)].sum()) if of_g else 0)
    alone = {h for h, g in zip(hv.tolist(), wg.tolist()) if g == NO or not mark[g]}; ks, vs = [], []; pg = gid(ph)
    for h, e, g in zip(ph.tolist(), eid.tolist(), pg.tolist()):
        if g == NO and h not in alone: ks.append(h); vs.append(e)
    ks += sorted(alone); vs += [200] * len(alone); assert L.dl_init(27, U(np.array(ks, np.uint64)), U(np.array(vs, np.uint8)), N(len(ks))) == 0
    sent, recv, no, ni, first, last = np.zeros(g_n), np.zeros(g_n), np.zeros(g_n, "<u4"), np.zeros(g_n, "<u4"), np.full(g_n, 255, np.uint8), np.zeros(g_n, np.uint8); lost = np.zeros(1, np.uint64); K = {}; M = [re.search(r"btcp-(\d{4}-\d\d)", f).group(1) for f in Pf]; order = np.argsort(M); months = [M[i] for i in order]; rows = 0
    party = lambda h, g: of_g.get(g) if g != NO and mark[g] else of_a.get(h) if h in alone else None
    for mi, i in enumerate(order):
        for f, t, v, n in cols(Pf[i], "f,t,v,n"):
            f, t, v, n = u8(f), u8(t), np.ascontiguousarray(v, np.float32), np.ascontiguousarray(n, np.uint32); o1, o2, hit = np.empty(len(f), np.uint32), np.empty(len(f), np.uint32), np.empty(len(f), np.uint32); rows += len(f)
            k = int(L.pay(U(f), U(t), U(v), U(n), N(len(f)), mi, U(sent), U(recv), U(no), U(ni), U(first), U(last), U(lb), U(mark), U(o1), U(o2), U(hit), U(lost)))
            for j in hit[:k].tolist():
                a, b, ga, gb = int(f[j]), int(t[j]), int(o1[j]), int(o2[j]); pa_, pb = party(a, ga), party(b, gb)
                for who, other, og, ps, d in ((pa_, b, gb, pb, "in"), (pb, a, ga, pa_, "out")):   # in: the money came from the marked account
                    if not who or ps and ps & who: continue
                    key = f"g{og}" if og != NO and lb[og] == 255 and size[og] <= 100_000 else f"{other:016x}"   # inside a service, only the address itself dealt with it
                    for p in who:
                        q = K.setdefault((key, p, d), [0.0, 0, mi, mi]); q[0] += float(v[j]); q[1] += int(n[j]); q[3] = mi
        say(months[mi], "rows", rows, "exchange dealings", int(L.dl_used()), "with marked accounts", len(K))
    assert int(lost[0]) == 0, "dealings table full"
    lab = np.where(lb < 120, lb, 255).astype(np.uint8); rec = np.zeros(g_n, np.dtype([("size", "<u4"), ("no", "<u4"), ("ni", "<u4"), ("ex", "u1"), ("first", "u1"), ("last", "u1"), ("mark", "u1"), ("sent", "<f8"), ("recv", "<f8")])); assert rec.dtype.itemsize == 32
    for k, x in (("size", size), ("no", no), ("ni", ni), ("ex", lab), ("first", first), ("last", last), ("mark", mark), ("sent", sent), ("recv", recv)): rec[k] = x
    say("groups by size", {k: int((size >= k).sum()) for k in (2, 10, 100, 1000, 10000, 100000, 1000000)}, "bitcoin sent by groups", round(sent.sum())); big = np.argsort(size)[-12:][::-1]
    print("largest", [(int(size[b]), EX[lb[b]] if lb[b] != 255 else None, round(float(sent[b])), months[first[b]] if first[b] < 255 else None) for b in big], flush=True); del sent, recv, no, ni, first, last; gc.collect()
    nf = (g_n + PER - 1) // PER; T0 = time.time()
    def pg_(i): store.put(f"src/chain/btcg/g/{i:05d}.bin", rec[i * PER:(i + 1) * PER].tobytes())
    with ThreadPoolExecutor(12) as ex: list(ex.map(pg_, range(nf)))
    say("group files", nf); del rec; gc.collect(); ex_pairs = collections.Counter(); step = max(1, nf // 24 + 1)
    for z in range(0, nf, step):
        lo, hi = z * PER, min(g_n, (z + step) * PER); m = int(L.dl_dump(lo, hi, None)); o = np.empty(m, D); L.dl_dump(lo, hi, U(o)); o = o[np.lexsort((o["x"], o["g"]))]; cut = np.searchsorted(o["g"], np.arange(z, min(nf, z + step) + 1) * PER)
        for x, k in zip(*np.unique(o["x"], return_counts=True)): ex_pairs[f"{EX[x >> 1]} {'paid it' if x & 1 else 'was paid'}"] += int(k)
        with ThreadPoolExecutor(12) as ex: list(ex.map(lambda i: store.put(f"src/chain/btcg/d/{z + i:05d}.bin", o[cut[i]:cut[i + 1]].tobytes()), range(len(cut) - 1)))
    say("dealings stored", ex_pairs.most_common(20)); L.dl_free()
    n_a = 0
    for p in range(32):
        m = int(L.uf_part(p, 5, None, None)); k, g = np.empty(m, "<u8"), np.empty(m, "<u4"); L.uf_part(p, 5, U(k), U(g)); s = np.argsort(k); r = np.empty(m, np.dtype([("k", "<u8"), ("g", "<u4")])); r["k"], r["g"] = k[s], g[s]; n_a += m; cut = np.searchsorted(r["k"], np.array([(p * 128 + j) << 52 for j in range(128)], np.uint64)).tolist() + [m]
        with ThreadPoolExecutor(12) as ex: list(ex.map(lambda j: store.put(f"src/chain/btcg/a/{p * 128 + j:03x}.bin", r[cut[j]:cut[j + 1]].tobytes()), range(128)))
    say("addresses stored", n_a); PL = [None] * len(PT)
    for w in W: PL[PT[(w[1], w[2])]] = {"kind": w[1], "name": w[3], "id": w[2] if w[1] == "listed" else None, "listed_on": w[4]}
    own = [[f"g{g}", p, "same", int(size[g])] for g, ps in of_g.items() for p in ps]
    store.put("src/chain/btcg/crime.jl.gz", gzip.compress("\n".join(json.dumps(x) for x in own + [[k, p, d, round(v, 8), n, months[a], months[b]] for (k, p, d), (v, n, a, b) in K.items()]).encode()))
    store.put("src/chain/btcg/meta.json", json.dumps({"addresses": n_a, "groups": g_n, "per": PER, "months": months, "exchanges": EX, "parties": PL, "rows": rows, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "test": G_["TEST"]}).encode()); say("groups stored", n_a, g_n, "marked dealings", len(K), "same keys", len(own))
