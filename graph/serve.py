"""Serving layer: re-partitions every graph build into 4,096 small files (by the first three hex characters of the
permanent ID) so one entity and its links can be read quickly. Output: src/serve/{entities|links}/{xyz}.jl.gz"""
import gzip, os, sys, time, json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3})
print("builds", builds, flush=True)
def up(a): store.put(*a)
n = 0
with ThreadPoolExecutor(8) as ex:
    for i in range(NS):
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
                        bid = obj["bid"]; keys = {bid[3:6]}
                    else:
                        l = obj; keys = {x[3:6] for x in (l.get("from"), l.get("to"), *(l.get("candidates") or [])) if x and shard(x) == i}
                    for k in keys: buckets.setdefault(k, []).append(line)
            for k, lines in buckets.items():
                ex.submit(up, (f"src/serve/{kind}/{k}.jl.gz", gzip.compress(("\n".join(lines) + "\n").encode())))
                n += 1
        if i % 32 == 31: print("shards", i + 1, "files", n, flush=True)
store.put("src/serve/meta.json", json.dumps({"builds": builds, "files": n, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
print("serve files", n, flush=True)
