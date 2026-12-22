"""Colombia's export declarations into the graph: who sells what to whom, from the customs authority's own files (DIAN, 2019 on).
Exporter: permanent ID from its tax number. Foreign buyer: no official ID in the declaration, so it is filed under its country and name
until matched to a register.
Value: the files hold both shipment authorisations and the final export declarations that settle them. Only final declarations are
added up, each once; a pair that has none yet carries its authorised value and says so. Amounts whose decimal point was lost when the
authority saved a file as a spreadsheet are put right against the usual price per kilo of the product, and left out when they cannot be.
Two link classes: shipped_to (source_states), one per exporter and buyer; buys_from (buckingham_infers) for 3 or more shipments in 2 or
more months. Prints counts only."""
import gzip, html, json, math, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = sorted(k for k, _ in store.ls("oe/") if k.startswith("oe/co-exp-") and k.endswith(".jl.gz")); print("files", len(keys), flush=True)
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV", "THE"}
NOBODY = {"A LA ORDEN", "LA ORDEN", "ORDEN", "TO ORDER", "TO THE ORDER", "VARIOS", "CLIENTES VARIOS", "NO APLICA", "N A", "NA", "SIN NOMBRE", "NO REGISTRA"}
def bkey(n): return " ".join(w for w in norm(n) if w not in SUF)
def rows(k):
    try: t = gzip.decompress(store.get(k)).decode()
    except BaseException: print("unreadable", k, flush=True); return
    for line in t.strip("\n").split("\n"):
        if line:
            try: yield json.loads(line)
            except ValueError: pass
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0
def hs(r):   # the leading zero of a product code is lost when a file is saved as a spreadsheet
    h = "".join(ch for ch in str(r.get("hs") or "").split(".")[0] if ch.isdigit()); return h.zfill(10) if len(h) == 9 else h
price = collections.defaultdict(list)
for k in keys[::7]:
    for r in rows(k):
        f, w = r.get("fob"), fl(r.get("kg")); h = hs(r)[:4]
        if isinstance(f, str) and fl(f) > 50 and w > 1 and len(price[h]) < 4000: price[h].append(fl(f) / w)
