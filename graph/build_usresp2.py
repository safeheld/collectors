"""usresp2-v1: more American businesses with the person who owns them or answers for them, from open licence lists of states and cities:
 ny  New York, Department of State: estate agencies with their broker (https://data.ny.gov/d/yg7h-zjbf) and beauty salons and barbers with the licence holder (https://data.ny.gov/d/y3u4-jbgh)
 tx  Texas Real Estate Commission: estate agencies with their designated broker (https://data.texas.gov/d/s7ft-44qi); Health and Human Services: child care with its director (https://data.texas.gov/d/bc5r-88dy)
 ph  City of Philadelphia, commercial activity licences with the owner named (carto table com_act_licenses, https://opendataphilly.org)      vb  City of Virginia Beach, business licences with the owner
 sd  City of San Diego, business tax certificates in force, with the owner (https://data.sandiego.gov/datasets/business-tax-certificates/)
 mo  Missouri Division of Finance, lenders and banks with their chief executive (https://data.mo.gov/d/vfrr-8z5c)      nc  City of New York, certified small businesses with their owner (https://data.cityofnewyork.us/d/ci93-uc8s)
Official open data, public records. A company carries the same record number as in usown-v1 (name and state), so they meet; a business without a company form is kept as a one-person business when its trade name is not its owner's own name.
Kept: name, trade, town, ZIP code, licence, person and what he is to the business. Not kept: street, telephone, e-mail, ethnicity. Prints counts only.   Usage: build_usresp2.py [test] [ny|tx|ph|vb|sd|mo|nc]"""
import collections, csv, io, json, os, re, subprocess, sys, time, urllib.parse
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
STATE_OF = lambda s, d: s if s in STATES else d
def both_(src, place, no_, nm, trade, who, town, s, z, day, act, kind, role, live):   # a company if it has a company's name, else a shop in its owner's hands
    k = company(nm, trade, town, s, z, src, day, act)
    if k: person(k, who, kind, role, src, day)
    else: shop(place, no_, trade or nm, town, s, z, src, day, act, who, role, live)
def ny():
    for r in socrata("data.ny.gov", "yg7h-zjbf", where="license_type%20in('LIMITED%20LIABILITY%20BROKER','CORPORATE%20BROKER','TRADENAME%20BROKER','PARTNERSHIP%20BROKER','INDIVIDUAL%20BROKER')"):
        st["New York brokers"] += 1; w = clean(r["license_holder_name"]).split(); who = " ".join(w[1:] + w[:1]) if len(w) > 1 else ""
        if r["license_type"] == "INDIVIDUAL BROKER" and " ".join(sorted(norm(who))) == " ".join(sorted(norm(r["business_name"]))): continue
        both_("us-ny-dos-brokers", "NY-RE", r["license_number"], r["business_name"], None, who, r["business_city"], STATE_OF(clean(r["business_state"]).upper(), "NY"), r["business_zip"], DAY, "Estate agency licensed in New York", "officer_of" if r["license_type"] != "TRADENAME BROKER" else "controls", "Broker of the company, an owner or officer by law" if r["license_type"] != "TRADENAME BROKER" else "Broker trading under this name", True)
    for r in socrata("data.ny.gov", "y3u4-jbgh"):
        st["New York salons"] += 1
        if "RENTER" in r["license_type"]: continue
        w = clean(r["license_holder_name"]).split(); who = " ".join(w[1:] + w[:1]) if len(w) > 1 else ""; both_("us-ny-dos-salons", "NY-AE", r["license_number"], r["business_name"], None, who, r["business_city"], STATE_OF(clean(r["business_state"]).upper(), "NY"), r["business_zip"], DAY, "Beauty salon or barber licensed in New York", "controls", "Licence holder (owner or officer)", True)
def tx():
    for r in socrata("data.texas.gov", "s7ft-44qi", where="license_type='Broker%20Company'%20and%20related_license_type='Broker%20Individual'"):
        st["Texas estate agencies"] += 1; d = DAY if r["status"] == "Active" else min(filter(None, (iso(r["license_expiration_date"]), DAY)), default=None); d = d if d and d > "1995" else iso(r["original_license_date"]); k = company(r["full_name"], None, None, "TX", None, "us-tx-trec", d, "Estate agency licensed in Texas"); person(k, r["related_license_full_name"], "officer_of", "Designated broker, an officer or manager by law", "us-tx-trec", d)
    for r in socrata("data.texas.gov", "bc5r-88dy"): st["Texas child care"] += 1; both_("us-tx-childcare", "TX-CC", r["operation_number"] or r["operation_id"], r["operation_name"], None, r["administrator_director_name"], r["city"], "TX", r["zipcode"], DAY, "Child care licensed in Texas", "officer_of", "Director or administrator", True)
