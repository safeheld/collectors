"""usown-v1: who stands behind American companies, from the open lists of cities and states that name the owner, the officer or the person who signs: New York City register of rented homes (owner, head officer, officers, shareholders) and building permits (the company that owns the building and the person who
signs for it, and the contractor with its licence holder), Chicago business licences with their owners and officers, New York State garages, Colorado charities, licensed firms in Texas, and the business lists of Los Angeles, San Francisco,
Seattle, Orlando, New Orleans, Norfolk, Baton Rouge, Oregon and Delaware. Kept: company, trading name, town, state, ZIP code, the person's name and what he is to the company, first and last day seen. Not kept: street, telephone, or anybody
trading in his own name. A person who signs a permit is shown as that, not as a director. Prints counts only.   Usage: build_usown.py [test] [name of one list]"""
import collections, csv, io, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; import foreign
st = collections.Counter(); CO, P = {}, {}   # (name, state) -> company; (company, person) -> role, first, last
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|P C|COMPANY|CO|HDFC|FUND|TRUST|FOUNDATION|ASSOCIATES|PARTNERS|PARTNERSHIP|REALTY|HOLDINGS|CONDOMINIUM|COOPERATIVE|CHURCH|UNIVERSITY|HOSPITAL|BANK)$|\b(LLC|INC|CORP|HDFC|LTD)\b")
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()); PUBLIC = re.compile(r"\b(NYCHA|HPD|DCAS|CITY OF NEW YORK|NYC DEPT|DEPT OF|DEPARTMENT OF|HOUSING AUTHORITY|SCHOOL CONSTRUCTION|N A|NONE|SAME|OWNER|SELF)\b")
UNFORMED = re.compile(r"^(N/?A|NONE|NA|SAME|OWNER|SELF|PR|\W*)$", re.I); most = 50000 if TEST else None
def company(nm, trade, town, s, z, src, day, act=None, no_=None, ein=None):
    nm = clean(nm).strip(' ,"'); s = clean(s).upper()[:2]; w = " ".join(norm(nm))
    if len(nm) < 5 or s not in STATES or not ein and not FORM.search(w) and not firm(nm) or len(w.split()) < 2 or not re.search(r"[A-Z]{2}", w): st[src + ": no company form, or no state"] += 1; return None
    k = (w, s); z = re.sub(r"\D", "", z or "")[:5]; o = CO.get(k)
    if o is None: o = CO[k] = {"name": nm, "trade": None, "town": None, "z": None, "src": src, "a": day, "b": day, "act": act, "no": no_, "ein": ein, "seen": collections.Counter()}
    if day: o["a"] = min(filter(None, (o["a"], day))); o["b"] = max(filter(None, (o["b"], day)))
    trade = clean(trade)
    if trade and norm(trade) != norm(nm) and len(trade) > 3: o["trade"] = o["trade"] or trade
    if len(z) == 5 and z != "00000": o["seen"][(clean(town).title(), z)] += 1
    o["act"] = o["act"] or act; o["ein"] = o["ein"] or ein; return k
def still(k, day=DAY):   # the list holds only what is open today, or says so of this line
    if k: o = CO[k]; o["b"] = max(filter(None, (o["b"], day))); o["a"] = o["a"] or day
    return k
def person(k, who, kind, role, src, day):   # kind: controls | officer_of
    who = clean(who).strip(" ,.`"); w = norm(who)
    if not k or len(who) < 5 or len(w) < 2 or len(" ".join(w)) < 5 or PUBLIC.search(" ".join(w)): return
    if is_org(who) or firm(who):
        if " ".join(w) == k[0]: return
        who, org = who, True
    elif re.search(r"\d", who) or len(w) > 6: return
    else: org = False
    q = (k, " ".join(sorted(w)), org); o = P.get(q)
    if o is None: P[q] = [who, kind, role, src, day, day]
    else:
        if day: o[4] = min(filter(None, (o[4], day))); o[5] = max(filter(None, (o[5], day)))
        if kind == "controls" and o[1] != "controls": o[1], o[2], o[3] = kind, role, src
