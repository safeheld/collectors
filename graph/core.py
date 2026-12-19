"""Buckingham graph core (see GRAPH-SCHEMA.md). Permanent IDs, links with provenance, sharded output."""
import hashlib, json, gzip, os, re, unicodedata, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
NS = 256
def h16(s): return hashlib.sha1(s.encode()).hexdigest()[:16]
def company_bid(scheme, value): return "co_" + h16(f"{scheme}:{value.strip().upper()}")
def person_bid(key): return "pe_" + h16(key)
def shard(bid): return int(bid[3:5], 16)
def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]+", " ", s).split()
class Writer:
    """Appends records to per-shard temp files, then gzips and uploads them."""
    def __init__(self, root, kinds):
        self.root, self.tmp = root, f"/tmp/graph/{root.replace('/', '_')}"
        os.makedirs(self.tmp, exist_ok=True)
        self.f = {(k, i): open(f"{self.tmp}/{k}-{i:03d}.jl", "a") for k in kinds for i in range(NS)}
        self.counts = {k: 0 for k in kinds}
    def put(self, kind, bid, rec):
        self.f[(kind, shard(bid))].write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"); self.counts[kind] += 1
    def close(self, meta):
        for fh in self.f.values(): fh.close()
        for (k, i) in self.f:
            p = f"{self.tmp}/{k}-{i:03d}.jl"
            if os.path.getsize(p): store.put(f"src/graph/{self.root}/{k}/{i:03d}.jl.gz", gzip.compress(open(p, "rb").read()))
        meta.update({"counts": self.counts, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        store.put(f"src/graph/{self.root}/meta.json", json.dumps(meta).encode()); print("graph", self.root, self.counts, flush=True)
