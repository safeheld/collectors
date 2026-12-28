"""One machine of the leadership reader: takes its two parts of the list from our storage, reads the companies' own sites (robots.txt first, a page a second a site), and saves what it found back in our storage. The log shows counts only.
Usage: run.py <machine 0..19> <minutes>"""
import gzip, json, os, subprocess, sys, threading, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "obliged_entities")); import store
m, mins = int(sys.argv[1]), int(sys.argv[2]); F = "/tmp/firms.jsonl"; KEEP = f"src/names/leaders/found/{m:02d}.jl.gz"
with open(F, "wb") as f:
    P = [gzip.decompress(store.get(f"src/names/leaders/firms/{k:02d}.jl.gz")).split(b"\n") for k in (m, m + 20)]; reg = lambda l: b'"number"' in l
    for want in (True, False):   # companies with a register number first
        for L in P:
            for l in L:
                if l and reg(l) is want: f.write(l + b"\n")
old = store.get(KEEP); old = gzip.decompress(old).rstrip(b"\n") + b"\n" if old else b""; N = 4   # four readers side by side: one alone waits for the sites most of its time (5 sites a second on 28 December 2026)
OF = [f"/tmp/found{i}.jsonl" for i in range(N)]
for p in OF: open(p, "wb").write(old)   # what was read before is not read again
def new(p):
    with open(p, "rb") as f: f.seek(len(old)); b = f.read()
    return b[:b.rfind(b"\n") + 1]   # whole lines only
def save(): store.put(KEEP, gzip.compress(old + b"".join(map(new, OF))))
def often():
    while True:
        time.sleep(1500)
        try: save()
        except BaseException as e: print("not saved this time", type(e).__name__, flush=True)
threading.Thread(target=often, daemon=True).start()
R = [subprocess.Popen([sys.executable, os.path.join(H, "leaders_batch.py"), F, p, "--part", f"{i + 1}/{N}", "--threads", "64", "--minutes", str(mins)]) for i, p in enumerate(OF)]
for r in R: r.wait()
save(); sys.exit(max(r.returncode for r in R))
