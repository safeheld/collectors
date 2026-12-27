"""uscity-v1: owners and officers of American businesses from the open licence lists of five cities and counties that print them beside the business:
 lv  City of Las Vegas, business licences, "Owner and Owner Title" (214,000 rows): https://services1.arcgis.com/F1v0ufATbBQScMtY/arcgis/rest/services/Business_Licenses_OpenData/FeatureServer/0
 bw  Broward County, Florida, local business tax receipts with the owner (115,000): https://services.arcgis.com/JMAJrTsHNLrSsWf5/arcgis/rest/services/TaxDatabase2021/FeatureServer/12
 an  City of Anaheim, California, business licences with the owner (84,000): https://services3.arcgis.com/hPs600I3X0RTaaaq/arcgis/rest/services/Business_Licenses/FeatureServer/0
 sa  City of Sacramento, business operation tax, principal owner (65,000): https://services5.arcgis.com/54falWtcpty3V47Z/arcgis/rest/services/account_data_with_header_NEW/FeatureServer/0
 ba  Baltimore, liquor licences since 2003, licensees and the company behind (45,000, CC BY 3.0): https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/LIquor_Licenses/FeatureServer/0
Public records put out by the city or county itself for open use; only Baltimore names a licence. A company carries the same record number as in usown-v1 (name and state), so they meet. A business without a company form is kept as a one-person business when its trade name
is not its owner's own name. Kept: name, trade, town, ZIP code, licence standing, owner's name and title. Not kept: street, telephone, e-mail, sums. Prints counts only.   Usage: build_uscity.py [test] [lv|bw|an|sa|ba]"""
import collections, json, os, re, subprocess, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readkit; from readkit import *
from firmname import firm; import foreign
st = collections.Counter(); CO, P = {}, {}
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|P C|P A|PA|PC|COMPANY|CO|FUND|TRUST|FOUNDATION|ASSOCIATES|PARTNERS|PARTNERSHIP|REALTY|HOLDINGS|COOPERATIVE|CHURCH|UNIVERSITY|HOSPITAL|BANK)$|\b(LLC|INC|CORP|LTD)\b")
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
def company(nm, trade, town, s, z, src, day, act=None, ids=None):
    nm = clean(nm).strip(' ,"'); s = clean(s).upper()[:2]; w = " ".join(norm(nm))
    if len(nm) < 5 or s not in STATES or not FORM.search(w) and not firm(nm) or len(w.split()) < 2 or not re.search(r"[A-Z]{2}", w): st[src + ": no company form, or no state"] += 1; return None
    k = (w, s); z = re.sub(r"\D", "", z or "")[:5]; o = CO.get(k)
    if o is None: o = CO[k] = {"name": nm, "trade": None, "src": src, "a": day, "b": day, "act": act, "ids": set(), "seen": collections.Counter()}
    if day: o["a"] = min(filter(None, (o["a"], day))); o["b"] = max(filter(None, (o["b"], day)))
    trade = clean(trade)
    if trade and norm(trade) != norm(nm) and len(trade) > 3: o["trade"] = o["trade"] or trade
    if len(z) == 5 and z != "00000": o["seen"][(clean(town).title(), z)] += 1
    if ids: o["ids"].add(ids)
    o["act"] = o["act"] or act; return k
def person(k, who, kind, role, src, day):
    who = clean(who).strip(" ,.`"); w = norm(who)
    if not k or len(w) < 2 or len(w) > 6 or len(" ".join(w)) < 5 or re.search(r"\d", who): return
    if is_org(who) or firm(who): return
    q = (k, " ".join(sorted(w))); o = P.get(q)
    if o is None: P[q] = [who, kind, role, src, day, day]; st[src + ": people"] += 1
    else:
        if day: o[4] = min(filter(None, (o[4], day))); o[5] = max(filter(None, (o[5], day)))
        if kind == "controls" and o[1] != "controls": o[1], o[2], o[3] = kind, role, src
