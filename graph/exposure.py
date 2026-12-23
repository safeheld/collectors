"""Sanctions exposure through ownership. Starting from companies on a sanctions list (linked by registration number),
walk down ownership: a company is flagged when a flagged owner holds 50% or more (UK share bands 50-75 or 75-100) or is its
consolidating parent (GLEIF). Up to 3 levels. Each flag carries the full evidence path. Buckingham inference, shown as such.
(Like the OFAC 50 percent rule and UK ownership tests. Holdings of several sanctioned owners are added up: a company whose
sanctioned owners together hold 50% or more is flagged, counting each share band at its lower bound.)"""
import re, gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from functools import lru_cache
from multiprocessing import get_context
@lru_cache(maxsize=8)
def shard_text(pre):
    try: return gzip.decompress(store.get(f"src/serve/links4/{pre}.jl.gz")).decode()
    except BaseException: return ""
TYPES = {"controls", "beneficial_owner_of", "parent_of", "ultimate_parent_of"}
def links_of(b):   # what this company owns or stands over
    t = shard_text(b[3:7])
    if not t: return []
    out = []
    for line in t.strip("\n").split("\n"):
        if b not in line: continue
        try: l = json.loads(line)
        except ValueError: continue
        if l.get("from") == b and l.get("type") in TYPES: out.append(l)
    return out
CONTROL = {"75-to-100", "50-to-75", "50-to-67", "67-to-90", "90-to-100", "100%"}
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
frontier = sorted([(b, [b], 0) for b in seeds], key=lambda x: x[0][3:7])
LOW = {"25-to-50": 25, "50-to-75": 50, "75-to-100": 75, "100%": 100}
agg = collections.defaultdict(dict)   # company -> {sanctioned or flagged owner: lowest share held}
def share_low(l):
    if l.get("share_pct") not in (None, ""):
        try: return float(l["share_pct"])
        except (TypeError, ValueError): return None
    if l.get("share_band") in LOW: return LOW[l["share_band"]]
    m = re.match(r"(\d+)-to-\d+$", str(l.get("share_band") or ""))
    if m: return int(m.group(1))
    for c in l.get("control") or []:
        for k, v in LOW.items():
            if k in str(c): return v
    return None
def walk():   # one level at a time, each level read by 16 processes; files are grouped so one is read once
  global frontier
  while frontier:
   level, frontier = sorted((x for x in frontier if x[2] < 3), key=lambda x: x[0][3:7]), []
   with get_context("fork").Pool(16) as pool: found = pool.map(links_of, [x[0] for x in level], chunksize=8)
   for (b, path, depth), ls in zip(level, found):
    for l in ls:
        child = None
        if l.get("type") in ("controls", "beneficial_owner_of") and l.get("from") == b and l.get("status") != "ended":
            pct = share_low(l)
            if pct and l.get("to"): agg[l["to"]][b] = (pct, path)
            if pct and pct >= 50 and l.get("to") not in seen:
                child, how = l.get("to"), f"owns {pct:g}% or more"
        elif l.get("type") in ("parent_of", "ultimate_parent_of") and l.get("from") == b and (l.get("pct") is None or l["pct"] >= 50):
            child, how = l.get("to"), "consolidating parent (GLEIF)" if "gleif" in str((l.get("ev") or {}).get("src")) else "parent company, as filed"
        if not child or child in seen: continue
        seen.add(child); st[f"level_{depth + 1}"] += 1
        root = path[0]
        rec = {"from": child, "to": root, "type": "sanctions_exposure_via_ownership", "level": depth + 1, "path": path + [child], "how": how,
               "list": seeds[root]["list"], "basis": "buckingham_infers", "state": "flagged", "conf": 0.9 if depth == 0 else 0.8,
               "method": "ownership_walk_50pct", "ev": {"src": "buckingham-exposure", "seen": time.strftime("%Y-%m-%d"), "via": l.get("ev")}}
        W.put("links", child, rec); W.put("links", root, rec)
        frontier.append((child, path + [child], depth + 1))
walk()
# add up holdings of several sanctioned or flagged owners; flag where together they reach 50%, then walk on from there
for rnd in range(3):
    new = 0
    for child, owners in list(agg.items()):
        if child in seen or len(owners) < 2: continue
        total = sum(p for p, _ in owners.values())
        if total < 50: continue
        seen.add(child); new += 1; st["aggregate_flags"] += 1
        roots = sorted({path[0] for _, path in owners.values()})
        rec = {"from": child, "to": roots[0], "type": "sanctions_exposure_via_ownership", "level": 1, "path": [roots[0], child],
               "how": f"{len(owners)} sanctioned or flagged owners together hold at least {total:g}%",
               "owners": [{"owner": o, "share_at_least": p} for o, (p, _) in owners.items()], "list": seeds.get(roots[0], {}).get("list"),
               "basis": "buckingham_infers", "state": "flagged", "conf": 0.8, "method": "ownership_aggregate_50pct",
               "ev": {"src": "buckingham-exposure", "seen": time.strftime("%Y-%m-%d")}}
        W.put("links", child, rec)
        for r in roots: W.put("links", r, rec)
        frontier.append((child, [roots[0], child], 1))
    if not new: break
    walk()
W.close(dict(st))