def ph():
    q = "select licensenum, companyname, licensestatus, issuedate, ownercontact1name a, ownercontact2name b from com_act_licenses where legalentitytype='Company' and ownercontact1name is not null"
    for r in csv.DictReader(io.StringIO(curl("https://phl.carto.com/api/v2/sql?format=csv&q=" + urllib.parse.quote(q)).decode("utf-8", "replace"))):
        st["Philadelphia activity licences"] += 1; d = DAY if r["licensestatus"] == "Active" else iso(r["issuedate"])
        for w in (r["a"], r["b"]):
            if clean(w): both_("us-philadelphia-activity", "PHL", r["licensenum"], r["companyname"], None, w, "Philadelphia", "PA", None, d, "Licensed to do business in Philadelphia", "controls", "Owner named on the business licence (share not stated)", r["licensestatus"] == "Active")
def vb():
    for r in arcgis(URL["us-virginia-beach"], ["Begin_Date", "Owner_Name", "Trade_Name", "Business_City", "Business_State", "Business_ZipCode", "Business_Classification"]):
        st["Virginia Beach licences"] += 1; own = clean(r["Owner_Name"]); a = clean(r["Business_Classification"]) + ", licensed in Virginia Beach"; t = clean(r["Trade_Name"])
        if not own or FORM.search(" ".join(norm(own))) or firm(own): continue
        w = person_name(own) if "," in own else own; both_("us-virginia-beach", "VB", r[OID], t, None, w, r["Business_City"].title(), STATE_OF(r["Business_State"], "VA"), r["Business_ZipCode"], "2023-01-30", a, "controls", "Owner named on the business licence (share not stated)", False)
OID = "OBJECTID"
def sd():
    for r in csv.DictReader(curl_lines("https://seshat.datasd.org/business_tax_certificates/sd_businesses_active_datasd.csv")):
        st["San Diego certificates"] += 1; own = clean(r["business_owner_name"])
        if not own or FORM.search(" ".join(norm(own))) or firm(own): continue
        for w in re.split(r"\s*(?:/|&| AND )\s*", own): both_("us-san-diego", "SD", r["account_key"], r["dba_name"], None, person_name(w) if "," in w else w, r["address_city"].title(), STATE_OF(r["address_state"], "CA"), r["address_zip"], DAY, clean(r["naics_description"]).capitalize() + ", taxed in San Diego", "controls", "Owner named on the business tax certificate (share not stated)", True)
def mo():
    for r in socrata("data.mo.gov", "vfrr-8z5c"):
        st["Missouri lenders"] += 1; w, _, t = clean(r["ceo"]).partition(","); k = company(r["name"], r.get("dba"), r["city"], r["state"], r["zipcode"], "us-mo-finance", DAY, clean(r["description"]) + ", supervised in Missouri"); person(k, w, "officer_of", clean(t) if 2 < len(clean(t)) < 40 else "Chief executive", "us-mo-finance", DAY)
def nc():
    for r in socrata("data.cityofnewyork.us", "ci93-uc8s"): st["New York City certified firms"] += 1; both_("us-nyc-sbs", "NYC-SBS", r["account_number"], r["vendor_formal_name"], r["vendor_dba"], f"{r['first_name']} {r['last_name']}", r["city"].title(), STATE_OF(clean(r["state"]).upper(), "NY"), r["zip"], DAY, "Small business certified by the City of New York", "controls", "Owner who certified the firm (share not stated)", True)
URL = {"us-ny-dos-brokers": "https://data.ny.gov/d/yg7h-zjbf", "us-ny-dos-salons": "https://data.ny.gov/d/y3u4-jbgh", "us-tx-trec": "https://data.texas.gov/d/s7ft-44qi", "us-tx-childcare": "https://data.texas.gov/d/bc5r-88dy", "us-philadelphia-activity": "https://opendataphilly.org/datasets/licenses-and-inspections-commercial-activity-licenses/", "us-virginia-beach": "https://services2.arcgis.com/CyVvlIiUfRBmMQuu/arcgis/rest/services/Business_Licenses_view/FeatureServer/0",
       "us-san-diego": "https://data.sandiego.gov/datasets/business-tax-certificates/", "us-mo-finance": "https://data.mo.gov/d/vfrr-8z5c", "us-nyc-sbs": "https://data.cityofnewyork.us/d/ci93-uc8s"}
LISTS = {"ny": ny, "tx": tx, "ph": ph, "vb": vb, "sd": sd, "mo": mo, "nc": nc}
for n, f in LISTS.items():
    if n in ARGS or not set(ARGS) & set(LISTS): f(); print(n, len(CO), "companies", len({k for k, _ in P}), "with a person;", len(SH), "one-person businesses", flush=True)
W = writer("usresp2-v1"); ev = lambda s, d: no({"src": s, "as_of": d, "seen": DAY, "url": URL[s]}); OLD = f"{int(DAY[:4]) - 8}"; by = collections.defaultdict(list)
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
    for w, (who, role) in list(x["p"].items())[:6]: i = person_bid(f"US-CITY-SHOP:{place}|{no_}|{w}"); W.put("entities", i, {"bid": i, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "officer_of" if role.startswith("Director") else "controls", "role": role, "as_of": x["d"], "status": "active" if x["live"] else "historic", "basis": "source_states", "conf": 0.7, "method": "unresolved_local", "ev": e})
if ARGS and not TEST: raise SystemExit("one list alone is for a trial: nothing written")
if not TEST and st["companies"] < 60_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