def table(domain, ds, cols, where=None, page=50000):
    off = 0
    while True:
        q = {"$select": ",".join(cols), "$limit": page, "$offset": off, "$order": ":id", **({"$where": where} if where else {})}
        rows = list(csv.DictReader(io.StringIO(curl(f"https://{domain}/resource/{ds}.csv?" + urllib.parse.urlencode(q)).decode("utf-8-sig", "replace")))); yield from rows; off += len(rows)
        if len(rows) < page or most and off >= most: return
def full(*x): return clean(" ".join(clean(y) for y in x if y))
SIGN, HOLD = "Signs for the owner of a building (New York City building permit)", "Licence holder for the firm (New York City building permit)"
N = "data.cityofnewyork.us"
def nyc():
    for ds, bn, fn, ln, town, state, z, day, pb, pf, pl in (
        ("ipu4-2q9a", "owner_s_business_name", "owner_s_first_name", "owner_s_last_name", "city", "state", "owner_s_zip_code", "issuance_date", "permittee_s_business_name", "permittee_s_first_name", "permittee_s_last_name"),
        ("bty7-2jhb", "owner_s_business_name", "owner_s_first_name", "owner_s_last_name", "owner_s_house_city", "owner_s_house_state", "owner_s_house_zip_code", "issuance_date", "permittee_s_business_name", "permittee_s_first_name", "permittee_s_last_name"),
        ("ic3t-wcy2", "owner_s_business_name", "owner_s_first_name", "owner_s_last_name", "city_", "state", "zip", "latest_action_date", None, None, None),
        ("rbx6-tga4", "owner_business_name", "owner_name", None, "owner_city", "owner_state", "owner_zip_code", "issued_date", "applicant_business_name", "applicant_first_name", "applicant_last_name"),
        ("w9ak-ipjd", "owner_s_business_name", "owner_first_name", "owner_last_name", None, None, None, "filing_date", None, None, None),
        ("dm9a-ab7w", "business_name", "owner_first_name", "owner_last_name", "owner_city", "owner_state", "owner_zip", "filing_date", "firm_name", "applicant_first_name", "applicant_last_name"),
        ("kfp4-dz4h", "owner_businessname", "owner_firstname", "owner_lastname", "owner_city", "owner_state", "owner_zip", "filing_date", "applicant_businessname", "applicant_firstname", "applicant_lastname")):
        for r in table(N, ds, [c for c in (bn, fn, ln, town, state, z, day, pb, pf, pl) if c]):
            st["New York City permits"] += 1; d = iso(r.get(day)); d = d if d and "1985" < d < "2028" else None
            if not UNFORMED.match(r.get(bn) or "") and not PUBLIC.search(" ".join(norm(r[bn]))):
                k = company(r[bn], None, r.get(town), r.get(state) if state else "NY", r.get(z), "us-nyc-dob", d); who = full(r.get(fn), r.get(ln) if ln else None); person(k, who, "officer_of", SIGN, "us-nyc-dob", d)
            if pb and r.get(pb): person(company(r[pb], None, None, "NY", None, "us-nyc-dob", d, "Contractor working in New York City"), full(r.get(pf), r.get(pl)), "officer_of", HOLD, "us-nyc-dob", d)
        print(ds, dict(st), len(CO), len(P), flush=True)
