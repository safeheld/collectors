"""Count only, writes nothing: companies registered in one US state but formed in another (Delaware above all), and how many of them
have a named officer or owner in the state file that holds them. Tells us how many Delaware companies can be read back from other states."""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from concurrent.futures import ThreadPoolExecutor
ROOTS = ("us-v1", "us2-v1", "fl-v1", "nyall-v1", "reg2-v1", "more-v1")
def home(s):
    s = re.sub(r"[^A-Z]", "", (s or "").upper())
    return "DE" if s in ("DE", "DELAWARE") else s[:12]
def part(a):
    root, i = a; F = {}; n = 0
    d = store.get(f"src/graph/{root}/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if not l: continue
        n += 1
        if '"formed_in"' not in l: continue
        e = json.loads(l); h = home(e.get("formed_in")); reg = (e.get("ids") or [""])[0].partition(":")[0]
        if h and h != reg.replace("US-", ""): F[e["bid"]] = (reg, h)
    led = set(); d = store.get(f"src/graph/{root}/links/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if l and ('"officer_of"' in l or '"controls"' in l or '"owns"' in l):
            t = json.loads(l).get("to")
            if t in F: led.add(t)
    return root, n, F, led
st = collections.Counter(); by = collections.Counter(); tot = collections.Counter()
for root, n, F, led in ThreadPoolExecutor(16).map(part, [(r, i) for r in ROOTS for i in range(NS)]):
    tot[root] += n
    for b, (reg, h) in F.items():
        st["formed elsewhere"] += 1; st["formed in Delaware"] += h == "DE"; by[(root, reg, "DE" if h == "DE" else "other")] += 1
        if b in led: st["formed elsewhere, person named"] += 1; st["formed in Delaware, person named"] += h == "DE"; by[(root, reg, "DE named" if h == "DE" else "other named")] += 1
print("companies read", dict(tot), flush=True); print("TOTAL", dict(st), flush=True)
for k, v in sorted(by.items()): print(k, v)