SH = {}   # one-person businesses under a trade name: (place, licence) -> record
def shop(place, no_, nm, town, s, z, src, day, act, who, role, live):
    nm, who = clean(nm), clean(who).strip(" ,."); w = norm(who)
    if len(nm) < 4 or len(w) < 2 or len(w) > 6 or re.search(r"\d", who) or is_org(who) or firm(who): return
    if set(w) & set(norm(nm)) and len(set(norm(nm)) - set(w)) < 1: st[src + ": trades in the owner's own name"] += 1; return
    x = SH.setdefault((place, no_), {"n": nm, "t": town, "s": s, "z": re.sub(r"\D", "", z or "")[:5] or None, "src": src, "d": day, "act": act, "live": live, "p": {}}); x["p"].setdefault(" ".join(sorted(w)), (who, role))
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
OWN = re.compile(r"\b(OWNER|MANAGING MEMBER|MEMBER|PARTNER|GP|SHAREHOLDER|STOCKHOLDER|SOLE PROP\w*|PROPRIETOR|PRINCIPAL)\b"); SKIP = re.compile(r"\b(KEY EMPLOYEE|EMPLOYEE|CONTACT|AGENT|SPOUSE|LOCAL REP\w*|BOOKKEEPER|LANDLORD|DBA|ATTORNEY)\b")
def lv():
    G = {}
    for r in arcgis(URL["us-las-vegas"], ["Business_Name", "Type_of_Business", "Zip_Code", "License__", "Status", "Owner_and_Owner_Title"], 1000):
        st["Las Vegas rows"] += 1; g = G.setdefault(clean(r["License__"]) or "?", {"n": r["Business_Name"], "z": r["Zip_Code"], "a": r["Type_of_Business"], "s": r["Status"], "o": []}); o, _, t = clean(r["Owner_and_Owner_Title"]).rpartition(" - ")
        if o: g["o"].append((o, t))
    for no_, g in G.items():
        live = g["s"] in ("Active", "Delinquent", "Collections"); day = DAY if live else None; act = clean(g["a"])[:80] + ", licensed in Las Vegas" if clean(g["a"]) else "Licensed in Las Vegas"; orgs = [o for o, t in g["o"] if FORM.search(" ".join(norm(o))) or firm(o)]
        k = company(orgs[0] if orgs else g["n"], g["n"], "Las Vegas", "NV", g["z"], "us-las-vegas", day, act)
        for o, t in g["o"]:
            T = " ".join(norm(t))
            if SKIP.search(T) or o in orgs: continue
            role = clean(t).capitalize() if T not in ("PRIMARY", "LICENSE HOLDER", "APPLICANT", "OTHER", "") else "Named on the business licence"; role = {"Pres": "President", "Vp": "Vice president", "Sec": "Secretary", "Treas": "Treasurer"}.get(role, role)
            if k: person(k, flip(o), "controls" if OWN.search(T) else "officer_of", role + (" (share not stated)" if OWN.search(T) else ""), "us-las-vegas", day)
            elif OWN.search(T) or T in ("PRIMARY", "LICENSE HOLDER"): shop("LV", no_, g["n"], "Las Vegas", "NV", g["z"], "us-las-vegas", day, act, flip(o), "Owner named on the business licence", live)
def simple(src, rows, city, act):   # a list with one business name and one owner on a line
    for no_, nm, trade, own, town, s, z, day, live, a in rows:
        st[city + " rows"] += 1; own = re.sub(r"(?i),?\s*\b(officer|president|pres|ceo|owner|member|mgr|manager|partner|secretary|director|trustee)\b\.?$", "", clean(own)).strip(" ,"); act_ = (clean(a)[:80] + ", " if clean(a) else "") + act
        if FORM.search(" ".join(norm(own))) or firm(own): company(own, nm, town, s, z, src, day, act_); continue
        k = company(nm, trade, town, s, z, src, day, act_)
        for w in re.split(r"\s*(?:&|/|;| AND )\s*", own):
            if k: person(k, flip(w), "controls", "Owner or officer named on the business licence (share not stated)", src, day)
            elif len(w.split()) > 1: shop(city, no_, trade or nm, town, s, z, src, day, act_, flip(w), "Owner named on the business licence", live)
def bw(): simple("us-broward", ((r["Account__"], r["Business_Name"], None, r["Owner_Name"], r["Business_City"].title(), r["Business_State"] or "FL", r["Business_Zip"], DAY if int(r["Year"] or 0) >= int(DAY[:4]) - 1 else f"{r['Year']}-12-31" if r["Year"] else None, True, r["Category_Name"].capitalize()) for r in arcgis(URL["us-broward"], ["Account__", "Year", "Business_Name", "Owner_Name", "Business_City", "Business_State", "Business_Zip", "Category_Name"], 1000)), "Broward County", "taxed in Broward County, Florida")
def an(): simple("us-anaheim", ((r["CASENUMBER"], r["ENTITYNAME"] or r["BUSINESSNAME"], r["BUSINESSNAME"], r["OWNERNAME"], "Anaheim", "CA", None, DAY if r["CASESTATUS"] == "Active" else ms(r["EXPIRATIONDATE"]), r["CASESTATUS"] == "Active", re.sub(r"^\d+ ", "", r["NAICSCODE"])) for r in arcgis(URL["us-anaheim"], ["CASENUMBER", "BUSINESSNAME", "ENTITYNAME", "CASESTATUS", "EXPIRATIONDATE", "OWNERSHIP", "NAICSCODE", "OWNERNAME"], 5000)), "Anaheim", "licensed in Anaheim, California")
def sa(): simple("us-sacramento", ((r["Account_Number"], r["Business_Name"], None, clean(f"{r['Principal_Owner_First_name']} {r['Principal_Owner_Last_Name']}"), r["Location_City"].title(), r["Location_State"] or "CA", r["Location_Zip_code"], DAY if r["Current_License_Status"] == "Active" else min(filter(None, (ms(r["Current_Expire_Date"]), DAY)), default=None), r["Current_License_Status"] == "Active", r["Business_Description"]) for r in arcgis(URL["us-sacramento"], ["Account_Number", "Business_Name", "Business_Description", "Current_Expire_Date", "Current_License_Status", "Location_City", "Location_State", "Location_Zip_code", "Principal_Owner_First_name", "Principal_Owner_Last_Name"])), "Sacramento", "taxed in Sacramento, California")
def ba():
    for r in arcgis(URL["us-baltimore-liquor"], ["CorpName", "TradeName", "LicenseeFirstName", "LicenseeLastName", "LicenseEndDate", "EstablishmentDesc", "AddrZip"]):
        st["Baltimore rows"] += 1; d = ms(r["LicenseEndDate"]); d = min(d, DAY) if d else None; k = company(r["CorpName"], r["TradeName"], "Baltimore", "MD", r["AddrZip"], "us-baltimore-liquor", d, "Licensed to sell alcohol in Baltimore"); person(k, f"{r['LicenseeFirstName']} {r['LicenseeLastName']}", "officer_of", "Licensee for the company (liquor licence)", "us-baltimore-liquor", d)