TITLE = re.compile(r"^(PRES\w*|VICE PRES\w*|SECRETARY|TREASURER|CEO|CFO|COO|CHAIR\w*|DIRECTOR|EXECUTIVE DIRECTOR|MANAGER|MANAGING MEMBER|MEMBER|GENERAL PARTNER|PARTNER|TRUSTEE|PRINCIPAL|OWNER)$", re.I)
def nyc_homes():   # every block of flats in New York City: the company that owns it must register its head officer, its officers and anybody who holds a large share
    R, who = {}, []
    for r in table(N, "tesw-yqqr", ["registrationid", "lastregistrationdate"]): R[r["registrationid"]] = iso(r["lastregistrationdate"])
    K, L = {}, []
    for r in table(N, "feu5-w2e2", ["registrationid", "type", "title", "corporationname", "firstname", "middleinitial", "lastname", "businesscity", "businessstate", "businesszip"], "type in ('CorporateOwner','HeadOfficer','Officer','Shareholder')"):
        st["New York City homes register"] += 1; i = r["registrationid"]; d = R.get(i)
        if not d: continue
        if r["type"] == "CorporateOwner":
            k = company(r["corporationname"], None, r["businesscity"], r["businessstate"], r["businesszip"], "us-nyc-hpd", d, "Owner of rented homes in New York City")
            if k: K.setdefault(i, k)
        else: L.append((i, r["type"], clean(r["title"]), full(r["firstname"], r["middleinitial"], r["lastname"]) or clean(r["corporationname"]), d))
    for i, t, ti, w, d in L:
        if i in K: own = t == "Shareholder"; person(K[i], w, "controls" if own else "officer_of", "Shareholder (share not stated)" if own else ti.capitalize() if TITLE.match(ti) else {"HeadOfficer": "Head officer"}.get(t, "Officer"), "us-nyc-hpd", d)
    for r in table("data.ny.gov", "i4jv-zkey", ["business_name", "dba_name", "business_type", "business_officers", "city", "state", "zip_code", "issued_date", "expiration_date"]):
        st["New York contractors"] += 1; d = DAY if (iso(r["expiration_date"]) or "") >= DAY else iso(r["issued_date"])
        if "sole" in (r["business_type"] or "").lower(): continue
        k = company(r["business_name"], r["dba_name"], r["city"], r["state"], r["zip_code"], "us-ny-dol-contractors", d, "Contractor registered for public work in New York")
        for w in re.split(r"[,;]", r["business_officers"] or ""): person(k, w, "officer_of", "Officer named in the state's register of contractors", "us-ny-dol-contractors", d)
OWNS = {"SHAREHOLDER", "MEMBER", "MANAGING MEMBER", "PARTNER", "GENERAL PARTNER", "LIMITED PARTNER", "INDIVIDUAL", "BENEFICIARY"}
def chicago():
    D, A = "data.cityofchicago.org", {}
    for r in table(D, "r5kz-chrr", ["account_number", "legal_name", "doing_business_as_name", "city", "state", "zip_code", "license_start_date"]):
        st["Chicago licences"] += 1; k = company(r["legal_name"], r["doing_business_as_name"], r["city"], r["state"], r["zip_code"], "us-chicago", iso(r["license_start_date"]))
        if k: A[r["account_number"]] = k
    for r in table(D, "ezma-pppn", ["account_number", "owner_first_name", "owner_middle_initial", "owner_last_name", "owner_name", "owner_title"]):
        t = clean(r["owner_title"]).upper(); st["Chicago owners"] += 1; k = A.get(r["account_number"])
        if k and t not in ("SOLE PROPRIETOR", "SPOUSE", "NOT APPLICABLE", ""): own = t in OWNS; person(k, r["owner_name"] or full(r["owner_first_name"], r["owner_middle_initial"], r["owner_last_name"]), "controls" if own else "officer_of", f"{t.capitalize()} (owner, share not stated)" if own and t != "INDIVIDUAL" else "Owner (share not stated)" if own else "Officer named on the licence" if t == "OTHER" else t.capitalize(), "us-chicago", CO[k]["b"])
