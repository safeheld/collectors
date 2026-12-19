"""Write records as gzip JSON-lines chunks and upload each to Buckingham storage."""
import gzip, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
class Chunker:
    def __init__(self, prefix, size=300000):
        self.prefix, self.size, self.buf, self.n, self.total = prefix, size, [], 0, 0
    def add(self, rec):
        self.buf.append(rec)
        if len(self.buf) >= self.size: self.flush()
    def flush(self):
        if not self.buf: return
        body = gzip.compress(("\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in self.buf) + "\n").encode())
        store.put(f"{self.prefix}/part{self.n:04d}.jl.gz", body)
        self.total += len(self.buf); self.n += 1; self.buf = []
        print("uploaded part", self.n, "rows", self.total, flush=True)
    def close(self, meta):
        self.flush(); meta.update({"parts": self.n, "rows": self.total})
        store.put(f"{self.prefix}/meta.json", json.dumps(meta).encode())
