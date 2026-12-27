"""cator-v1: the people behind Toronto's restaurants, shops, salons, garages and trades that belong to a person or partners: City of Toronto, Municipal Licensing and Standards, business licences and permits (160,000 lines since the 1970s, renewed daily).
Open Government Licence - Toronto (commercial use allowed, with the source named): https://open.toronto.ca/dataset/municipal-licensing-and-standards-business-licences-and-permits/ . Read through the city's own data interface, which its robots file allows.
Taken: a licence with a trade name whose holder is one to four persons ("SMITH, JOHN/SMITH, ANN"). A licence held by a company names no person and is counted only. Personal licences (drivers, single tradesmen) have no trade name and are left out.
Kept: trade name, kind, day issued, day cancelled, holders' names. Not kept: telephone, street, plate. Prints counts only.   Usage: build_cator.py [test]"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readkit; from readkit import *
from firmname import firm
st = collections.Counter(); PAGE = "https://open.toronto.ca/dataset/municipal-licensing-and-standards-business-licences-and-permits/"; API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/"
FIELDS = "_id,Category,Licence%20No.,Operating%20Name,Issued,Client%20Name,Licence%20Address%20Line%202,Cancel%20Date,Last%20Record%20Update"
CORP = re.compile(r"\b(INC|INCORPORATED|LTD|LTEE|LIMITED|CORP|CORPORATION|LLC|LP|LLP|ONTARIO|CANADA|CO|COMPANY|ASSOCIATION|ASSOC|CLUB|CHURCH|LEGION|SOCIETY|CENTRE|CENTER|UNIVERSITY|COLLEGE|CITY|TRUST|FOUNDATION|ENTERPRISES?|HOLDINGS|SERVICES?|RESTAURANTS?|ESTATE)\b"); DRIVER = re.compile(r"DRIVER|MASTER PLUMBER|MASTER ELECTRICIAN|^TAXICAB (OWNER|DRIVER)|PRACTITIONER|HOLISTIC PRACT|COLLECTOR.*PERSON")
def persons(c):   # "SMITH, JOHN A/SMITH, ANN" -> the names, or nothing when one of them is not a person's
    L = [clean(x).strip(" ,.") for x in re.split(r"\s*[/;&]\s*|\s+AND\s+", clean(c).upper()) if clean(x)]; o = []
    if not 1 <= len(L) <= 4: return []
    for x in L:
        n = norm(x)
        if re.search(r"\d", x) or CORP.search(" ".join(n)) or firm(x) or not 2 <= len(n) <= 5 or len(max(n, key=len)) < 2: return []
        a, comma, b = x.partition(","); o.append(clean(f"{b} {a}" if comma and b.strip() else x).title())
    return o
rid = next(r["id"] for r in json.loads(curl(API + "package_show?id=municipal-licensing-and-standards-business-licences-and-permits", 120))["result"]["resources"] if r.get("datastore_active")); B = {}; off = 0
while True:
    R = json.loads(curl(f"{API}datastore_search?resource_id={rid}&limit=20000&offset={off}&sort=_id&fields={FIELDS}", 300))["result"]["records"]
    for r in R:
        st["licences"] += 1; nm = clean(r["Operating Name"]).strip(" ,."); cat = clean(r["Category"]).upper(); who = persons(r["Client Name"])
        if not who: st["held by a company (no person named)" if clean(r["Client Name"]) else "no holder"] += 1; continue
        if len(nm) < 3 or DRIVER.search(cat): st["held by a person, no trade name, or a personal licence"] += 1; continue
        w = norm(nm); own = {t for x in who for t in norm(x)}
        if not set(w) - own: st["trades in his own name"] += 1; continue
        k = (" ".join(w), "/".join(sorted(" ".join(sorted(norm(x))) for x in who))); a, z = iso(r["Issued"]), iso(r["Cancel Date"]); town = re.sub(r",.*", "", clean(r["Licence Address Line 2"])).title()
        o = B.setdefault(k, {"n": nm, "who": who, "cat": cat.capitalize(), "a": a, "z": None, "open": False, "town": town, "ids": [], "u": None}); o["a"] = min(filter(None, (o["a"], a)), default=None); o["open"] |= not z; o["z"] = max(filter(None, (o["z"], z)), default=None); o["ids"].append(clean(r["Licence No."])); o["u"] = max(filter(None, (o["u"], iso(r["Last Record Update"]))), default=None)
    off += len(R)
    if len(R) < 20000: break
W = writer("cator-v1"); ev = lambda d: no({"src": "ca-toronto-licences", "as_of": d, "seen": DAY, "url": PAGE})
for (w, p), o in B.items():
    i = f"CA-TORONTO-LICENCE:{min(x for x in o['ids'])}" if any(o["ids"]) else None; b = company_bid("CA-TORONTO-LICENCE", i.split(":", 1)[1] if i else f"{w}|{p}"); d = DAY if o["open"] else o["z"]; ids = sorted({f"CA-TORONTO-LICENCE:{x}" for x in o["ids"] if x})[:20]
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": len(o["who"]) == 1 or None, "name": o["n"], "ids": ids, "country": "CA", "region": "ON", "city": o["town"] if re.fullmatch(r"[A-Za-z .'-]{3,30}", o["town"]) else "Toronto", "activity": o["cat"], "first_seen": o["a"], "historic": None if o["open"] else True, "status": None if o["open"] else f"Licence cancelled on {o['z']}", "ev": ev(d)})); st["businesses with their owner"] += 1; st["licence in force"] += o["open"]; st["several holders"] += len(o["who"]) > 1
    for x in ids: W.put("ids", b, {"id": x, "bid": b, "method": "official_id"})
    for n in o["who"]: t = " ".join(sorted(norm(n))); x = person_bid(f"CA-TORONTO-LICENCE:{i or w}|{t}"); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local"}); link(W, {"from": x, "to": b, "type": "controls", "role": "Holder of the business licence", "from_date": o["a"], "to_date": None if o["open"] else o["z"], "as_of": d, "status": "active" if o["open"] else "ended", "basis": "source_states", "conf": 0.75, "method": "unresolved_local", "ev": ev(d)}); st["owner links"] += 1
if not TEST and st["businesses with their owner"] < 15_000: raise SystemExit("too few businesses read: nothing written")
W.close(dict(st))