URL = {"us-las-vegas": "https://services1.arcgis.com/F1v0ufATbBQScMtY/arcgis/rest/services/Business_Licenses_OpenData/FeatureServer/0", "us-broward": "https://services.arcgis.com/JMAJrTsHNLrSsWf5/arcgis/rest/services/TaxDatabase2021/FeatureServer/12", "us-anaheim": "https://services3.arcgis.com/hPs600I3X0RTaaaq/arcgis/rest/services/Business_Licenses/FeatureServer/0",
       "us-sacramento": "https://services5.arcgis.com/54falWtcpty3V47Z/arcgis/rest/services/account_data_with_header_NEW/FeatureServer/0", "us-baltimore-liquor": "https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/LIquor_Licenses/FeatureServer/0"}
LISTS = {"lv": lv, "bw": bw, "an": an, "sa": sa, "ba": ba}
for n, f in LISTS.items():
    if n in ARGS or not set(ARGS) & set(LISTS): f(); print(n, len(CO), "companies", len({k for k, _ in P}), "with a person;", len(SH), "one-person businesses", flush=True)
W = writer("uscity-v1"); ev = lambda s, d: no({"src": s, "as_of": d, "seen": DAY, "url": URL[s]}); OLD = f"{int(DAY[:4]) - 8}"; by = collections.defaultdict(list)
for (k, w), o in P.items(): by[k].append((o[5] or "", w, o))
for k, o in CO.items():
    if k not in by: continue   # a company without a person adds nothing here
    b = company_bid("US-LOCAL-RECORD", f"{k[0]}|{k[1]}"); at = o["seen"].most_common(1); town, z = at[0][0] if at else (None, None); old = bool(o["b"]) and o["b"] < OLD
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["name"], "trading_name": o["trade"], "ids": sorted(o["ids"])[:3], "country": "US", "region": k[1], "city": town, "postcode": z, "activity": o["act"], "historic": old or None, "status": f"Known on {o['b']}, not confirmed since" if old else None, "first_seen": o["a"] if o["a"] != DAY else None, "ev": ev(o["src"], o["b"])})); st["companies"] += 1
    for i in sorted(o["ids"])[:3]: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
    for _, w, (who, kind, role, src, a, z_) in sorted(by[k], key=lambda t: t[0], reverse=True)[:15]:
        x = person_bid(f"US-LOCAL-RECORD:{k[0]}|{k[1]}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); past = bool(z_) and z_ < OLD
        link(W, {"from": x, "to": b, "type": kind, "role": role, "from_date": a if a != DAY else None, "as_of": z_, "status": "historic" if past else "active", "basis": "source_states", "conf": 0.6 if kind == "controls" else 0.5, "method": "unresolved_local", "ev": ev(src, z_)}); st[kind] += 1
for (place, no_), x in SH.items():
    b = company_bid("US-CITY-SHOP", f"{place}|{no_}"); e = ev(x["src"], x["d"]); W.put("entities", b, no({"bid": b, "kind": "company", "one_person": len(x["p"]) == 1 or None, "name": x["n"], "country": "US", "region": x["s"], "city": x["t"], "postcode": x["z"], "activity": x["act"], "status": "Active" if x["live"] else "Closed or lapsed", "ev": e})); st["one-person businesses under a trade name"] += 1
    for w, (who, role) in list(x["p"].items())[:6]: i = person_bid(f"US-CITY-SHOP:{place}|{no_}|{w}"); W.put("entities", i, {"bid": i, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "controls", "role": role, "as_of": x["d"], "status": "active" if x["live"] else "historic", "basis": "source_states", "conf": 0.7, "method": "unresolved_local", "ev": e})
if ARGS and not TEST: raise SystemExit("one list alone is for a trial: nothing written")
if not TEST and st["companies"] < 80_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
