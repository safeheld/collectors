"""Which exchange a Bitcoin address belongs to, from the whole Bitcoin record (chain/btcf_month.py). No person is named or looked for.
1. Addresses that ever signed one payment together are one group: the same keys control them.
2. A group holding an address an exchange publishes as its own is that exchange's. A group holding addresses of two exchanges is given to neither.
3. Exchanges also collect through addresses they do not publish. A large group that sends most of its money, many times, to one exchange's published addresses is where that exchange collects.
4. An address whose every payment went into addresses one exchange publishes as its own is probably used by that exchange. Paying into a customer's deposit address proves nothing about the payer, so that does not count.
Test: half of the published addresses are hidden first; the groups must find them under the right name. Usage: btcf_name.py DIR [store]"""
import collections, ctypes, glob, gzip, hashlib, json, os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, numpy as np
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__)); subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", "/tmp/uf.so", here + "/uf.c"], check=True); L = ctypes.CDLL("/tmp/uf.so"); L.uf_used.restype = L.uf_cap.restype = ctypes.c_uint64
U = lambda x: x.ctypes.data_as(ctypes.c_void_p); N = lambda n: ctypes.c_uint64(int(n)); NONE = np.uint32(0xFFFFFFFF); u8 = lambda x: np.ascontiguousarray(x, dtype=np.uint64)
src = sys.argv[1]; KEEP = len(sys.argv) > 2; S = sorted(glob.glob(src + "/**/btcs-*.parquet", recursive=True)); Pf = sorted(glob.glob(src + "/**/btcp-*.parquet", recursive=True)); T0 = time.time(); say = lambda *a: print(round(time.time() - T0), "s", *a, flush=True)
c = duckdb.connect(); c.execute("set memory_limit='5GB'; set temp_directory='/tmp/duck'"); say("months", len(S), "duckdb", duckdb.__version__)
links = c.execute("select sum(num_rows) from parquet_file_metadata(?)", [S]).fetchone()[0]; bits = 28 if links < 150e6 else 29; assert L.uf_init(bits) == 0
def cols(f, q):
    for b in c.execute(f"select {q} from read_parquet('{f}')").fetch_record_batch(4_000_000): yield [x.to_numpy(zero_copy_only=False) for x in b.columns]
for f in S:
    for a, b in cols(f, "a,b"): L.uf_add(U(u8(a)), U(u8(b)), N(len(a)))
say("links", links, "addresses", L.uf_used())
def pub(k): d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [(r[0], r[1]) for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if "BTC" in r[2]] if d else []
with ThreadPoolExecutor(12) as ex: PB = [x for R in ex.map(pub, range(256)) for x in R]
c.execute("create table p(a varchar, ex varchar)"); import pyarrow as pa; c.register("p_", pa.table({"a": [x[0] for x in PB], "ex": [x[1] for x in PB]})); c.execute("insert into p select * from p_")
h = c.execute("select hash(a) h, ex, hash(a||'x')%2 half from p").fetchnumpy(); ph = u8(h["h"]); pe = np.array(h["ex"], dtype=object); half = np.array(h["half"]); EX = sorted(set(pe)); eid = np.array([EX.index(x) for x in pe], dtype=np.uint8)
def groups(k): o = np.empty(len(k), dtype=np.uint32); L.uf_find(U(k), U(o), N(len(k))); return o
g = groups(ph); say("published", len(ph), "that ever signed with another", int((g != NONE).sum()))
def label(sel):   # group -> exchange; a group with two exchanges has none
    d, two = {}, set()
    for x, e in zip(g[sel], eid[sel]):
        if x == NONE: continue
        if d.setdefault(x, e) != e: two.add(x)
    return {k: v for k, v in d.items() if k not in two}, two
