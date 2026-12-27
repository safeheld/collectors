"""fmcsa-v1: the US motor carrier register (Company Census File, Federal Motor Carrier Safety Administration, data.transportation.gov az4n-8mr2, a work of the US government): every trucking, bus and freight
company with a USDOT number, with the officers it names. Kept: name, trading name, town, state, ZIP code, status, date, size of the fleet, safety rating, officers' names. Not kept: street, telephone, e-mail. A carrier registered as an individual is a one-person business
and its town is not kept either. Prints counts only.   Usage: build_fmcsa.py | build_fmcsa.py test <a csv file>"""
import collections, csv, io, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
COLS = "dot_number,legal_name,dba_name,company_officer_1,company_officer_2,status_code,add_date,mcs150_date,business_org_desc,phy_city,phy_state,phy_country,phy_zip,dun_bradstreet_no,power_units,total_drivers,safety_rating,hm_ind"
RATE = {"S": "Satisfactory", "C": "Conditional", "U": "Unsatisfactory"}; whole = lambda x: int(float(x)) if re.fullmatch(r"\d+(\.0*)?", (x or "").strip()) else 0
API = "https://data.transportation.gov/api/v3/views/az4n-8mr2/export.csv?accessType=DOWNLOAD"; st = collections.Counter(); DROP = re.compile(r"^(NONE|N/?A|SAME|OWNER|PRESIDENT|MEMBER|MANAGER|SELF|UNKNOWN|X+|NA|\W*)$", re.I)
def day(x): x = re.sub(r"\D", "", x or "")[:8]; return f"{x[:4]}-{x[4:6]}-{x[6:]}" if re.match(r"(19|20)\d\d[01]\d[0-3]\d$", x) else None
def rows():
    if TEST: yield from csv.DictReader(open(ARGS[0], encoding="utf-8")); return
    for w in range(20):   # the whole file in one download, at the address the US data catalogue publishes for it; read as it arrives, so the columns we do not keep are never stored
        p = subprocess.Popen(["curl", "-sS", "--fail", "--compressed", "--speed-limit", "1000", "--speed-time", "300", "-A", UA, API], stdout=subprocess.PIPE); n = 0; H = None
        for r in csv.DictReader(io.TextIOWrapper(p.stdout, encoding="utf-8", errors="replace", newline="")):
            n += 1; H = H or {k.upper(): k for k in r}; yield {k: r.get(H.get(k.upper(), "")) or "" for k in COLS.split(",")}
            if n % 500000 == 0: print("rows so far", n, flush=True)
        if p.wait() == 0 and n: return
        print("the site is busy or stopped part way after", n, "rows: again from the top, a carrier already read is not read twice", flush=True); time.sleep(30 * (w + 1))
    raise SystemExit("the site did not answer: nothing written")
FOREIGN = {"CA": "CA", "MX": "MX", "CANADA": "CA", "MEXICO": "MX"}; W = writer("fmcsa-v1"); seen = set()
for r in rows():
    st["rows"] += 1; n = clean(r["dot_number"]).lstrip("0"); nm = clean(r["legal_name"])
    if not n.isdigit() or len(nm) < 2 or n in seen: st["no number, no name or twice"] += 1; continue
    seen.add(n); org = clean(r["business_org_desc"]).upper(); solo = (org.startswith("INDIVIDUAL") or "SOLE" in org) and not re.search(r"\b(LLC|INC|CORP|LTD|LLP|LP|CO)\b", " ".join(norm(nm)))
    b = company_bid("US-DOT", n); act = clean(r["status_code"]).upper(); c = FOREIGN.get(clean(r["phy_country"]).upper(), "US"); ev = {"src": "us-fmcsa", "seen": DAY, "url": f"https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=USDOT&query_string={n}"}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": clean(r["dba_name"]) or None, "ids": [f"US-DOT:{n}"], "country": c, "region": clean(r["phy_state"]) or None, "city": None if solo else clean(r["phy_city"]).title(), "legal_form": "One-person business" if solo else (org.capitalize() or None), "one_person": True if solo else None,
                             "status": "Active motor carrier registration" if act == "A" else "Motor carrier registration not active", "registered_as_carrier": day(r["add_date"]), "postcode": None if solo else re.sub(r"\D", "", r["phy_zip"])[:5] or None,
                             "fleet": {"vehicles": whole(r["power_units"]), "drivers": whole(r["total_drivers"])} if act == "A" and (whole(r["power_units"]) or whole(r["total_drivers"])) else None, "safety_rating": RATE.get(clean(r["safety_rating"]).upper()[:1]), "hazardous_goods": True if clean(r["hm_ind"]).upper() == "Y" else None, "activity": "Road transport (US motor carrier register)", "ev": ev}))
    W.put("ids", b, {"id": f"US-DOT:{n}", "bid": b, "method": "official_id"}); st["one-person businesses" if solo else "companies"] += 1; st["active"] += act == "A"; got = set()
    if solo: continue
    for o in (r["company_officer_1"], r["company_officer_2"]):
        o = clean(o); k = " ".join(sorted(norm(o)))
        if DROP.match(o) or len(norm(o)) < 2 or len(norm(o)) > 6 or re.search(r"[\d@]", o) or is_org(o) or k in got: st["officer left out"] += bool(o); continue
        got.add(k); x = person_bid(f"US-DOT-LOCAL:{n}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": o.title() if o.isupper() or o.islower() else o, "method": "unresolved_local"}); st["officers"] += 1   # known inside one company only: a name in two companies is never joined
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Officer named to the US motor carrier register", "as_of": day(r["mcs150_date"]) or day(r["add_date"]), "status": "active" if act == "A" else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
    st["companies with a named officer"] += bool(got)
print(dict(st))
if not TEST and len(seen) < 4_000_000: raise SystemExit("too few rows read: nothing written")
W.close(dict(st))
