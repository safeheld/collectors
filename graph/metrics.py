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
# depth: which companies carry intelligence beyond a name (bit per dimension, in a hashed byte table)
import hashlib
DS = 1 << 30; depth = bytearray(DS)
def mark(b, bit): depth[int(b[3:11], 16) & (DS - 1) if b.startswith("co_") else int(hashlib.md5(b.encode()).hexdigest()[:8], 16) & (DS - 1)] |= bit
DIM = {"controls": (1, "to"), "beneficial_owner_of": (1, "to"), "officer_of": (2, "to"), "holds_licence": (4, "from"), "supervised_by": (4, "from"),
       "buys_from": (8, "both"), "shipped_to": (8, "both"), "parent_of": (32, "to"), "ultimate_parent_of": (32, "to"), "branch_parent_of": (32, "from"),
       "event": (16, "from"), "sanctioned_as": (16, "from"), "sanctions_exposure_via_ownership": (16, "from")}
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
            dd = DIM.get(l.get("type"))
            if dd:
                for side in (("from", "to") if dd[1] == "both" else (dd[1],)):
                    x = l.get(side)
                    if x and x.startswith("co_"): mark(x, dd[0])
            ev = l.get("ev") or {}
            if ev.get("src"): m["with_source"] += 1
            if ev.get("src") and (ev.get("seen") or ev.get("file") or l.get("valid_from") or l.get("first_seen")): m["with_source_and_date"] += 1
            m["basis_" + str(l.get("basis"))] += 1
            if to and to in country and f in country and country[to] != country[f] and l.get("type") != "holds_licence":
                m["cross_border_links"] += 1; xb_types[l.get("type")] += 1; xb_ent.add(f); xb_ent.add(to)
    print("links read", b, m["links"], flush=True)
import numpy as np
a = np.frombuffer(bytes(depth), dtype=np.uint8); nz = a[a > 0]
dims = lambda v: sum(((v >> k) & 1) for k in (0, 1, 2, 3, 4, 5))
cnt = np.zeros(len(nz), dtype=np.uint8)
for k in range(6): cnt += (nz >> k) & 1
depth_out = {"companies_with_any_intelligence": int(len(nz)), "with_ownership": int(((nz & 1) > 0).sum()), "with_officers": int(((nz & 2) > 0).sum()),
             "with_licence_or_supervision": int(((nz & 4) > 0).sum()), "with_trade_relationships": int(((nz & 8) > 0).sum()),
             "with_risk_events_news_or_sanctions": int(((nz & 16) > 0).sum()), "with_group_structure": int(((nz & 32) > 0).sum()),
             "with_two_or_more_dimensions": int((cnt >= 2).sum()), "with_three_or_more_dimensions": int((cnt >= 3).sum())}
print("depth", depth_out, flush=True)
out = {"depth": depth_out, "builds": builds, "entities": sum(kinds.values()), "entity_kinds": dict(kinds), "entities_with_country": len(country),
       **dict(m), "link_types": dict(types), "cross_border_link_types": dict(xb_types), "entities_with_cross_border_link": len(xb_ent),
       "pct_with_source_and_date": round(100 * m["with_source_and_date"] / max(m["links"], 1), 2),
       "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
store.put("src/graph/metrics.json", json.dumps(out).encode())
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}), flush=True)
