"""usshops-v1: American one-person businesses that trade under a name of their own, with the owner the state or city names, trading or closed. The companies of the same lists are in us-v1 and usown-v1, which leave these out. Read whole from the open-data sites, no account:
Texas, every place with a sales tax permit in the last four years (Comptroller of Public Accounts, https://data.texas.gov/d/3kx8-uryv , Public Domain); Los Angeles, every business ever registered (Office of Finance, https://data.lacity.org/d/r4uk-afju , CC0 1.0);
San Francisco, registered business locations (Treasurer, https://data.sf.gov/d/g8m3-pdis , Open Data Commons Public Domain Dedication); Chicago, business licences since 2002 (https://data.cityofchicago.org/d/r5kz-chrr , terms of the city's data portal).
Kept: trade name, trade code, town, state, opened, closed, owner's name. Not kept: street and ZIP code (many work from home), taxpayer number, telephone. Left out: whoever trades under their own name. Prints counts only.   Usage: build_usshops.py [test] [texas|la|sf|chicago]"""
import collections, csv, json, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); W = writer("usshops-v1"); B, P = {}, {}; SRC = {"texas": ("data.texas.gov", "3kx8-uryv", "us-tx-sales-tax"), "la": ("data.lacity.org", "r4uk-afju", "us-la-businesses"), "sf": ("data.sf.gov", "g8m3-pdis", "us-sf-businesses"), "chicago": ("data.cityofchicago.org", "r5kz-chrr", "us-chicago-licences")}
key = lambda x: " ".join(norm(x)); NIL = re.compile(r"(N A|NA|NONE|SAME|SELF|OWNER|DBA|UNKNOWN|X+|HOME|OFFICE|RENTAL|RENTALS|TBD|\d+)")
def rows(k, cols, where=None):
    d, ds, _ = SRC[k]; w = {"$where": where} if where else {}; want = int(json.loads(curl(f"https://{d}/resource/{ds}.json?" + urllib.parse.urlencode({"$select": "count(*) as n", **w}), 300))[0]["n"]); n = 0
    for r in csv.DictReader(curl_lines(f"https://{d}/resource/{ds}.csv?" + urllib.parse.urlencode({"$select": ",".join(cols), "$limit": 20000000, **w}))): n += 1; yield r
    st[f"{k}: rows"] = n
    if abs(n - want) > 500: raise SystemExit(f"{k}: {n} rows, {want} stated: nothing written")
def add(k, owner, trade, town, state, a, z, act):   # one person's one trade name in one town is one business, however many permits it had
    owner, trade = clean(owner).strip(" ,.*"), clean(trade).strip(" ,.*\"'"); o, t = key(owner), key(trade)
    if len(o.split()) < 2 or len(o) < 6 or re.search(r"\d", owner) or is_org(owner) or firm(owner) or len(o.split()) > 5: st[f"{k}: owner is a company, or not a person's name"] += 1; return
    if len(t) < 3 or NIL.fullmatch(t) or not re.search(r"[A-Z]{2}", t): st[f"{k}: no trade name"] += 1; return
    if set(t.split()) <= set(o.split()) or set(o.split()) <= set(t.split()) and len(t.split()) == len(o.split()): st[f"{k}: trades under the owner's own name, left out"] += 1; return
    q = (k, o, t, key(town)); e = B.get(q)
    if e is None: B[q] = [owner, trade, clean(town).title(), state, a, z, act, 1]
    else: e[4] = min(filter(None, (e[4], a)), default=None); e[5] = None if not z or not e[5] else max(z, e[5]); e[6] = e[6] or act; e[7] += 1
WHAT = [a for a in ARGS if a in SRC] or [x for x in SRC if x != "chicago"]   # Chicago waits: the terms of its data portal ask for a notice on our site and an undertaking, which is the owner's decision
if "texas" in WHAT:
    for r in rows("texas", ["tp_name", "loc_name", "loc_city", "loc_state", "naics", "permit_date", "first_sale_date", "out_of_business_date"], "org_type='IS'"): add("texas", r["tp_name"], r["loc_name"], r["loc_city"], r["loc_state"] or "TX", iso(r["first_sale_date"]) or iso(r["permit_date"]), iso(r["out_of_business_date"]), r["naics"])
if "la" in WHAT:
    for r in rows("la", ["business_name", "dba_name", "city", "naics", "location_start_date", "location_end_date"], "dba_name is not null"): add("la", r["business_name"], r["dba_name"], r["city"], None, iso(r["location_start_date"]), iso(r["location_end_date"]), r["naics"])
if "sf" in WHAT:
    for r in rows("sf", ["ownership_name", "dba_name", "city", "state", "self_reported_naics_code", "location_start_date", "dba_start_date", "location_end_date", "dba_end_date"]): add("sf", r["ownership_name"], r["dba_name"], r["city"], r["state"], iso(r["dba_start_date"]) or iso(r["location_start_date"]), iso(r["dba_end_date"]) or iso(r["location_end_date"]), r["self_reported_naics_code"])
if "chicago" in WHAT:
    last = {}
    for r in rows("chicago", ["legal_name", "doing_business_as_name", "city", "state", "license_description", "license_start_date", "expiration_date"]): z = iso(r["expiration_date"]); add("chicago", r["legal_name"], r["doing_business_as_name"], r["city"], r["state"], iso(r["license_start_date"]), z if z and z < DAY else None, r["license_description"])
for (k, o, t, c), (owner, trade, town, state, a, z, act, n) in B.items():
    d, ds, src = SRC[k]; ev = {"src": src, "seen": DAY, "url": f"https://{d}/d/{ds}"}; region = {"texas": "TX", "la": "CA", "sf": "CA", "chicago": "IL"}[k]; b = company_bid("US-SHOP", f"{k}|{o}|{t}|{c}"); x = person_bid(f"US-SHOP-LOCAL:{k}|{o}|{t}|{c}"); live = not z
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True, "name": trade.title() if trade.isupper() else trade, "country": "US", "region": clean(state).upper()[:2] or region, "city": town or None, "legal_form": "One-person business", "status": "active" if live else "Licence ended" if k == "chicago" else "Closed", "founded": a if a and "1850" < a <= DAY else None, "dissolved": z, "activity_code": act if act and act[:1].isdigit() else None, "activity": act if act and not act[:1].isdigit() else None, "identity": "unresolved", "ev": ev}))
    W.put("entities", x, {"bid": x, "kind": "person", "name": owner.title() if owner.isupper() else owner, "country": "US", "method": "unresolved_local"}); link(W, {"type": "officer_of", "from": x, "to": b, "role": "Owner (one-person business)", "status": "active" if live else "ended", "to_date": z, "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev})
    st["businesses with their owner"] += 1; st[f"{k}: businesses"] += 1; st["trading"] += live
print(dict(st), flush=True)
if not TEST and (len(WHAT) < 3 or st["businesses with their owner"] < 500_000): raise SystemExit("too few, or a trial of some lists: nothing written")
W.close(dict(st))
