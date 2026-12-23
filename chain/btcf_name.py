"""Which exchange a Bitcoin address belongs to, from the whole Bitcoin record (chain/btcf_month.py). No person is named or looked for.
1. Addresses that ever signed one payment together are one group: the same keys control them.
2. A group holding an address an exchange publishes as its own is that exchange's. A group holding addresses of two exchanges is given to neither.
3. Exchanges also collect through addresses they do not publish. A large group that sends most of its money, many times, to one exchange's published addresses is where that exchange collects.
4. An address whose every payment went into one exchange's addresses is a customer's paying-in address there (probable).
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
out = np.zeros(len(big)); cnt = np.zeros(len(big), dtype=np.int64); to = np.zeros((len(big), len(EX))); tn = np.zeros((len(big), len(EX)), dtype=np.int32); single = {h_: e for h_, e, x in zip(ph.tolist(), eid.tolist(), g) if x == NONE}   # published addresses that never signed with another
SK = np.array(sorted(single), dtype=np.uint64); SV = np.array([single[int(k)] for k in SK], dtype=np.uint8)
def ex_of(k, gr):   # the exchange behind an address, 255 for none
    r = np.full(len(k), 255, dtype=np.uint8); ok = gr != NONE; r[ok] = LB[gr[ok]]
    if len(SK): p = np.searchsorted(SK, k); p[p == len(SK)] = 0; hit = SK[p] == k; r[hit] = SV[p[hit]]
    return r
for f in Pf:
    for a, t, v, n in cols(f, "f,t,v,n"):
        a, t = u8(a), u8(t); ga = groups(a); ok = ga != NONE; j = np.full(len(a), -1, dtype=np.int32); j[ok] = idx[ga[ok]]; w = j >= 0; j, v, n, t = j[w], v[w].astype(float), n[w], t[w]; gt = groups(t)
        self_ = gt == big[j]; j, v, n, t, gt = j[~self_], v[~self_], n[~self_], t[~self_], gt[~self_]; np.add.at(out, j, v); np.add.at(cnt, j, n); e = ex_of(t, gt); q = e != 255; np.add.at(to, (j[q], e[q]), v[q]); np.add.at(tn, (j[q], e[q]), n[q])
say("large groups", len(big)); best = to.argmax(1); share = to[np.arange(len(big)), best] / np.maximum(out, 1e-9); times = tn[np.arange(len(big)), best]; un = LB[big] == 255
cand = [i for i in np.flatnonzero(un & (share >= 0.3) & (times >= 5))]; cand.sort(key=lambda i: -int(size[big[i]])); say("unnamed large groups sending 30% or more to one exchange", len(cand))
for i in cand[:60]: print("  addresses", sz(big[i]), "sent", round(out[i], 1), "btc in", int(cnt[i]), "payments, to", EX[best[i]], f"{share[i]:.0%}", "in", int(times[i]), "payments, next", f"{np.sort(to[i])[-2] / max(out[i], 1e-9):.0%}", flush=True)
json.dump({"test": TEST, "by": dict(by)}, open("/tmp/btcf.json", "w")); say("done")