lab, two = label(half == 1); hid = (half == 0) & (g != NONE); found = np.array([lab.get(x, 255) for x in g[hid]]); TEST = [int(hid.sum()), int((found != 255).sum()), int(((found != 255) & (found != eid[hid])).sum())]; say("hidden half: that signed with another, found, under the wrong name", TEST)
lab, two = label(np.ones(len(ph), bool)); say("groups named", len(lab), "holding two exchanges", len(two), [sorted({EX[e] for x, e in zip(g, eid) if x == t}) for t in list(two)[:5]])
R = np.empty(int(L.uf_cap()), dtype=np.uint32); L.uf_dump(U(R)); m = R != NONE; size = np.bincount(R[m], minlength=1).astype(np.uint32); del m   # addresses in each group
sz = lambda x: int(size[x]) if x < len(size) else 0
by = collections.Counter()
for k, e in lab.items(): by[EX[e]] += sz(k)
say("addresses in named groups", by.most_common(), "largest groups in all", sorted((int(x) for x in np.partition(size, -8)[-8:]), reverse=True))
# large groups and where their money goes
big = np.flatnonzero(size >= 300); idx = np.full(len(size), -1, dtype=np.int32); idx[big] = np.arange(len(big), dtype=np.int32); LB = np.full(len(size), 255, dtype=np.uint8)
for k, e in lab.items(): LB[k] = e
single = {h_: e for h_, e, x in zip(ph.tolist(), eid.tolist(), g) if x == NONE}   # published addresses that never signed with another
SK = np.array(sorted(single), dtype=np.uint64); SV = np.array([single[int(k)] for k in SK], dtype=np.uint8)
def ex_of(k, gr):   # the exchange behind an address, 255 for none
    r = np.full(len(k), 255, dtype=np.uint8); ok = gr != NONE; r[ok] = LB[gr[ok]]
    if len(SK): p = np.searchsorted(SK, k); p[p == len(SK)] = 0; hit = SK[p] == k; r[hit] = SV[p[hit]]
    return r
LEARNED = []
for step in range(1, 4):   # a group found in one round can show the way to another in the next
    out = np.zeros(len(big)); cnt = np.zeros(len(big), dtype=np.int64); to = np.zeros((len(big), len(EX))); tn = np.zeros((len(big), len(EX)), dtype=np.int32)
    for f in Pf:
        for a, t, v, n in cols(f, "f,t,v,n"):
            a, t = u8(a), u8(t); ga = groups(a); ok = ga != NONE; j = np.full(len(a), -1, dtype=np.int32); j[ok] = idx[ga[ok]]; w = j >= 0; j, v, n, t = j[w], v[w].astype(float), n[w], t[w]; gt = groups(t)
            self_ = gt == big[j]; j, v, n, t, gt = j[~self_], v[~self_], n[~self_], t[~self_], gt[~self_]; np.add.at(out, j, v); np.add.at(cnt, j, n); e = ex_of(t, gt); q = e != 255; np.add.at(to, (j[q], e[q]), v[q]); np.add.at(tn, (j[q], e[q]), n[q])
    best = to.argmax(1); at = np.arange(len(big)); share = to[at, best] / np.maximum(out, 1e-9); times = tn[at, best]; un = LB[big] == 255; second = np.sort(to, axis=1)[:, -2] / np.maximum(out, 1e-9)
    cand = [i for i in np.flatnonzero(un & (share >= 0.3) & (times >= 5))]; cand.sort(key=lambda i: -int(size[big[i]])); say("round", step, "large groups", len(big), "unnamed and sending 30% or more to one exchange", len(cand)); new = []
    for i in cand:
        # Only a group the size of an exchange counts: 100,000 addresses or more, thousands of payments, nine tenths of the money to one exchange and next to none to another.
        # A smaller group that always pays one exchange can be a business that uses it, so it is left alone.
        ok = size[big[i]] >= 100_000 and times[i] >= 5_000 and share[i] >= 0.9 and second[i] < 0.001
        if ok: new.append((int(big[i]), int(best[i]), int(size[big[i]]), float(out[i]), int(times[i])))
        if ok or len(new) < 40 and size[big[i]] > 2000: print("  taken" if ok else "  left", "addresses", sz(big[i]), "sent", round(out[i], 1), "btc in", int(cnt[i]), "payments, to", EX[best[i]], f"{share[i]:.1%}", "in", int(times[i]), "payments, next", f"{second[i]:.1%}", flush=True)
    for k, e, *_ in new: LB[k] = e
    LEARNED += new; say("groups learned", len(new))
    if not new: break
by = collections.Counter()
for k in np.flatnonzero(LB != 255): by[EX[LB[k]]] += sz(k)
say("addresses in named groups, with those learned", by.most_common())
# does a learned group hold up? the published addresses play no part in the choice of one that contains none of them, so compare its choice when half of the published list is hidden
# addresses emptied only into one exchange
KEY = lambda a, ga: np.where(ga != NONE, ga.astype(np.uint64) | np.uint64(1 << 63), a & np.uint64((1 << 63) - 1))
o_ = np.argsort(ph); PK, PV = ph[o_], eid[o_]
def pub_of(k): r = np.full(len(k), 255, dtype=np.uint8); p = np.searchsorted(PK, k); p[p == len(PK)] = 0; hit = PK[p] == k; r[hit] = PV[p[hit]]; return r
C = []
for f in Pf:
    for a, t in cols(f, "f,t"):
        a, t = u8(a), u8(t); ga = groups(a); e = pub_of(t); w = (e != 255) & (ex_of(a, ga) == 255); 
        if w.any(): C.append(np.unique(np.rec.fromarrays([KEY(a[w], ga[w]), e[w]], names="k,e")))
