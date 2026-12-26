"""wacon-v1: owners and officers of licensed contractors in Washington State, from the Department of Labor & Industries ("principals are owners associated with a registered license number"),
whole files, new every day: https://data.wa.gov/d/4xk5-x9j6 (principals) and https://data.wa.gov/d/m8qx-ubtq (licences: town and ZIP code). Open Data Commons Public Domain Dedication and License.
Company number: the state's Unified Business Identifier (UBI). One-person firms are left out. Kept of an address: town, state, ZIP code. Prints counts only.   Usage: build_wacon.py [test] [row limit]"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
st = collections.Counter(); ev = {"src": "us-wa-lni", "seen": DAY, "url": "https://data.wa.gov/d/4xk5-x9j6"}; CO, P, AT = {}, {}, {}; most = int(ARGS[0]) if ARGS else None
for r in socrata("data.wa.gov", "m8qx-ubtq", limit=most):
    u = re.sub(r"\D", "", r.get("ubi") or "")
    if len(u) == 9 and (u not in AT or r.get("statuscode") == "A"): AT[u] = (clean(r.get("city")).title(), clean(r.get("state")).upper()[:2], re.sub(r"\D", "", r.get("zip") or "")[:5], clean(r.get("contractorlicensestatus")).title())
for r in socrata("data.wa.gov", "4xk5-x9j6", limit=most):
    st["rows"] += 1; ubi = re.sub(r"\D", "", r["ubi"] or ""); who = clean(r["principalname"]); nm = clean(r["businessname"])
    if (r["businesstypecode"] or "").strip() in ("I", ""): st["one-person firms left out"] += 1; continue
    if len(ubi) != 9 or not nm: st["no state number"] += 1; continue
    if len(who) < 4: st["no name"] += 1; continue
    end = iso(r.get("enddate")); start = iso(r["startdate"]); CO.setdefault(ubi, (nm, clean(r["businesstypecodedesc"]))); k = (ubi, " ".join(sorted(norm(who)))); o = P.get(k)
    if o is None or (o[2] and (not end or end > o[2])): P[k] = (who, min(filter(None, (start, o and o[1])), default=None), end)
W = writer("wacon-v1"); live, seen = set(), set()
for ubi, (nm, form) in CO.items():
    b = company_bid("US-WA", ubi); t, s, z, lic = AT.get(ubi) or (None,) * 4; st["with town and ZIP code"] += bool(z)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"US-WA:{ubi}"], "country": "US", "region": s or "WA", "city": t, "postcode": z, "legal_form": form, "activity": "Contractor licensed in Washington State" + (f" (licence {lic.lower()})" if lic else ""), "ev": ev})); W.put("ids", b, {"id": f"US-WA:{ubi}", "bid": b, "method": "official_id"}); st["companies"] += 1
for (ubi, k), (who, start, end) in P.items():
    b = company_bid("US-WA", ubi)
    if is_org(who) and not re.search(r"^[^,]+, \w+( \w+)?$", who): x = foreign.bid("US", None, who)[0]; meth = "country+name"; rec = {"bid": x, "kind": "company", "name": who, "country": "US", "identity": "unresolved", "ev": ev}; st["principals that are firms"] += 1
    else: x = person_bid(f"US-WA-LOCAL:{ubi}|{k}"); meth = "unresolved_local"; rec = {"bid": x, "kind": "person", "name": person_name(who), "method": meth}; st["principals that are people"] += 1
    if x not in seen: seen.add(x); W.put("entities", x, rec)
    if not end: live.add(ubi)
    link(W, {"from": x, "to": b, "type": "officer_of", "role": "Principal (owner or officer named on the contractor licence)", "from_date": start, "to_date": end, "status": "ended" if end else "active", "basis": "source_states", "conf": 0.9, "method": meth, "ev": ev})
st["companies with a current principal"] = len(live)
if not TEST and st["companies"] < 70000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
