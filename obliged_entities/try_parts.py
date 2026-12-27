"""Saves one file larger than a single call may carry, reads it back and compares. Then leaves a few bytes in its place. Prints sizes only."""
import hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import store
d = os.urandom(131_000_000); store.put("st/try-parts", d); b = store.get("st/try-parts")
print("saved", len(d), "read", len(b or b""), "same", hashlib.sha256(d).digest() == hashlib.sha256(b or b"").digest(), flush=True); store.put("st/try-parts", b"tried"); assert b == d