C = np.unique(np.concatenate(C or [np.zeros(0, dtype=[("k", np.uint64), ("e", np.uint8)])])); k, first, n_ = np.unique(C["k"], return_index=True, return_counts=True); CK = k[n_ == 1]; CE = C["e"][first][n_ == 1]; good = np.ones(len(CK), bool); say("addresses and groups that ever paid just one exchange", len(CK), "more than one", int((n_ > 1).sum())); del C, k, first, n_
for f in Pf:
    for a, t in cols(f, "f,t"):
        a, t = u8(a), u8(t); ga = groups(a); gt = groups(t); e = pub_of(t); own = (gt != NONE) & (gt == ga); w = (e == 255) & ~own; q = np.unique(KEY(a[w], ga[w]));
        if not len(CK) or not len(q): continue
        p = np.searchsorted(CK, q); p[p == len(CK)] = 0; good[p[CK[p] == q]] = False
CK, CE = CK[good], CE[good]; say("emptied only into one exchange", len(CK), collections.Counter(EX[e] for e in CE).most_common())
# test on the hidden half again, by the whole method: the exchange behind each published address when only the other half is known was measured above; here, how many published addresses the last step reaches
# the list: address number, exchange, 1 signed together or 2 emptied into it
H1, E1, G1 = [], [], []
def emit(h_, e_, g_): H1.append(h_); E1.append(e_); G1.append(g_)
R = np.empty(int(L.uf_cap()), dtype=np.uint32); L.uf_dump(U(R)); sl = np.flatnonzero(R != NONE); step_ = 20_000_000
for z in range(0, len(sl), step_):
    s = sl[z:z + step_]; gr = R[s]; e = LB[gr]; w = e != 255; ks = np.empty(len(s), dtype=np.uint64); L.uf_keys(U(s.astype(np.uint32)), U(ks), N(len(s))); emit(ks[w], e[w], np.ones(int(w.sum()), np.uint8))
    q = gr.astype(np.uint64) | np.uint64(1 << 63)
    if not len(CK): continue
    p = np.searchsorted(CK, q); p[p == len(CK)] = 0; w = (CK[p] == q) & (e == 255); emit(ks[w], CE[p[w]], np.full(int(w.sum()), 2, np.uint8))
solo = CK < np.uint64(1 << 63); S63 = CK[solo]; EE = CE[solo]; seen = []
for f in Pf:   # the number of a lone address was shortened by one bit for the comparison: read the full numbers back
    for (a,) in cols(f, "f"):
        a = np.unique(u8(a)); ga = groups(a); a = a[ga == NONE]; q = a & np.uint64((1 << 63) - 1)
        if not len(S63): continue
        p = np.searchsorted(S63, q); p[p == len(S63)] = 0; w = S63[p] == q; seen.append(np.rec.fromarrays([a[w], EE[p[w]]], names="h,e"))
seen = np.unique(np.concatenate(seen)) if seen else None
if seen is not None: emit(seen["h"], seen["e"], np.full(len(seen), 2, np.uint8))
tb = pa.table({"h": np.concatenate(H1), "e": np.concatenate(E1), "g": np.concatenate(G1)}); c.register("tb", tb); os.makedirs("/tmp/names", exist_ok=True)
c.execute("create table x as select unnest(?) ex, generate_subscripts(?,1)-1 e", [EX, EX]); c.execute("copy (select h, any_value(x.ex) ex, min(g) g from tb join x using(e) group by h having count(distinct tb.e)=1 order by h) to '/tmp/names/names.parquet' (format parquet, compression zstd)")
say("list", c.execute("select ex, g, count(*) from '/tmp/names/names.parquet' group by all order by 3 desc").fetchall(), "MB", round(os.path.getsize("/tmp/names/names.parquet") / 1e6))
json.dump({"test": TEST, "by": dict(by), "learned": [[EX[e], s, round(o, 1), n] for _, e, s, o, n in LEARNED]}, open("/tmp/names/names.json", "w")); say("done")
if os.environ.get("BTCG"): import btcf_groups; btcf_groups.run(globals())
if os.environ.get("FLOW"): import btcf_flow; btcf_flow.run(globals())
