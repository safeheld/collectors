"""Colombia export declarations into the graph (supply-chain layer).
Exporter: permanent ID from its NIT (tax number), source_states.
Foreign buyer: no official ID in the declaration; ID minted from destination country + cleaned name (method name+country,
confidence 0.6) until matched to a registry record.
Two link classes kept separate, as the schema requires:
  shipment_evidence  (source_states)  one aggregated link per exporter-buyer pair: count, value, weight, dates, HS codes, sample refs
  trade_counterparty (buckingham_infers) only where 3+ shipments across 2+ months; never upgraded to a confirmed supplier."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = sorted(k for k, _ in store.ls("oe/") if k.startswith("oe/co-exp-") and k.endswith(".jl.gz"))
print("files", len(keys), flush=True)
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV", "THE"}
def bkey(n): return " ".join(w for w in norm(n) if w not in SUF)
exp_name, buyers, pairs = {}, {}, {}
rows = 0
for k in keys:
    try: t = gzip.decompress(store.get(k)).decode()
    except BaseException: continue
    for line in t.strip("\n").split("\n"):
        if not line: continue
        try: r = json.loads(line)
        except ValueError: continue
        nit = str(r.get("exp_nit") or "").strip().split(".")[0]; dest = str(r.get("dest") or "").strip().upper()
        dest = dest if (len(dest) == 2 and dest.isalpha()) else "ZZ"   # ZZ = destination country not stated as an ISO code
        bn = bkey(r.get("buyer"))
        if not (nit.isdigit() and bn and r.get("buyer")): continue
        rows += 1
        if r.get("exp"): exp_name[nit] = r["exp"]
        bb = company_bid("TRADE-BUYER", f"{dest}|{bn}")
        if bb not in buyers: buyers[bb] = {"name": r["buyer"], "country": dest, "city": r.get("buyer_city")}
        p = pairs.setdefault((nit, bb), {"n": 0, "fob": 0.0, "kg": 0.0, "first": "9", "last": "0", "months": set(), "hs": collections.Counter(), "refs": [], "files": set()})
        p["n"] += 1
        try: p["fob"] += float(r.get("fob") or 0); p["kg"] += float(r.get("kg") or 0)
        except ValueError: pass
        d = str(r.get("date") or "")[:8]
        if d: p["first"] = min(p["first"], d); p["last"] = max(p["last"], d); p["months"].add(d[:6])
        if r.get("hs"): p["hs"][str(r["hs"])[:6]] += 1
        if len(p["refs"]) < 5: p["refs"].append(str(r.get("form") or r.get("dex") or ""))
        p["files"].add(k)
    print("read", k.split("/")[-1][:40], "rows", rows, "pairs", len(pairs), flush=True)
W = Writer("co-trade-v1", ["entities", "ids", "links"])
for nit in {n for n, _ in pairs}:
    b = company_bid("CO-NIT", nit)
    W.put("entities", b, {"bid": b, "kind": "company", "name": exp_name.get(nit), "ids": [f"CO-NIT:{nit}"], "country": "CO", "ev": {"src": "dian-export-declarations"}})
    W.put("ids", b, {"id": f"CO-NIT:{nit}", "bid": b, "method": "official_id"})
for bb, e in buyers.items():
    W.put("entities", bb, {"bid": bb, "kind": "company", "name": e["name"], "country": None if e["country"] == "ZZ" else e["country"], "city": e["city"], "identity": "unresolved",
                           "method": "name+country", "conf": 0.6, "ev": {"src": "dian-export-declarations"}})
inferred = 0
fmt = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else None
for (nit, bb), p in pairs.items():
    a = company_bid("CO-NIT", nit)
    ev = {"src": "dian-export-declarations", "file": sorted(p["files"])[0], "files": len(p["files"]), "refs": p["refs"], "seen": fmt(p["last"])}
    rec = {"from": a, "to": bb, "type": "shipped_to", "class": "shipment_evidence", "shipments": p["n"], "fob_usd": round(p["fob"], 2),
           "kg": round(p["kg"], 1), "first_seen": fmt(p["first"]), "last_seen": fmt(p["last"]), "hs6": [h for h, _ in p["hs"].most_common(5)],
           "basis": "source_states", "conf": 1.0, "method": "official_declaration", "ev": ev}
    W.put("links", a, rec); W.put("links", bb, rec)
    if p["n"] >= 3 and len(p["months"]) >= 2:
        inf = {"from": bb, "to": a, "type": "buys_from", "class": "trade_counterparty", "basis": "buckingham_infers", "state": "inferred",
               "conf": round(min(0.95, 0.6 + 0.05 * len(p["months"])), 2), "method": "repeat_shipments", "months_active": len(p["months"]),
               "first_seen": fmt(p["first"]), "last_seen": fmt(p["last"]), "ev": ev}
        W.put("links", a, inf); W.put("links", bb, inf); inferred += 1
W.close({"rows": rows, "exporters": len({n for n, _ in pairs}), "foreign_buyers": len(buyers), "shipment_links": len(pairs), "inferred_counterparties": inferred})
