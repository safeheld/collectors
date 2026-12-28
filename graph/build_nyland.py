"""nyland-v1: State of New York outside New York City, what each company owns in land and buildings, from the yearly assessment rolls of every town and city.
Source: Department of Taxation and Finance, Property Assessment Data from Local Assessment Rolls, renewed yearly: https://data.ny.gov/d/7vem-aaz7 . Terms of the State's open data site: "among the least restrictive of any terms of service in furtherance of promoting the sharing, utilization, and reuse of Open Data" (https://data.ny.gov/download/77gx-ii52/application/pdf ). The same terms cover ny-v1, already held.
Only rows with no first name of an owner are asked for. Some towns write a private owner's whole name in the box for the last name, so only names that carry a company's form are kept and the rest is dropped as it is read; family and living trusts, estates, towns, the State and schools are left out.
A company carries the same record number as in usown-v1 (its name and the state of its postal address), so they meet; a name without a state is taken for New York. The name is all the roll gives: no company number.
Kept per company: number of parcels, full market value, counties, towns with most, kinds of property. Not kept: addresses of single parcels, private owners. Prints counts only.   Usage: build_nyland.py [test] [county] [all, with test: every county]"""
import collections, csv, io, json, os, re, sys, time, urllib.parse
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
from firmname import firm
st = collections.Counter(); C = {}; PAGE = "https://data.ny.gov/d/7vem-aaz7"; API = "https://data.ny.gov/resource/7vem-aaz7."; ONE = next((a for a in ARGS if a != "all"), "Albany" if TEST and "all" not in ARGS else None); N = 50000
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P C|COMPANY|CO|HDFC|FUND|ASSOCIATES|PARTNERS|PARTNERSHIP|REALTY|HOLDINGS|BANK)$|\b(LLC|INC|CORP|LTD|HDFC)\b")
OUT = re.compile(r"\b(TRUSTEES?|(LIVING|FAMILY|REVOCABLE|IRREVOCABLE|IRREV|REV|RESIDENCE) TRUST|REV TR|IRREV TR|LIFE ESTATE|ESTATE OF|EST OF|(CITY|TOWN|VILLAGE|COUNTY|STATE|PEOPLE) OF|SCHOOL DIST\w*|FIRE DIST\w*|CENTRAL SCHOOL|HOUSING AUTHORITY|UNITED STATES|USA|UNKNOWN)\b")
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
def ask(ext, **k): time.sleep(1); return curl(API + ext + "?" + urllib.parse.urlencode({"$" + a: v for a, v in k.items()}), 900)
year = max(r["roll_year"] for r in json.loads(ask("json", select="roll_year,count(*) as n", group="roll_year")) if re.fullmatch(r"20\d\d", r["roll_year"]) and int(r["n"]) > 4_000_000); W0 = f"roll_year='{year}' AND primary_owner_first_name IS NULL"
counties = {r["county_name"]: int(r["n"]) for r in json.loads(ask("json", select="county_name,count(*) as n", where=W0, group="county_name", limit=100)) if r.get("county_name")}
if len(counties) < 50: raise SystemExit("too few counties on the roll: nothing written")
for c in sorted(counties):
    if ONE and c != ONE: continue
    last, got = "", 0
    while True:   # each page begins after the last line of the page before
        R = list(csv.DictReader(io.StringIO(ask("csv", select=":id,primary_owner_last_name,mailing_address_city,mailing_address_state,mailing_address_zip,municipality_name,full_market_value,property_class_description", where=W0 + f" AND county_name='{c}'" + (f" AND :id > '{last}'" if last else ""), order=":id", limit=N).decode("utf-8-sig", "replace"))))
        for r in R:
            got += 1; nm = clean(r["primary_owner_last_name"]).strip(' ,"'); w = " ".join(norm(nm))
            if len(nm) < 5 or len(w.split()) < 2 or OUT.search(w): st["trusts, public bodies, estates: left out"] += 1; continue
            if not FORM.search(w) and not firm(nm): st["no company form: left out"] += 1; continue
            s = clean(r["mailing_address_state"]).upper()[:2]; s = s if s in STATES else "NY"; o = C.setdefault((w, s), {"n": nm, "p": 0, "v": 0, "t": collections.Counter(), "c": set(), "k": collections.Counter(), "at": collections.Counter()})
            try: v = float(r["full_market_value"] or 0)
            except ValueError: v = 0
            o["p"] += 1; o["v"] += v; o["t"][clean(r["municipality_name"])] += 1; o["c"].add(c); o["k"][clean(r["property_class_description"])] += 1; z = re.sub(r"\D", "", r["mailing_address_zip"] or "")[:5]
            if len(z) == 5 and z != "00000": o["at"][(clean(r["mailing_address_city"]).title(), z)] += 1
        if len(R) < N: break
        last = R[-1][":id"]
    st["rows read"] += got
    if got < counties[c] * .98: raise SystemExit(f"{c}: {got} of {counties[c]} rows arrived: nothing written")
W = writer("nyland-v1"); ev = {"src": "us-ny-assessment-roll", "as_of": year, "seen": DAY, "url": PAGE}
for (w, s), o in C.items():
    b = company_bid("US-LOCAL-RECORD", f"{w}|{s}"); at = o["at"].most_common(1); town, z = at[0][0] if at else (None, None); st["companies"] += 1; st["parcels"] += o["p"]; st["companies with 10 parcels or more"] += o["p"] >= 10
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "country": "US", "region": s, "city": town, "postcode": z, "identity": "unresolved", "method": "name+state", "ev": ev}))
    W.put("links", b, no({"from": b, "to": b, "type": "property", "role": "Owner of land and buildings in New York State, outside New York City", "parcels": o["p"], "market_value": round(o["v"]) or None, "currency": "USD", "towns": [f"{t} ({n})" for t, n in o["t"].most_common(5)], "town_count": len(o["t"]), "departments": sorted(o["c"])[:12],
        "kinds": [k for k, _ in o["k"].most_common(4) if k], "as_of": year, "status": "active", "basis": "source_states", "conf": .8, "method": "name+state", "ev": ev}))
if not ONE and st["companies"] < 150_000: raise SystemExit(f"only {st['companies']} companies: nothing written")
W.close(dict(st))
