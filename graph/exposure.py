"""Sanctions exposure through ownership. Starting from companies on a sanctions list (linked by registration number),
walk down ownership: a company is flagged when a flagged owner holds 50% or more (UK share bands 50-75 or 75-100) or is its
consolidating parent (GLEIF). Up to 3 levels. Each flag carries the full evidence path. Buckingham inference, shown as such.
(Like the OFAC 50 percent rule and UK ownership tests; aggregation across several sanctioned owners is not yet applied.)"""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
@lru_cache(maxsize=4096)
def shard_text(pre):
    try: return gzip.decompress(store.get(f"src/serve/links/{pre}.jl.gz")).decode()
    except BaseException: return ""
def links_of(b):
    t = shard_text(b[3:6])
    if not t: return []
    out = []
    for line in t.strip("\n").split("\n"):
        if b not in line: continue
        try: l = json.loads(line)
        except ValueError: continue
        if l.get("from") == b or l.get("to") == b: out.append(l)
    return out
CONTROL = {"75-to-100", "50-to-75"}
seeds = {}
for i in range(NS):
    try: t = gzip.decompress(store.get(f"src/graph/sanctions-v1/links/{i:03d}.jl.gz")).decode()
    except BaseException: continue
    for line in t.strip("\n").split("\n"):
        try: l = json.loads(line)
        except ValueError: continue
        if l.get("type") == "sanctioned_as" and l.get("from"): seeds[l["from"]] = {"list": l.get("list"), "listing": l.get("to")}
print("sanctioned registered companies", len(seeds), flush=True)
W = Writer("exposure-v1", ["links"]); st = collections.Counter(); seen = set(seeds)
with ThreadPoolExecutor(16) as ex: list(ex.map(shard_text, sorted({b[3:6] for b in seeds})))   # warm the cache in parallel
print("ownership files loaded", shard_text.cache_info().currsize, flush=True)
frontier = [(b, [b], 0) for b in seeds]
while frontier:
    b, path, depth = frontier.pop()
    if depth >= 3: continue
    for l in links_of(b):
        child = None
        if l.get("type") == "controls" and l.get("from") == b and (l.get("share_band") in CONTROL or any("75-to-100" in str(c) or "50-to-75" in str(c) for c in (l.get("control") or []))) and l.get("status") != "ended":
            child, how = l.get("to"), f"owns {l.get('share_band')}%"
        elif l.get("type") in ("parent_of", "ultimate_parent_of") and l.get("from") == b:
            child, how = l.get("to"), "consolidating parent (GLEIF)"
        if not child or child in seen: continue
        seen.add(child); st[f"level_{depth + 1}"] += 1
        root = path[0]
        rec = {"from": child, "to": root, "type": "sanctions_exposure_via_ownership", "level": depth + 1, "path": path + [child], "how": how,
               "list": seeds[root]["list"], "basis": "buckingham_infers", "state": "flagged", "conf": 0.9 if depth == 0 else 0.8,
               "method": "ownership_walk_50pct", "ev": {"src": "buckingham-exposure", "seen": time.strftime("%Y-%m-%d"), "via": l.get("ev")}}
        W.put("links", child, rec); W.put("links", root, rec)
        frontier.append((child, path + [child], depth + 1))
W.close(dict(st))
