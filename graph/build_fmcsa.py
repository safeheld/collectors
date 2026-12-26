"""fmcsa-v1: the US motor carrier register (Company Census File, Federal Motor Carrier Safety Administration, data.transportation.gov az4n-8mr2, a work of the US government): every trucking, bus and freight
company with a USDOT number, with the officers it names. Kept: name, trading name, town, state, status, date, officers' names. Not kept: street, telephone, e-mail. A carrier registered as an individual is a one-person business
and its town is not kept either. Prints counts only.   Usage: build_fmcsa.py | build_fmcsa.py test <a csv file>"""
import collections, csv, io, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from urllib.parse import quote
COLS = "dot_number,legal_name,dba_name,company_officer_1,company_officer_2,status_code,add_date,mcs150_date,business_org_desc,phy_city,phy_state,phy_country,dun_bradstreet_no"
API = "https://data.transportation.gov/resource/az4n-8mr2."; st = collections.Counter(); DROP = re.compile(r"^(NONE|N/?A|SAME|OWNER|PRESIDENT|MEMBER|MANAGER|SELF|UNKNOWN|X+|NA|\W*)$", re.I)
def day(x): x = re.sub(r"\D", "", x or "")[:8]; return f"{x[:4]}-{x[4:6]}-{x[6:]}" if re.match(r"(19|20)\d\d[01]\d[0-3]\d$", x) else None
def rows():
    if TEST: yield from csv.DictReader(open(ARGS[0], encoding="utf-8")); return
    last = "0"
    while True:   # page by page in the order of the site's own row number, so no row is missed or read twice
        q = f"csv?$select=:id,{COLS}&$order=:id&$limit=100000" + (f"&$where=:id>'{last}'" if last != "0" else ""); n = 0
        for w in range(14):   # the site turns away too many questions at once: wait longer each time, never faster
            p = subprocess.run(["curl", "-sS", "--fail", "--max-time", "900", "-A", UA, API + quote(q, safe="?=&,$:")], capture_output=True); d = p.stdout.decode("utf-8", "replace")
            if p.returncode == 0 and '"dot_number"' in d[:400]: break
            time.sleep(20 * (w + 1))
        else: raise SystemExit("the site stopped answering: nothing written")
        time.sleep(3)
        for r in csv.DictReader(io.StringIO(d, newline="")): n += 1; last = r[":id"]; yield r
        print("rows so far", st["rows"], flush=True)
        if not n: return
FOREIGN = {"CA": "CA", "MX": "MX", "CANADA": "CA", "MEXICO": "MX"}; W = writer("fmcsa-v1"); seen = set()
for r in rows():
    st["rows"] += 1; n = clean(r["dot_number"]).lstrip("0"); nm = clean(r["legal_name"])
    if not n.isdigit() or len(nm) < 2 or n in seen: st["no number, no name or twice"] += 1; continue
    seen.add(n); org = clean(r["business_org_desc"]).upper(); solo = (org.startswith("INDIVIDUAL") or "SOLE" in org) and not re.search(r"\b(LLC|INC|CORP|LTD|LLP|LP|CO)\b", " ".join(norm(nm)))
    b = company_bid("US-DOT", n); act = clean(r["status_code"]).upper(); c = FOREIGN.get(clean(r["phy_country"]).upper(), "US"); ev = {"src": "us-fmcsa", "seen": DAY, "url": f"https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=USDOT&query_string={n}"}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": clean(r["dba_name"]) or None, "ids": [f"US-DOT:{n}"], "country": c, "region": clean(r["phy_state"]) or None, "city": None if solo else clean(r["phy_city"]).title(), "legal_form": "One-person business" if solo else (org.capitalize() or None), "one_person": True if solo else None,
                             "status": "Active motor carrier registration" if act == "A" else "Motor carrier registration not active", "registered_as_carrier": day(r["add_date"]), "activity": "Road transport (US motor carrier register)", "ev": ev}))
    W.put("ids", b, {"id": f"US-DOT:{n}", "bid": b, "method": "official_id"}); st["one-person businesses" if solo else "companies"] += 1; st["active"] += act == "A"; got = set()
    if solo: continue
    for o in (r["company_officer_1"], r["company_officer_2"]):
        o = clean(o); k = " ".join(sorted(norm(o)))
        if DROP.match(o) or len(norm(o)) < 2 or len(norm(o)) > 6 or re.search(r"[\d@]", o) or is_org(o) or k in got: st["officer left out"] += bool(o); continue
        got.add(k); x = person_bid(f"US-DOT-LOCAL:{n}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": o.title() if o.isupper() or o.islower() else o, "method": "unresolved_local"}); st["officers"] += 1   # known inside one company only: a name in two companies is never joined
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Officer named to the US motor carrier register", "as_of": day(r["mcs150_date"]) or day(r["add_date"]), "status": "active" if act == "A" else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
    st["companies with a named officer"] += bool(got)
print(dict(st))
if not TEST and st["rows"] < 4_000_000: raise SystemExit("too few rows read: nothing written")
W.close(dict(st))
