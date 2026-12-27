"""usfbn-v1: who trades under which name in California, Colorado and Delaware: statements of a trade name ("fictitious business name") that everybody who does business under another name must file with the county, with the registered owners.
 Los Angeles County, Registrar-Recorder/County Clerk, statements in force (292,000 rows): https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Fictitious_Business_Name/FeatureServer/0 . The county's own terms of use: https://egis-lacounty.hub.arcgis.com/pages/terms-of-use/
 Sacramento County (60,000 rows), Creative Commons public domain dedication: https://services1.arcgis.com/5NARefyPVtAeuJPU/arcgis/rest/services/Fictitious_Business_Names/FeatureServer/0
 Colorado, Secretary of State, trade names of people who trade without a company (59,000), public domain: https://data.colorado.gov/d/u7sb-g482
 Delaware, Division of Revenue, trade names with owner and affiant (8,000): https://data.delaware.gov/d/i7m4-42sn
Kept: statements by people and by partnerships whose partners are named: trade names, town, state, ZIP code, day filed, owners. Statements by a company name no person and are left out, as is anybody whose trade name is only his own name. Not kept: street, telephone. Prints counts only.   Usage: build_usfbn.py [test]"""
import collections, json, os, re, subprocess, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readkit; from readkit import *
from firmname import firm; import foreign
def arcgis(url, fields, size=2000, where="1=1"):   # every row of a public map table, page by page in the order of its own numbers
    def ask(u):
        for t in range(6):
            r = subprocess.run(["curl", "-sSL", "--compressed", "-m", "180", "-A", readkit.UA, u], capture_output=True)
            try: d = json.loads(r.stdout)
            except ValueError: d = {}
            if "error" not in d and d: return d
            time.sleep(4 * (t + 1))
        raise SystemExit("not reachable, nothing written: " + url)
    key = next(f["name"] for f in ask(url + "?f=json")["fields"] if f["type"] == "esriFieldTypeOID"); last = -1
    while True:
        d = ask(url + "/query?" + urllib.parse.urlencode({"where": f"({where}) and {key}>{last}", "outFields": ",".join([key, *fields]), "orderByFields": key, "resultRecordCount": size, "returnGeometry": "false", "f": "json"})); F = d.get("features") or []
        for f in F: yield {k: ("" if v is None else str(v)) for k, v in f["attributes"].items()}
        if not F: return
        last = F[-1]["attributes"][key]
        if TEST and MOST and last > MOST: return
MOST = next((int(a) for a in ARGS if a.isdigit()), None); ms = lambda x: time.strftime("%Y-%m-%d", time.gmtime(int(x) / 1000)) if re.fullmatch(r"-?\d{9,}", x or "") and int(x) > -2e12 else iso(x)
flip = lambda w: person_name(w) if "," in w else w
st = collections.Counter(); F = {}
PEOPLE = re.compile(r"individual|partner|married|spouse|venture|unincorp|trust|co-?owner", re.I); KIND = lambda t: "One-person business" if re.search("individual", t, re.I) else "Married couple" if re.search("married|spouse", t, re.I) else "Partnership" if re.search("partner|venture", t, re.I) else t.capitalize()
def take(src, no_, nm, who, kind, town, s, z, day, end, dead):
    st[src + " rows"] += 1
    if not PEOPLE.search(kind or ""): st[src + ": filed by a company"] += 1; return
    x = F.setdefault((src, no_), {"n": [], "w": {}, "k": kind, "t": clean(town).title(), "s": clean(s).upper()[:2], "z": re.sub(r"\D", "", z or "")[:5], "d": day, "e": end, "x": dead}); nm = clean(nm)
    if len(nm) > 2 and nm.upper() not in [y.upper() for y in x["n"]]: x["n"].append(nm)
    who = re.sub(r",?\s*\b(M\.?D\.?|D\.?D\.?S\.?|ESQ\.?|DO|PHD|CPA)\.?$", "", clean(who).strip(" ,.")); w = norm(who)
    if 2 <= len(w) <= 6 and not re.search(r"\d", who): x["w"].setdefault(" ".join(sorted(w)), person_name(who) if re.fullmatch(r"[^,]+, [^,]+", who) else who)