def ny_state():
    for r in table("data.ny.gov", "nhjr-rpi2", ["facility_name", "facility_name_overflow", "facility_city", "facility_state", "facility_zip_code", "owner_name", "owner_name_overflow", "last_renewal_date", "expiration_date"]):
        st["New York garages"] += 1; o = full(r["owner_name"], r["owner_name_overflow"]); f = full(r["facility_name"], r["facility_name_overflow"]); d = DAY if (iso(r["expiration_date"]) or "") >= DAY else iso(r["last_renewal_date"])
        if FORM.search(" ".join(norm(o))): company(o, f, r["facility_city"], r["facility_state"], r["facility_zip_code"], "us-ny-dmv", d, "Vehicle business licensed in New York")
        else: person(company(f, None, r["facility_city"], r["facility_state"], r["facility_zip_code"], "us-ny-dmv", d, "Vehicle business licensed in New York"), o, "controls", "Owner (share not stated)", "us-ny-dmv", d)
    for r in table("data.ny.gov", "d6dy-3h7r", ["owner_name", "trade_name", "city", "statecode", "zipcode", "inspection_date"]): st["New York food shops"] += 1; company(r["owner_name"], r["trade_name"], r["city"], r["statecode"], r["zipcode"], "us-ny-agm", iso(r["inspection_date"]), "Food shop inspected in New York")
def colorado():
    for r in table("data.colorado.gov", "37wu-kn3g", ["name", "fein", "principalcity", "principalstate", "principalzipcode", "authorizedofficername", "authorizedofficersigneddate", "cfoname", "cfosigneddate"]):
        st["Colorado charities"] += 1; e = re.sub(r"\D", "", r["fein"] or ""); d = iso(r["authorizedofficersigneddate"]); nm = r["name"]
        if len(e) != 9 or e[:2] == "00": continue
        k = company(nm, None, r["principalcity"], r["principalstate"], r["principalzipcode"], "us-co-sos-charities", d, "Charity or fundraiser registered in Colorado", None, e)
        person(k, r["authorizedofficername"], "officer_of", "Authorised officer of the charity", "us-co-sos-charities", d); person(k, r["cfoname"], "officer_of", "Chief financial officer of the charity", "us-co-sos-charities", iso(r["cfosigneddate"]))
FIRMS = re.compile(r"contractor|establishment|shop|company|recycler|facility|school|provider|carrier|storage|manufactur|broker|dealer|builder|agency|rental", re.I)
def texas():
    for r in table("data.texas.gov", "7358-krk7", ["license_type", "business_name", "business_city_state_zip", "owner_name", "license_expiration_date_mmddccyy"]):
        st["Texas licences"] += 1
        if not FIRMS.search(r["license_type"] or ""): continue
        m = re.match(r"(.*?)\s+([A-Z]{2})\s+(\d{5})", clean(r["business_city_state_zip"])); d = iso(r["license_expiration_date_mmddccyy"]); t, s, z = m.groups() if m else ("", "TX", ""); act = f"{clean(r['license_type'])}, licensed in Texas"; d = min(d, DAY) if d else None
        if FORM.search(" ".join(norm(r["owner_name"]))): company(r["owner_name"], r["business_name"], t, s, z, "us-tx-tdlr", d, act)
        else: o = clean(r["owner_name"]); person(company(r["business_name"], None, t, s, z, "us-tx-tdlr", d, act), person_name(o) if "," in o else o, "controls", "Owner named on the licence (share not stated)", "us-tx-tdlr", d)
    for r in table("data.texas.gov", "7hf9-qc9f", ["owner", "trade_name", "city", "state", "zip", "current_issued_date", "license_status"]): st["Texas drinks licences"] += 1; k = company(r["owner"], r["trade_name"], r["city"], r["state"], r["zip"], "us-tx-tabc", iso(r["current_issued_date"]), "Licensed to sell alcohol in Texas"); r["license_status"] == "Active" and still(k)
