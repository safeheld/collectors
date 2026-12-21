"""Serving layer: re-partitions every graph build into 4,096 small files (by the first three hex characters of the
permanent ID) so one entity and its links can be read quickly. Output: src/serve/{entities|links}/{xyz}.jl.gz"""
import gzip, os, sys, time, json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3})
print("builds", builds, flush=True)
def up(a): store.put(*a)
# optional split across parallel jobs: serve.py <job> <jobs>
JOB, JOBS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
n = 0
NAMEDIR = "/tmp/names"; os.makedirs(NAMEDIR, exist_ok=True); nfh = {}
def name_out(e):
    if e.get("name_en") and e.get("name_en") != e.get("name"):   # also index the English name (e.g. Japanese companies)
        name_out({**e, "name": e["name_en"], "name_en": None})
    w = norm(e.get("name"))
    if not w or e.get("kind") not in ("company", "person", "regulator", "registration"): return
    k = "".join(ch for ch in " ".join(w) if ch.isalnum())[:3]
    if len(k) < 2: return
    if k not in nfh: nfh[k] = open(f"{NAMEDIR}/{k}.jl", "a")
    nfh[k].write(json.dumps({"b": e["bid"], "n": e.get("name"), "c": e.get("country"), "k": e.get("kind")}, ensure_ascii=False) + "\n")
with ThreadPoolExecutor(8) as ex:
    for i in range(JOB, NS, JOBS):
        for kind in ("entities", "links"):
            buckets = {}
            for b in builds:
                try: t = gzip.decompress(store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")).decode()
                except BaseException: continue
                for line in t.strip("\n").split("\n"):
                    if not line: continue
                    # a link is stored in the shard of each end; place it under every end that falls in this shard
                    try: obj = json.loads(line)
                    except ValueError: continue
                    if kind == "entities":
                        bid = obj["bid"]; keys = {bid[3:6]}; name_out(obj)
                    else:
                        l = obj; keys = {x[3:6] for x in (l.get("from"), l.get("to"), *(l.get("candidates") or [])) if x and shard(x) == i}
                    for k in keys: buckets.setdefault(k, []).append(line)
            for k, lines in buckets.items():
                ex.submit(up, (f"src/serve/{kind}/{k}.jl.gz", gzip.compress(("\n".join(lines) + "\n").encode())))
                n += 1
        if i % 32 == 31: print("shards", i + 1, "files", n, flush=True)
for f in nfh.values(): f.close()
names = sorted(os.listdir(NAMEDIR))
with ThreadPoolExecutor(8) as ex2:
    for fn in names: ex2.submit(up, ((f"src/serve/names/{fn[:-3]}.jl.gz" if JOBS == 1 else f"src/serve/names/{fn[:-3]}.{JOB}.jl.gz"), gzip.compress(open(f"{NAMEDIR}/{fn}", "rb").read())))
print("name files", len(names), flush=True)
store.put(f"src/serve/meta{'' if JOBS == 1 else '.' + str(JOB)}.json", json.dumps({"builds": builds, "files": n, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
print("serve files", n, flush=True)