LA, SC = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Fictitious_Business_Name/FeatureServer/0", "https://services1.arcgis.com/5NARefyPVtAeuJPU/arcgis/rest/services/Fictitious_Business_Names/FeatureServer/0"
for r in arcgis(LA, ["FilingNumber", "FiledTS", "FilingType", "BusinessType", "BusinessName", "BusinessCity", "BusinessState", "BusinessZipCode", "RegisteredOwnerName"]): take("us-la-county-fbn", r["FilingNumber"], r["BusinessName"], r["RegisteredOwnerName"], r["BusinessType"], r["BusinessCity"], r["BusinessState"] or "CA", r["BusinessZipCode"], ms(r["FiledTS"]), None, bool(re.search("Abandon|Withdraw", r["FilingType"])))
print("Los Angeles", len(F), flush=True)
for r in arcgis(SC, ["RecordNumber", "BusinessName", "BusinessOwner", "OwnershipType", "CityState", "Zip", "DateFiled", "ExpirationDate", "RecordStatus"]):
    t, _, s = clean(r["CityState"]).rpartition(","); take("us-sacramento-county-fbn", r["RecordNumber"], r["BusinessName"], r["BusinessOwner"], r["OwnershipType"], t, s, r["Zip"], ms(r["DateFiled"]), ms(r["ExpirationDate"]), bool(re.search("aband|withdr|expired", r["RecordStatus"], re.I)))
for r in socrata("data.colorado.gov", "u7sb-g482"):
    if not clean(r["lastname"]): continue
    take("us-co-tradename-people", r["mastertradenameid"], r["tradenamedescription"], clean(f"{r['firstname']} {r['middlename']} {r['lastname']} {r['suffix']}"), r["tradenameform"] or "Individual", r["city"], r["state"] or "CO", r["zipcode"], iso(r["effectivedate"]), None, False)
for r in socrata("data.delaware.gov", "i7m4-42sn"):
    d = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.fullmatch(r"(19|20)\d{6}", x or "") else None; o = r["owner_company__c"]; own = clean(f"{r['firstname__c']} {r['lastname__c']}") if re.search("owner|sole|propri", r["affiant_title__c"] or "", re.I) or r["federalidtype__c"] == "SSN" else o
    if not is_org(own) and not firm(own): take("us-de-tradename", r["assignedfilingid__c"], r["trade_name__c"], own, "Individual", r["city__c"], r["state__c"] or "DE", r["zip__c"], d(r["change_date__c"]), d(r["termination_date__c"]), False)
W = writer("usfbn-v1"); URL = {"us-co-tradename-people": "https://data.colorado.gov/d/u7sb-g482", "us-de-tradename": "https://data.delaware.gov/d/i7m4-42sn", "us-la-county-fbn": LA, "us-sacramento-county-fbn": SC}
for (src, no_), x in F.items():
    W_ = {k: w for k, w in x["w"].items() if not is_org(w) and not firm(w)}; firms = [w for k, w in x["w"].items() if k not in W_]; own = {t for k in W_ for t in k.split()}; N = [n for n in x["n"] if set(norm(n)) - own]
    if not N: st["trades only in the owner's own name"] += 1; continue
    if not W_: st["no person named"] += 1; continue
    b = company_bid("US-FBN", f"{src}|{no_}"); live = not x["x"] and not (x["e"] and x["e"] < DAY); ev = no({"src": src, "as_of": x["d"], "seen": DAY, "url": URL[src]})
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": len(W_) == 1 and not firms or None, "name": N[0], "other_names": N[1:6], "country": "US", "region": x["s"] or "CA", "city": x["t"], "postcode": x["z"], "legal_form": KIND(x["k"]), "activity": "Trades under a registered trade name", "status": "Active" if live else "Statement given up or run out", "founded": None, "first_seen": x["d"], "ev": ev})); st["businesses"] += 1; st["businesses in force"] += live; st["businesses, " + KIND(x["k"])] += 1
    for k, w in list(W_.items())[:25]: i = person_bid(f"US-FBN:{src}|{no_}|{k}"); W.put("entities", i, {"bid": i, "kind": "person", "name": w.title() if w.isupper() or w.islower() else w, "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "controls", "role": "Registered owner of the trade name" + (" (one of several)" if len(W_) > 1 else ""), "from_date": x["d"], "status": "active" if live else "historic", "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": ev}); st["owners"] += 1
if not TEST and st["businesses"] < 60_000: raise SystemExit("too few statements read: nothing written")
W.close(dict(st))