def cities():
    for r in table("data.lacity.org", "6rrh-rzua", ["business_name", "dba_name", "city", "zip_code", "location_start_date"]): st["Los Angeles"] += 1; still(company(r["business_name"], r.get("dba_name"), r["city"], "CA", r["zip_code"], "us-los-angeles", iso(r["location_start_date"])))
    for r in table("data.sf.gov", "g8m3-pdis", ["ownership_name", "dba_name", "city", "state", "business_zip", "dba_start_date", "dba_end_date"]): st["San Francisco"] += 1; still(company(r["ownership_name"], r["dba_name"], r["city"], r["state"] or "CA", r["business_zip"], "us-san-francisco", iso(r["dba_start_date"])), min(iso(r["dba_end_date"]) or DAY, DAY))
    for r in table("data.seattle.gov", "wnbq-64tb", ["business_legal_name", "trade_name", "city", "state", "zip"]): st["Seattle"] += 1; still(company(r["business_legal_name"], r["trade_name"], r["city"], r["state"], r["zip"], "us-seattle", None))
    for r in table("data.cityoforlando.net", "7388-4re5", ["business_name", "business_owner_name", "received_date", "license_status"]):
        st["Orlando"] += 1; o = r["business_owner_name"]; d = DAY if r["license_status"] == "Open" else iso(r["received_date"])
        if FORM.search(" ".join(norm(o))): company(o, r["business_name"], "Orlando", "FL", None, "us-orlando", d)
        else: person(company(r["business_name"], None, "Orlando", "FL", None, "us-orlando", d), o, "controls", "Owner named on the business tax receipt (share not stated)", "us-orlando", d)
    for r in table("data.nola.gov", "hjcd-grvu", ["businessname", "ownername", "city", "state", "zip"]):
        st["New Orleans"] += 1; o = r["ownername"]; d = DAY
        if FORM.search(" ".join(norm(o))): company(o, r["businessname"], r["city"], r["state"], r["zip"], "us-new-orleans", d)
        else: w = clean(o).split(); person(company(r["businessname"], None, r["city"], r["state"], r["zip"], "us-new-orleans", d), " ".join(w[1:] + w[:1]).title() if o.isupper() else o, "controls", "Owner named on the business licence (share not stated)", "us-new-orleans", d)
    for r in table("data.norfolk.gov", "dpi6-sct5", ["trading_as_name", "primary_owner", "business_opened_date"]): st["Norfolk"] += 1; still(company(r["primary_owner"], r["trading_as_name"], "Norfolk", "VA", None, "us-norfolk", iso(r["business_opened_date"])))
    for r in table("data.brla.gov", "xw6s-bcqm", ["tlegalname", "tname", "tphysicalcity", "tphysicalstate", "tphysicalzipcode5", "topendate", "tstatus"]): st["Baton Rouge"] += 1; k = company(r["tlegalname"], r["tname"], r["tphysicalcity"], r["tphysicalstate"] or "LA", r["tphysicalzipcode5"], "us-baton-rouge", iso(r["topendate"])); r["tstatus"] == "O" and still(k)
    for r in table("data.oregon.gov", "q9zj-c8r2", ["legal_business_name", "mail_city", "mail_state", "mail_zip", "insurer_status_date"]): st["Oregon employers"] += 1; still(company(r["legal_business_name"], None, r["mail_city"], r["mail_state"], r["mail_zip"], "us-or-dcbs", iso(r["insurer_status_date"]), "Employer insured for workers in Oregon"))
    for r in table("data.delaware.gov", "5zy2-grhr", ["business_name", "trade_name", "category", "current_license_valid_from", "city", "state", "zip"]): st["Delaware licences"] += 1; still(company(r["business_name"], r["trade_name"], r["city"], r["state"], r["zip"], "us-delaware-revenue", iso(r["current_license_valid_from"]), clean(r["category"]).capitalize() + ", licensed in Delaware"))
