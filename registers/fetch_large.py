"""Streams one large file from the address in the environment variable FILE_URL (a one-time link, never printed) into our own storage, in pieces. Usage: fetch_large.py <folder in storage> <smallest size expected in MB>. Prints sizes only."""
import hashlib, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
to, least = sys.argv[1].strip("/"), int(sys.argv[2]) * 1_000_000; u = os.environ.get("FILE_URL", "").strip(); PIECE = 90_000_000
if not u.startswith("https://"): raise SystemExit("no address given: nothing read")
p = subprocess.Popen(["curl", "-sSL", "--fail", "--retry", "3", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", u], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); n = i = 0
while True:
    b = p.stdout.read(PIECE)
    if not b: break
    if i == 0 and b[:2] not in (b"PK", b"\x1f\x8b"): p.kill(); raise SystemExit("what came back is not a packed file: nothing kept")
    store.put(f"{to}/part-{i:04d}", b); n += len(b); i += 1; i % 10 == 0 and print("pieces", i, "MB", n // 10**6, flush=True)
if p.wait() or n < least:
    raise SystemExit(f"the file stopped part way ({n // 10**6} MB): read it again")
print("whole file kept, pieces", i, "MB", n // 10**6)
