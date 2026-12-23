"""Who paid whom across the whole Bitcoin record, owner by owner, for following money (runs inside chain/btcf_name.py after the groups are formed).
A node is a group of addresses under the same keys, or a lone address. An owner that dealt with more than 400 others is a business of some kind: only its totals are kept.
One file for each of 65,536 parts: src/chain/btcf/XXXX.bin.gz. FLOW=size counts only; FLOW=store writes. Prints counts only."""
import ctypes, gc, gzip, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, store
E = np.dtype([("k", "<u8"), ("o", "<u8"), ("v", "<f4"), ("n", "<u2"), ("m", "u1"), ("d", "u1")]); assert E.itemsize == 24; BUSY = 400
O = np.dtype([("k", "<u8"), ("o", "<u8"), ("v", "<f4"), ("n", "<u4"), ("a", "u1"), ("z", "u1"), ("d", "u1"), ("x", "u1")]); assert O.itemsize == 28   # x: 0 private, 1 + exchange, 200 listed or reported, 255 totals of a business (o = how many others)
def run(G_):
    L, c, U, N, Pf, say, cols, u8 = (G_[k] for k in ("L", "c", "U", "N", "Pf", "say", "cols", "u8")); mode = os.environ["FLOW"]; m = json.loads(store.get("src/chain/btcg/meta.json")); PER = m["per"]
    for f, r in (("uf_rank", ctypes.c_uint32), ("uf_edges", ctypes.c_uint64)): getattr(L, f).restype = r
    lb = G_.pop("LB")
    for k in ("R", "size", "idx", "big", "H1", "E1", "G1", "tb", "sl", "C", "to", "tn", "out", "cnt", "gr", "ks", "q", "seen", "a", "t", "ga", "gt", "m"): G_.pop(k, None)
    gc.collect(); c.execute("drop table if exists x"); c.execute("set memory_limit='2GB'")
    g_n = int(L.uf_rank()); size = np.zeros(g_n, "<u4"); L.uf_sizes(U(size)); s0 = np.frombuffer(store.get("src/chain/btcg/g/00000.bin"), "<u4")[::8]; assert g_n == m["groups"] and (s0 == size[:PER]).all(), "not the same groups as stored"
    lab = np.full(g_n, 255, np.uint8); L.uf_label(U(np.ascontiguousarray(np.pad(lb, (0, int(L.uf_cap()) - len(lb)), constant_values=255))), U(lab)); del lb; say("groups as stored", g_n)
    TAG = {}   # lone addresses with a name or a mark
    ph, eid = G_["ph"], G_["eid"]; o = np.empty(len(ph), np.uint32); L.uf_gid(U(ph), U(o), N(len(ph)))
    for h, e, g in zip(ph.tolist(), eid.tolist(), o.tolist()):
        if g == 0xFFFFFFFF: TAG[h & ((1 << 63) - 1)] = 1 + e
    for l in gzip.decompress(store.get("src/chain/btcg/crime.jl.gz")).decode().split("\n"):
        r = json.loads(l) if l else None
        if r and r[2] == "same": TAG[(1 << 63) | int(r[0][1:])] = 200
    W = [w["a"] for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"] + [w["a"] for w in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l) if "ransom" in w["t"] and not w["a"].startswith("0x")]
    wh = u8(np.array([c.execute("select hash(?::varchar)", [a]).fetchone()[0] for a in W], dtype=np.uint64)); o = np.empty(len(wh), np.uint32); L.uf_gid(U(wh), U(o), N(len(wh)))
    for h, g in zip(wh.tolist(), o.tolist()):
        if g == 0xFFFFFFFF: TAG[h & ((1 << 63) - 1)] = 200
    tk = np.array(sorted(TAG), np.uint64); tv = np.array([TAG[int(k)] for k in tk], np.uint8); TOP = np.uint64(1 << 63)
    os.makedirs("/tmp/e", exist_ok=True); F = [open(f"/tmp/e/{i:02x}", "wb") for i in range(256)]; order = np.argsort([re.search(r"btcp-(\d{4}-\d\d)", f).group(1) for f in Pf]); tot = 0; cnt = np.zeros(256, np.uint64)
    for mi, i in enumerate(order):
        for f, t, v, n in cols(Pf[i], "f,t,v,n"):
            f, t = u8(f), u8(t); buf = np.empty(2 * len(f), E); w = int(L.uf_edges(U(f), U(t), U(np.ascontiguousarray(v, np.float32)), U(np.ascontiguousarray(n, np.uint32)), N(len(f)), mi, U(buf), U(cnt))); tot += w; at = 0
            for j, k in enumerate(cnt.tolist()):
                if k: buf[at:at + k].tofile(F[j]); at += k
        if mi % 8 == 7: say(m["months"][mi], "rows", tot, "disk GB", round(tot * 24 / 1e9, 1))
    for f in F: f.close()
    L.uf_free(); gc.collect(); say("payments read", tot); T = dict(rows=0, nodes=0, busy=0, bytes=0)
    def part(p):
        e = np.fromfile(f"/tmp/e/{p:02x}", E); os.remove(f"/tmp/e/{p:02x}")
        if not len(e): return
        b = ((e["k"] * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(48)).astype(np.uint16); e = e[np.lexsort((e["m"], e["d"], e["o"], e["k"], b))]; del b
        new = np.ones(len(e), bool); new[1:] = (e["k"][1:] != e["k"][:-1]) | (e["o"][1:] != e["o"][:-1]) | (e["d"][1:] != e["d"][:-1]); s = np.flatnonzero(new); z = np.append(s[1:], len(e)) - 1
        r = np.empty(len(s), O); r["k"], r["o"], r["d"], r["a"], r["z"] = e["k"][s], e["o"][s], e["d"][s], e["m"][s], e["m"][z]; r["v"] = np.add.reduceat(e["v"].astype(np.float64), s); r["n"] = np.add.reduceat(e["n"].astype(np.uint32), s); del e
        g = r["o"] >= TOP; x = np.zeros(len(r), np.uint8); q = lab[(r["o"][g] & ~TOP).astype(np.int64)]; x[g] = np.where(q < 120, q + 1, 0); i = np.searchsorted(tk, r["o"]); i[i == len(tk)] = 0; h = tk[i] == r["o"]; x[h] = tv[i[h]]; r["x"] = x
        ks = np.ones(len(r), bool); ks[1:] = r["k"][1:] != r["k"][:-1]; ns = np.flatnonzero(ks); deg = np.diff(np.append(ns, len(r))); big = deg > BUSY; T["nodes"] += len(ns); T["busy"] += int(big.sum())
        if big.any():   # a business: its totals in and out, and nothing else
            rep = np.repeat(big, deg); B = r[rep]; idx = np.repeat(np.arange(len(ns)), deg)[rep]; keys, inv = np.unique(idx * 2 + B["d"], return_inverse=True); t_ = np.empty(len(keys), O); t_["k"] = r["k"][ns[keys // 2]]; t_["d"] = keys % 2; t_["x"] = 255
            t_["v"] = np.bincount(inv, B["v"].astype(np.float64)); t_["n"] = np.bincount(inv, B["n"].astype(np.float64)); t_["o"] = np.bincount(inv).astype(np.uint64); t_["a"] = 255; t_["z"] = 0; np.minimum.at(t_["a"], inv, B["a"]); np.maximum.at(t_["z"], inv, B["z"])
            r = np.concatenate([r[~rep], t_]); b = ((r["k"] * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(48)); r = r[np.lexsort((r["o"], r["d"], r["k"], b))]
        T["rows"] += len(r); b = ((r["k"] * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(48)).astype(np.int64); cut = np.searchsorted(b, np.arange(p << 8, (p << 8) + 257)); 
        for j in range(256):
            if mode == "size" and j % 64: continue
            d = gzip.compress(r[cut[j]:cut[j + 1]].tobytes(), 5); T["bytes"] += len(d) * (64 if mode == "size" else 1)
            if mode == "store": store.put(f"src/chain/btcf/{(p << 8) + j:04x}.bin.gz", d)
    with ThreadPoolExecutor(3) as ex:
        for p, _ in enumerate(ex.map(part, range(256 if mode == "store" else 24))):
            if p % 16 == 15: say("part", p + 1, T)
    if mode == "store": store.put("src/chain/btcf/meta.json", json.dumps({**T, "months": m["months"], "exchanges": m["exchanges"], "busy": BUSY, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
    say("done", mode, T, "whole record GB", round(T["bytes"] * (1 if mode == "store" else 256 / 24) / 1e9, 2))
