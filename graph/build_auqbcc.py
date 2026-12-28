"""auqbcc-v1: Australia, Queensland: every firm licensed to build or to work in the building trades, its classes and its size band, and the licences suspended or cancelled this financial year.
Queensland Building and Construction Commission, licensed contractors register, renewed every day: https://www.data.qld.gov.au/dataset/qbcc-licensed-contractors-register . Licence printed on the page: "Creative Commons Attribution 4.0". robots.txt leaves the dataset files open.
Firms are placed by their official numbers: Australian Business Number (checked) and Australian Company Number. Private persons are kept only as one-person businesses, that is with a business number of their own: name, number, licence; never the address. Site supervisors and nominees without a business number are left out. It names no director. Prints counts only.   Usage: build_auqbcc.py [test]"""
import collections, csv, io, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
P = "https://www.data.qld.gov.au/dataset/qbcc-licensed-contractors-register"; st = collections.Counter(); ev = {"src": "au-qbcc", "seen": DAY, "url": P}
page = curl(P).decode("utf-8", "replace"); F = {k: next(iter(re.findall(rf'https://www\.data\.qld\.gov\.au/dataset/[^"]*/download/{k}[^"]*\.csv', page)), None) for k in ("active_licensees", "suspensions_fytd", "cancellations_fytd")}
if not all(F.values()) or "Creative Commons Attribution 4.0" not in page: raise SystemExit("the page or its licence changed: nothing written")
def rows(k): time.sleep(1); return list(csv.DictReader(io.StringIO(curl(F[k]).decode("utf-8-sig", "replace"), newline="")))
def abn(x): x = re.sub(r"\D", "", x or ""); return x if len(x) == 11 and sum((int(c) - (i == 0)) * w for i, (c, w) in enumerate(zip(x, (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)))) % 89 == 0 else None
def acn(x): x = re.sub(r"\D", "", x or ""); return x if len(x) == 9 and (10 - sum(int(c) * w for c, w in zip(x, range(8, 0, -1))) % 10) % 10 == int(x[8]) else None
G = {}; R = rows("active_licensees")
for r in R:
    g = G.setdefault(clean(r["Licence Number"]), {"n": clean(r["Licensee Name"]).rstrip("."), "abn": abn(r["ABN"]), "acn": acn(r["ACN"]), "t": clean(r["Licence Type DESC"]), "size": None, "c": [], "g": set()})
    c = clean(r["Licence Class Type"]); c in g["c"] or g["c"].append(c); g["g"].add(clean(r["Licence Grade"])); g["size"] = g["size"] or clean(r["Financial Category DESC"]) or None
st["rows"] = len(R); st["licences"] = len(G)
if len(G) < 60_000: raise SystemExit("the file is short: nothing written")
W = writer("auqbcc-v1"); made = {}; reg = company_bid("AUTHORITY", "AU-QBCC"); W.put("entities", reg, {"bid": reg, "kind": "company", "name": "Queensland Building and Construction Commission", "country": "AU", "ev": ev})
def ent(nm, a, c, one):
    if not a and not c: return None
    k = f"AU-ABN:{a}" if a else f"AU-ACN:{c}"; b = company_bid(*k.split(":"))
    if b not in made:
        made[b] = 1; st["firms"] += 1; st["companies with a company number"] += bool(c); st["one-person businesses"] += one
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "one_person": True if one else None, "ids": [x for x in (a and f"AU-ABN:{a}", c and f"AU-ACN:{c}") if x], "country": "AU", "region": "Queensland", "ev": ev}))
        for x, s in ((a, "AU-ABN"), (c, "AU-ACN")): x and W.put("ids", b, {"id": f"{s}:{x}", "bid": b, "method": "official_id"})
    return b
for n, g in G.items():
    if g["t"] == "Individual" and not any(re.search("Contractor Licence|Builder Licence|Designer", x) for x in g["g"]): st["supervisors, nominees and tradespeople who are not a business: left out"] += 1; continue
    b = ent(g["n"], g["abn"], g["acn"], g["t"] == "Individual")
    if not b: st["no business number: " + g["t"].lower()] += 1; continue
    W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Queensland building licence: " + ", ".join(sorted(x for x in g["g"] if x)), "reference": n, "status": "active", "as_of": DAY, "classes": g["c"][:12], "size_band": g["size"], "basis": "source_states", "conf": 0.97, "method": "official_id", "ev": ev})); st["licences written"] += 1
D = collections.defaultdict(set)
for k in ("suspensions_fytd", "cancellations_fytd"):
    for r in rows(k):
        b = ent(clean(r["Licensee Name"]).rstrip("."), abn(r["ABN"]), acn(r["ACN"]), not acn(r["ACN"])); st[k] += 1
        if b: D[(b, clean(r["Status Type"]) or k[:9].title(), clean(r["Status Date"])[:10], clean(r["Licence Number"]))].add(clean(r["Licence Class Type"]))
        else: st["mark without a business number"] += 1
for (b, s, d, n), c in D.items(): W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "register_mark", "from_date": d, "what": f"Building licence {s.lower()}" + (" (it may have been given back since)" if s.lower().startswith("susp") else ""), "case": n, "classes": sorted(c)[:8], "authority": "Queensland Building and Construction Commission", "status": "recorded", "basis": "source_states", "conf": 0.97, "method": "official_id", "ev": {**ev, "as_of": d}})); st["marks written: " + s.lower()] += 1
W.close(dict(st))
