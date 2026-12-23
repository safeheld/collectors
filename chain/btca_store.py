"""The address behind each step of a Bitcoin money trail. part Q DIR REPDIR: lone addresses to src/chain/btca/XXXX.bin, and one address for each group (the one used most) to REPDIR.
rep DIR: one address for each group to src/chain/btcr/NNNNN.bin, 34 bytes a group. File layout of btca: two counts, then 27-byte rows (6 of the key, type, 20) and 39-byte rows (6, type, 32), each sorted."""
import glob, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, baddr, numpy as np
from concurrent.futures import ThreadPoolExecutor
R = np.dtype([("g", "<u4"), ("n", "<u4"), ("t", "u1"), ("p", "u1", (32,))]); M = json.loads(store.get("src/chain/btcg/meta.json")); PER = M["per"]; T0 = time.time(); say = lambda *a: print(round(time.time() - T0), "s", *a, flush=True); u = np.uint64
def merge(k, p, D):   # all months of one part, each address once, its uses added up
    L = [np.fromfile(f, D) for f in sorted(glob.glob(f"{sys.argv[3]}/**/{k}-{p:02d}-*.bin", recursive=True))]; months = len(L); r = np.concatenate(L); del L; o = np.argsort(r["h"], kind="stable"); r = r[o]; del o
    s = np.flatnonzero(np.r_[True, r["h"][1:] != r["h"][:-1]]); n = np.add.reduceat(r["n"].astype(np.uint64), s); r = r[s]; r["n"] = np.minimum(n, 0xFFFFFFFF); return r, months
def part():
    q = int(sys.argv[2]); os.makedirs(sys.argv[4], exist_ok=True); lone = grouped = size = 0
    for p in (2 * q, 2 * q + 1):
        want = [(z << 11 | p << 7 | j) for z in (0, 1) for j in range(128)]   # files of grouped addresses, by the first 12 bits
        with ThreadPoolExecutor(8) as ex: g = np.concatenate([np.frombuffer(b, np.dtype([("h", "<u8"), ("g", "<u4")])) for b in ex.map(lambda i: store.get(f"src/chain/btcg/a/{i:03x}.bin") or b"", want)])
        assert (g["h"][1:] > g["h"][:-1]).all(); keep = {}; rep = []
        for k, D, w in (("A", baddr.A, 20), ("B", baddr.B, 32)):
            r, months = merge(k, p, D); i = np.searchsorted(g["h"], r["h"]); i[i == len(g)] = 0; hit = g["h"][i] == r["h"]; x = np.zeros(int(hit.sum()), R); x["g"], x["n"], x["t"] = g["g"][i[hit]], r["n"][hit], r["t"][hit]; x["p"][:, :w] = r["p"][hit]
            o = np.lexsort((-x["n"].astype(np.int64), x["g"])); x = x[o]; rep.append(x[np.r_[True, x["g"][1:] != x["g"][:-1]]] if len(x) else x); grouped += int(hit.sum()); r = r[~hit]; lone += len(r)
            key = r["h"] & u((1 << 63) - 1); o = np.argsort(key, kind="stable"); key = key[o]; r = r[o]; b = np.empty((len(r), 7 + w), np.uint8); low = key & u((1 << 47) - 1); b[:, :6] = low.view(np.uint8).reshape(-1, 8)[:, :6]; b[:, 6] = r["t"]; b[:, 7:] = r["p"]; keep[k] = (b, np.searchsorted((key >> u(47)).astype(np.int64), np.arange(p << 12, (p + 1 << 12) + 1))); del r, key, low, o
        np.concatenate(rep).tofile(f"{sys.argv[4]}/rep-{p:02d}.bin"); say("part", p, "months", months, "lone", lone, "in groups", grouped, "of", len(g))
        def put(j):
            (a, ca), (b, cb) = keep["A"], keep["B"]; a, b = a[ca[j]:ca[j + 1]], b[cb[j]:cb[j + 1]]; d = np.array([len(a), len(b)], "<u4").tobytes() + a.tobytes() + b.tobytes(); store.put(f"src/chain/btca/{(p << 12) + j:04x}.bin", d); return len(d)
        with ThreadPoolExecutor(12) as ex: size += sum(ex.map(put, range(4096)))
        say("part", p, "stored GB", round(size / 1e9, 2))
def rep():
    G = M["groups"]; best = np.zeros(G, np.uint32); out = np.zeros((G, 34), np.uint8); have = np.zeros(G, bool)
    for f in sorted(glob.glob(sys.argv[2] + "/**/rep-*.bin", recursive=True)):
        r = np.fromfile(f, R)
        for z in (r["t"] < 4, r["t"] > 3): x = r[z]; b = ~have[x["g"]] | (x["n"] > best[x["g"]]); x = x[b]; best[x["g"]] = x["n"]; have[x["g"]] = True; out[x["g"], 0] = x["t"]; out[x["g"], 1] = np.where(x["t"] < 4, 20, 32); out[x["g"], 2:] = x["p"]
    say("groups", G, "with an address", int(have.sum()))
    with ThreadPoolExecutor(12) as ex: list(ex.map(lambda i: store.put(f"src/chain/btcr/{i:05d}.bin", out[i * PER:(i + 1) * PER].tobytes()), range((G + PER - 1) // PER)))
    assert have.mean() > 0.99; store.put("src/chain/btca/meta.json", json.dumps({"groups": G, "with_address": int(have.sum()), "per": PER, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); say("done")
part() if sys.argv[1] == "part" else rep()