med = {h: sorted(v)[len(v) // 2] for h, v in price.items() if len(v) >= 15}; print("products with a usual price", len(med), flush=True); st = collections.Counter()
def amount(r):   # value in US dollars and weight, or None where the figure cannot be trusted
    rf, rk = r.get("fob"), r.get("kg"); f, w, m = fl(rf), fl(rk), med.get(hs(r)[:4])
    if isinstance(rf, int) and f >= 1e6 and f % 10000 == 0 and isinstance(rk, int) and w >= 1e6 and w % 10000 == 0: f, w = f / 1e6, w / 1e6; st["decimals_restored"] += 1
    elif isinstance(rf, int) and m and w > 0 and f / w > 30 * m:
        s = min((1, 10, 100, 1000, 1e6), key=lambda s: abs(math.log(f / s / w / m))); f /= s; st["decimals_restored"] += 1
    if f > 6e8 or (m and w > 0 and f > 1e5 and f / w > 1000 * m): st["value_not_plausible"] += 1; return None, None
    return f, (w if w < 5e8 and not (m and f > 0 and w > 1e5 and f / w < m / 2000) else None)
exp_name, buyer, pairs, votes, seen, auth = {}, {}, {}, collections.defaultdict(collections.Counter), set(), set(); bycode = collections.defaultdict(set)
for k in keys:
    tot = 0.0
    for r in rows(k):
        if "&" in str(r.get("buyer") or ""): r["buyer"] = " ".join(html.unescape(str(r["buyer"])).split())
        nit = str(r.get("exp_nit") or "").strip().split(".")[0]; bn = bkey(r.get("buyer")); st["rows"] += 1
        if not (nit.isdigit() and bn): continue
        if " ".join(norm(r["buyer"])) in NOBODY: st["buyer_not_named"] += 1; continue
        final = bool(r.get("dex")); h = hs(r)[:6]; d = str(r.get("date") or "")[:8]; dest = str(r.get("dest") or "").strip().upper().split(".")[0]; dest = dest if len(dest) == 2 and dest.isalpha() or dest.isdigit() else ""
        if final: u = hash((str(r.get("form") or r["dex"]), str(r.get("serie")))); again = u in seen; seen.add(u)
        else: u = hash((nit, bn, h, str(r.get("fob")), str(r.get("kg")), d)); again = u in auth; auth.add(u)
        if again: st["same_declaration_again"] += 1; continue
        if r.get("exp"): exp_name[nit] = r["exp"]
        bb = (dest, bn); bycode[bn].add(dest)
        if bb not in buyer: buyer[bb] = (r["buyer"], r.get("buyer_city"))
        p = pairs.setdefault((nit, bb), {"n": [0, 0], "v": [0.0, 0.0], "kg": [0.0, 0.0], "first": "9", "last": "0", "months": set(), "hs": collections.Counter(), "refs": [], "files": set()}); q = 0 if final else 1; p["n"][q] += 1
        f, w = amount(r); p["v"][q] += f or 0; p["kg"][q] += w or 0; tot += (f or 0) if final else 0; st["final" if final else "authorisation"] += 1
        if d: p["first"] = min(p["first"], d); p["last"] = max(p["last"], d); p["months"].add(d[:6])
        if h: p["hs"][h] += 1
        if len(p["refs"]) < 5: p["refs"].append(str(r.get("form") or r.get("dex") or ""))
        p["files"].add(k)
    st["usd_bn_x100"] += int(tot / 1e7); print("read", k.split("/")[-1][:46], "pairs", len(pairs), "declared USD bn", round(tot / 1e9, 2), flush=True)
del seen, auth
# older files give the authority's own country number: read its meaning from buyers that also appear with the international code
for bn, c in bycode.items():
    a, z = [x for x in c if x.isdigit()], [x for x in c if x.isalpha()]
    if len(a) == 1 and len(z) == 1: votes[a[0].zfill(3)][z[0]] += 1
CODE = {n: v.most_common(1)[0][0] for n, v in votes.items() if v.most_common(1)[0][1] >= 5 and v.most_common(1)[0][1] >= 0.6 * sum(v.values())}; print("country numbers read", len(CODE), {n: CODE[n] for n in sorted(CODE)[:80]}, flush=True)
iso = lambda d: d if d.isalpha() and d else CODE.get(d.zfill(3), "ZZ") if d else "ZZ"
M, who = {}, {}
for (nit, (d, bn)), p in pairs.items():
    c = iso(d)
    if c == "ZZ":   # country not given: the one country this buyer has elsewhere
        o = {iso(x) for x in bycode[bn]} - {"ZZ"}; c = o.pop() if len(o) == 1 else "ZZ"
    bb = company_bid("TRADE-BUYER", f"{c}|{bn}"); who.setdefault(bb, (*buyer[(d, bn)], c)); m = M.get((nit, bb))
    if m is None: M[(nit, bb)] = p; continue
    for f in ("n", "v", "kg"): m[f] = [x + y for x, y in zip(m[f], p[f])]
    m["first"] = min(m["first"], p["first"]); m["last"] = max(m["last"], p["last"]); m["months"] |= p["months"]; m["hs"] += p["hs"]; m["refs"] = (m["refs"] + p["refs"])[:5]; m["files"] |= p["files"]
W = Writer("co-trade-v1", ["entities", "ids", "links"]); W.allow_shrink = True
for nit in {n for n, _ in M}:
    b = company_bid("CO-NIT", nit); W.put("entities", b, {"bid": b, "kind": "company", "name": exp_name.get(nit), "ids": [f"CO-NIT:{nit}"], "country": "CO", "ev": {"src": "dian-export-declarations"}}); W.put("ids", b, {"id": f"CO-NIT:{nit}", "bid": b, "method": "official_id"})
for bb in {b for _, b in M}:
    n, city, c = who[bb]; W.put("entities", bb, {"bid": bb, "kind": "company", "name": n, "country": None if c == "ZZ" else c, "city": city, "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": {"src": "dian-export-declarations"}})
inferred = 0; fmt = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else None
for (nit, bb), p in M.items():
    a = company_bid("CO-NIT", nit); q = 0 if p["v"][0] > 0 else 1; ev = {"src": "dian-export-declarations", "file": sorted(p["files"])[0], "files": len(p["files"]), "refs": p["refs"], "seen": fmt(p["last"])}
    rec = {"from": a, "to": bb, "type": "shipped_to", "class": "shipment_evidence", "shipments": p["n"][q] or sum(p["n"]), "fob_usd": round(p["v"][q], 2), "value_basis": "final export declarations" if q == 0 else "shipment authorisations", "kg": round(p["kg"][q], 1),
           "first_seen": fmt(p["first"]), "last_seen": fmt(p["last"]), "hs6": [h for h, _ in p["hs"].most_common(5)], "basis": "source_states", "conf": 1.0, "method": "official_declaration", "ev": ev}
    W.put("links", a, rec); W.put("links", bb, rec); st["pairs_final" if q == 0 else "pairs_authorised"] += 1
    if sum(p["n"]) >= 3 and len(p["months"]) >= 2:
        inf = {"from": bb, "to": a, "type": "buys_from", "class": "trade_counterparty", "basis": "buckingham_infers", "state": "inferred", "conf": round(min(0.95, 0.6 + 0.05 * len(p["months"])), 2), "method": "repeat_shipments", "months_active": len(p["months"]),
               "first_seen": fmt(p["first"]), "last_seen": fmt(p["last"]), "ev": ev}
        W.put("links", a, inf); W.put("links", bb, inf); inferred += 1
print("colombia", dict(st), flush=True); W.close({**st, "exporters": len({n for n, _ in M}), "foreign_buyers": len({b for _, b in M}), "shipment_links": len(M), "inferred_counterparties": inferred})
