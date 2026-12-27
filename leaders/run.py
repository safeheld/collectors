"""One machine of the leadership reader: takes its two parts of the list from our storage, reads the companies' own sites (robots.txt first, a page a second a site), and saves what it found back in our storage. The log shows counts only.
Usage: run.py <machine 0..19> <minutes>"""
import gzip, json, os, subprocess, sys, threading, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "obliged_entities")); import store
m, mins = int(sys.argv[1]), int(sys.argv[2]); F, O = "/tmp/firms.jsonl", "/tmp/found.jsonl"; KEEP = f"src/names/leaders/found/{m:02d}.jl.gz"
with open(F, "wb") as f:
    P = [gzip.decompress(store.get(f"src/names/leaders/firms/{k:02d}.jl.gz")).split(b"\n") for k in (m, m + 20)]; reg = lambda l: b'"number"' in l
    for want in (True, False):   # companies with a register number first
        for L in P:
            for l in L:
                if l and reg(l) is want: f.write(l + b"\n")
old = store.get(KEEP)
if old: open(O, "wb").write(gzip.decompress(old).rstrip(b"\n") + b"\n")
def save():
    if os.path.exists(O): store.put(KEEP, gzip.compress(open(O, "rb").read()))
def often():
    while True:
        time.sleep(2400); 
        try: save()
        except BaseException as e: print("not saved this time", type(e).__name__, flush=True)
threading.Thread(target=often, daemon=True).start()
r = subprocess.run([sys.executable, os.path.join(H, "leaders_batch.py"), F, O, "--threads", "48", "--minutes", str(mins)]); save(); sys.exit(r.returncode)
