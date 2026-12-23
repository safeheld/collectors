"""A sanctioned party's Bitcoin address can sit inside an exchange or another large service. What that service pays out is not the sanctioned party paying.
Takes those rows out of the dealings file (src/chain/exposure/btc), using the groups of chain/btcf_groups.py. Prints counts only."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, numpy as np
from concurrent.futures import ThreadPoolExecutor
assert duckdb.__version__ == "1.4.2"; m = json.loads(store.get("src/chain/btcg/meta.json")); c = duckdb.connect(); st = collections.Counter(); pooled = set()
W = [w["a"] for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"]
def big(a):
    h = c.cursor().execute("select hash(?::varchar)", [a]).fetchone()[0]; r = np.frombuffer(store.get(f"src/chain/btcg/a/{h >> 52:03x}.bin"), np.dtype([("k", "<u8"), ("g", "<u4")])); i = int(np.searchsorted(r["k"], np.uint64(h)))
    if i >= len(r) or int(r["k"][i]) != h: return None
    g = int(r["g"][i]); d = store.get(f"src/chain/btcg/g/{g // m['per']:05d}.bin")[g % m["per"] * 32:][:16]; return int.from_bytes(d[:4], "little"), d[12]
with ThreadPoolExecutor(8) as ex:
    for a, x in zip(W, ex.map(big, W)):
        st["not in the period" if x is None else "at an exchange" if x[1] != 255 else "in a large service" if x[0] > 5000 else "own group"] += 1
        if x and (x[1] != 255 or x[0] > 5000): pooled.add(a)
def one(k):
    o = f"src/chain/exposure/btc/{k:02x}.jl.gz"; d = store.get(o); R = [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []; keep = [r for r in R if not (r[2] == "in" and r[3] in pooled)]
    if len(keep) < len(R): store.put(o, gzip.compress(("\n".join(json.dumps(r) for r in keep) + "\n").encode()))
    return len(R), len(keep)
with ThreadPoolExecutor(8) as ex: T = list(ex.map(one, range(256)))
print("listed addresses", dict(st), "rows before", sum(a for a, _ in T), "after", sum(b for _, b in T), flush=True)