URL = {"us-nyc-hpd": "https://data.cityofnewyork.us/d/feu5-w2e2", "us-ny-dol-contractors": "https://data.ny.gov/d/i4jv-zkey", "us-nyc-dob": "https://data.cityofnewyork.us/d/ipu4-2q9a", "us-chicago": "https://data.cityofchicago.org/d/ezma-pppn", "us-ny-dmv": "https://data.ny.gov/d/nhjr-rpi2", "us-ny-agm": "https://data.ny.gov/d/d6dy-3h7r", "us-co-sos-charities": "https://data.colorado.gov/d/37wu-kn3g", "us-tx-tdlr": "https://data.texas.gov/d/7358-krk7", "us-tx-tabc": "https://data.texas.gov/d/7hf9-qc9f",
       "us-los-angeles": "https://data.lacity.org/d/6rrh-rzua", "us-san-francisco": "https://data.sf.gov/d/g8m3-pdis", "us-seattle": "https://data.seattle.gov/d/wnbq-64tb", "us-orlando": "https://data.cityoforlando.net/d/7388-4re5", "us-new-orleans": "https://data.nola.gov/d/hjcd-grvu", "us-norfolk": "https://data.norfolk.gov/d/dpi6-sct5", "us-baton-rouge": "https://data.brla.gov/d/xw6s-bcqm", "us-or-dcbs": "https://data.oregon.gov/d/q9zj-c8r2", "us-delaware-revenue": "https://data.delaware.gov/d/5zy2-grhr"}
LISTS = {"nyc_homes": nyc_homes, "nyc": nyc, "chicago": chicago, "ny_state": ny_state, "colorado": colorado, "texas": texas, "cities": cities}
for n, f in LISTS.items():   # Chicago waits: its data portal asks for a notice on our site and an undertaking, which is the owner's decision
    if n in ARGS or not ARGS and n != "chicago": f(); print(n, len(CO), "companies", len(P), "people and firms behind them", flush=True)
W = writer("usown-v1"); ev = lambda s, d: no({"src": s, "as_of": d, "seen": DAY, "url": URL[s]}); B = {}; OLD = f"{int(DAY[:4]) - 8}"
for k, o in CO.items():
    b = B[k] = company_bid("US-LOCAL-RECORD", f"{k[0]}|{k[1]}"); at = o["seen"].most_common(1); town, z = at[0][0] if at else (None, None); old = bool(o["b"]) and o["b"] < OLD
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["name"], "trading_name": o["trade"], "ids": [f"US-EIN:{o['ein']}"] if o["ein"] else None, "country": "US", "region": k[1], "city": town, "postcode": z, "activity": o["act"], "historic": old or None, "status": f"Known on {o['b']}, not confirmed since" if old else None, "first_seen": o["a"], "ev": ev(o["src"], o["b"])}))
    st["companies"] += 1; st["companies last seen more than eight years ago"] += old
    if o["ein"]:
        W.put("ids", b, {"id": f"US-EIN:{o['ein']}", "bid": b, "method": "official_id"}); t = company_bid("US-EIN", o["ein"])
        if t != b: link(W, {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "official_id_crossref", "ev": ev(o["src"], o["b"])})
by = collections.defaultdict(list)
for (k, w, org), o in P.items():
    if k in B: by[k].append((o[5] or "", w, org, o))
for k, L in by.items():
    L.sort(key=lambda t: t[0], reverse=True); b = B[k]
    for _, w, org, (who, kind, role, src, a, z) in L[:15]:   # a managing agent files for many owners and an old company has had many signatories: the newest fifteen
        if org: x = company_bid("US-LOCAL-RECORD", f"{w}|{k[1]}") if (w, k[1]) in B else foreign.bid("US", None, who)[0]; (w, k[1]) in B or W.put("entities", x, {"bid": x, "kind": "company", "name": who, "country": "US", "identity": "unresolved", "ev": ev(src, z)}); meth = "country+name"; st["firms named behind a company"] += 1
        else: x = person_bid(f"US-LOCAL-RECORD:{k[0]}|{k[1]}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); meth = "unresolved_local"; st["people named behind a company"] += 1
        if x == b: continue
        old = bool(z) and z < OLD; link(W, {"from": x, "to": b, "type": kind, "role": role, "from_date": a, "as_of": z, "status": "historic" if old else "active", "basis": "source_states", "conf": 0.6 if kind == "controls" else 0.5, "method": meth, "ev": ev(src, z)}); st[kind] += 1
    st["companies with a name behind them"] += 1
if not TEST and not ARGS and (st["companies"] < 700_000 or st["companies with a name behind them"] < 200_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
if ARGS and not TEST: raise SystemExit("one list alone is for a trial: nothing written")
W.close(dict(st))
