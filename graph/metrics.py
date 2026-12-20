"""Graph health metrics for the CEO report: entities, links, provenance share, cross-border connections.
Prints counts only. Writes src/graph/metrics.json."""
import gzip, json, os, sys, collections, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3})
print("builds", builds, flush=True)
CC = {"FRANCE": "FR", "UNITED KINGDOM": "GB", "ENGLAND": "GB", "SCOTLAND": "GB", "WALES": "GB", "NORTHERN IRELAND": "GB", "ENGLAND AND WALES": "GB", "UK": "GB"}
def cc(e):
    c = (e.get("country") or "").strip().upper()
    return CC.get(c, c[:2] if len(c) == 2 else c) or None
country, kinds = {}, collections.Counter()
for b in builds:
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            try: e = json.loads(line)
            except ValueError: continue
            bid = e["bid"]
            if bid not in country: kinds[e.get("kind")] += 1
            c = cc(e)
            if c: country[bid] = c
    print("entities read", b, len(country), flush=True)
m = collections.Counter(); xb_ent = set(); types = collections.Counter(); xb_types = collections.Counter()
for b in builds:
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/links/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            try: l = json.loads(line)
            except ValueError: m["bad_lines"] += 1; continue
            f, to = l.get("from"), l.get("to")
            if not f or shard(f) != i: continue          # count each link once (stored under its 'from' shard)
            m["links"] += 1; types[l.get("type")] += 1
            ev = l.get("ev") or {}
            if ev.get("src"): m["with_source"] += 1
            if ev.get("src") and (ev.get("seen") or ev.get("file") or l.get("valid_from") or l.get("first_seen")): m["with_source_and_date"] += 1
            m["basis_" + str(l.get("basis"))] += 1
            if to and to in country and f in country and country[to] != country[f] and l.get("type") != "holds_licence":
                m["cross_border_links"] += 1; xb_types[l.get("type")] += 1; xb_ent.add(f); xb_ent.add(to)
    print("links read", b, m["links"], flush=True)
out = {"builds": builds, "entities": sum(kinds.values()), "entity_kinds": dict(kinds), "entities_with_country": len(country),
       **dict(m), "link_types": dict(types), "cross_border_link_types": dict(xb_types), "entities_with_cross_border_link": len(xb_ent),
       "pct_with_source_and_date": round(100 * m["with_source_and_date"] / max(m["links"], 1), 2),
       "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
store.put("src/graph/metrics.json", json.dumps(out).encode())
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}), flush=True)
