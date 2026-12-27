"""US federal registers into the graph: motor carriers (FMCSA census: name, address, fleet, drivers, company officers), tax-exempt
organisations (IRS master file, with directors from Form 990) and employers that sponsor a benefit plan (Department of Labor Form 5500).
The employer number (EIN) ties the last two to each other and to SEC filers. Individuals trading in their own name are left out."""
import collections, csv, gzip, io, json, os, re, subprocess, sys, tarfile, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; st = collections.Counter()
CO = re.compile(r"\b(LLC|L L C|INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|LLP|PLLC|PC|TRUCKING|TRANSPORT\w*|LOGISTICS|HAULING|FREIGHT|EXPRESS|CARRIERS?|SERVICES?|ENTERPRISES?|FARMS?|CONSTRUCTION|SONS|BROTHERS|BROS|GROUP|HOLDINGS|PARTNERS\w*|SUPPLY|EQUIPMENT|CONTRACTORS?|CONTRACTING|MOVING|DELIVERY|LEASING|INDUSTRIES|PRODUCTS|SYSTEMS|SCHOOL|CITY|COUNTY|TOWN|STATE|UNIVERSITY|CHURCH|DISTRICT|DEPARTMENT|ASSOCIATION|COOPERATIVE|COOP|FOUNDATION|LANDSCAPING|TOWING|ELECTRIC\w*|PLUMBING|ROOFING|EXCAVATING|MATERIALS|DISTRIBUT\w+|FOODS?|TOURS?|COACH|BUS|LINES?)\b")
W = Writer("usx-v1", ["entities", "ids", "links"])
clean = lambda x: " ".join(str(x or "").split())
def put(scheme, i, name, src, url=None, **kw):
    b = company_bid(scheme, i); W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": name, "ids": [f"{scheme}:{i}"], "country": "US", **kw, "ev": {"src": src, "seen": DAY, **({"url": url} if url else {})}}.items() if v not in (None, "")}); W.put("ids", b, {"id": f"{scheme}:{i}", "bid": b, "method": "official_id"}); return b
def officer(b, key, nm, role, src):
    nm = clean(nm); nk = " ".join(norm(nm))
    if len(nk) < 5 or len(nk.split()) < 2 or re.search(r"\d|\b(SAME|NONE|N A|UNKNOWN|VACANT|TBD)\b", nk): return
    x = person_bid(f"{key}|{nk}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm.title() if nm.isupper() else nm, "method": "unresolved_local"})
    l = {"from": x, "to": b, "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {"src": src, "seen": DAY}}; W.put("links", b, l); st["officers_" + src] += 1
    if shard(x) != shard(b): W.put("links", x, l)
def curl(u, out=None):
    for t in range(8):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900", "-A", UA, *(["-o", out] if out else []), u], capture_output=True)
        if r.returncode == 0: return out or r.stdout
        time.sleep(10 * (t + 1))
    raise SystemExit("not reachable: " + u[:120])
# --- motor carriers on the active census
F = "dot_number,legal_name,dba_name,phy_street,phy_city,phy_state,phy_zip,phy_country,company_officer_1,company_officer_2,business_org_desc,add_date,power_units,total_drivers,safety_rating,safety_rating_date,hm_ind"; last = "0"; cc = {"US": "US", "CA": "CA", "MX": "MX"}
RATE = {"S": "Satisfactory", "C": "Conditional", "U": "Unsatisfactory"}; seen = set()
while True:
    rows = json.loads(curl(f"https://data.transportation.gov/resource/az4n-8mr2.json?$select={F}&$where=status_code='A'%20AND%20dot_number%3E'{last}'&$order=dot_number&$limit=50000"))
    if not rows: break
    last = rows[-1]["dot_number"]
    for r in rows:
        n, nm = r["dot_number"].strip(), clean(r.get("legal_name")); org = r.get("business_org_desc")
        if n in seen or len(nm) < 3: continue
        seen.add(n)
        if org == "INDIVIDUAL" or org not in ("CORPORATION", "PARTNERSHIP") and not CO.search(" ".join(norm(nm))): st["individuals_left_out"] += 1; continue
        a = r.get("add_date") or ""; v, d = int(float(r.get("power_units") or 0)), int(float(r.get("total_drivers") or 0)); c = cc.get(r.get("phy_country") or "US", "US")
        b = put("US-DOT", n, nm, "us-fmcsa", f"https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=USDOT&query_string={n}", country=c, region="DOT", legal_form={"CORPORATION": "Corporation", "PARTNERSHIP": "Partnership"}.get(org), status="Active motor carrier", registered=f"{a[:4]}-{a[4:6]}-{a[6:8]}" if len(a) >= 8 else None,
                address=clean(r.get("phy_street")) or None, city=clean(r.get("phy_city")) or None, state=r.get("phy_state"), postcode=r.get("phy_zip"), trading_name=clean(r.get("dba_name")) or None, fleet={"vehicles": v, "drivers": d} if v or d else None, safety_rating=RATE.get(r.get("safety_rating")), hazardous_goods=r.get("hm_ind") == "Y" or None); st["carriers"] += 1
        for k in ("company_officer_1", "company_officer_2"): officer(b, f"US-DOT-LOCAL:{n}", r.get(k), "Company officer", "us-fmcsa")
    print("carriers", st["carriers"], last, flush=True)
if st["carriers"] < 500_000: raise SystemExit("carrier census broke off")
# --- employer numbers: exempt organisations and plan sponsors
E = {}; SUB = {"03": "charitable, educational or religious (501(c)(3))", "04": "social welfare (501(c)(4))", "05": "labour or agricultural (501(c)(5))", "06": "business league (501(c)(6))", "07": "social club (501(c)(7))", "14": "credit union (501(c)(14))", "92": "charitable trust (4947(a)(1))"}
for k in (1, 2, 3, 4):
    for r in csv.DictReader(io.StringIO(curl(f"https://www.irs.gov/pub/irs-soi/eo{k}.csv").decode("utf-8", "replace"))):
        i, nm = (r["EIN"] or "").strip().zfill(9), clean(r["NAME"])
        if len(i) != 9 or i in E or len(nm) < 2: continue
        ru = r.get("RULING") or ""
        E[i] = {"name": nm, "src": "us-irs-exempt", "legal_form": f"Tax-exempt organisation, {SUB.get(r['SUBSECTION'], 'section 501(c)(%s)' % (r['SUBSECTION'] or '').lstrip('0'))}", "status": "Tax-exempt status in force", "founded": None, "exempt_since": ru[:4] if ru[:4] > "1900" else None, "address": clean(r["STREET"]) or None, "city": clean(r["CITY"]), "state": r["STATE"], "postcode": r["ZIP"],
                "assets_usd": int(r["ASSET_AMT"]) if (r.get("ASSET_AMT") or "").isdigit() and int(r["ASSET_AMT"]) else None, "revenue_usd": int(r["REVENUE_AMT"]) if (r.get("REVENUE_AMT") or "").isdigit() and int(r["REVENUE_AMT"]) else None, "_year": r.get("TAX_PERIOD")}; st["exempt_organisations"] += 1
print("exempt organisations", st["exempt_organisations"], flush=True)
yr = int(DAY[:4])
for y in (yr - 1, yr - 2):
    for f, nm_, ein, pre, emp in (("F_5500", "SPONSOR_DFE_NAME", "SPONS_DFE_EIN", "SPONS_DFE_MAIL_US_", "TOT_PARTCP_BOY_CNT"), ("F_5500_SF", "SF_SPONSOR_NAME", "SF_SPONS_EIN", "SF_SPONS_US_", "SF_TOT_PARTCP_BOY_CNT")):
        z = zipfile.ZipFile(curl(f"https://askebsa.dol.gov/FOIA%20Files/{y}/Latest/{f}_{y}_Latest.zip", f"/tmp/{f}_{y}.zip")); d = csv.DictReader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))), "utf-8", errors="replace"))
        for r in d:
            i, nm = re.sub(r"\D", "", r.get(ein) or "").zfill(9), clean(r.get(nm_)); p = int(re.sub(r"\D", "", r.get(emp) or "") or 0)
            if i == "0" * 9 or len(nm) < 3: continue
            e = E.get(i)
            if not e: e = E[i] = {"name": nm, "src": "us-dol-5500", "status": f"Benefit plan sponsor, {y} filing", "address": clean(r.get(pre + "ADDRESS1")) or None, "city": clean(r.get(pre + "CITY")) or None, "state": r.get(pre + "STATE"), "postcode": r.get(pre + "ZIP")}; st["plan_sponsors"] += 1
            if p: e["plan_participants"] = max(p, e.get("plan_participants") or 0)
        print(f, y, "fields missing" if nm_ not in (d.fieldnames or []) or ein not in d.fieldnames else "", st["plan_sponsors"], flush=True)
B = {i: put("US-EIN", i, region="EIN", **{k: v for k, v in e.items() if v is not None and k != "_year"}) for i, e in E.items()}
import calendar   # the figures of its last return, as the tax authority publishes them: assets and revenue, with the month its year ended
for i, e in E.items():
    y = e.get("_year") or ""; f = {k: v for k, v in (("total_assets", e.get("assets_usd")), ("turnover", e.get("revenue_usd"))) if v}
    if not f or not re.fullmatch(r"(19|20)\d\d(0[1-9]|1[0-2])", y): continue
    W.put("links", B[i], {"from": B[i], "to": B[i], "type": "accounts", "status": "filed", "to_date": f"{y[:4]}-{y[4:]}-{calendar.monthrange(int(y[:4]), int(y[4:]))[1]:02d}", "currency": "USD", "standing": "not_graded", "figures": f, "basis": "source_states", "ev": {"src": "us-irs-exempt", "seen": DAY, "url": f"https://apps.irs.gov/app/eos/details/?ein={i}"}}); st["with assets or revenue"] += 1
for h in range(json.loads(store.get("src/fin/layers/people-more/done.json"))["parts"]):
    t = tarfile.open(fileobj=io.BytesIO(store.get(f"src/fin/layers/people-more/p{h:03d}.tar")))
    for m in t:
        for k, ps in json.loads(gzip.decompress(t.extractfile(m).read())).items():
            i = k[3:]
            if k[:3] != "US:" or not re.match(r"\d{9}$", i) or i not in B: continue
            for p in ps[:25]: officer(B[i], f"US-EIN-LOCAL:{i}", p[0], (p[1] or "Officer")[:1].upper() + (p[1] or "Officer")[1:60], "us-irs-990" if "plan sponsor" not in p[1] else "us-dol-5500")
t = tarfile.open(fileobj=io.BytesIO(store.get("src/fin/layers/ein/p000.tar")))
for m in t:   # the SEC states the employer number of its filers
    for i, x in json.loads(gzip.decompress(t.extractfile(m).read())).items():
        if i in B:
            s = company_bid("SEC-CIK", str(int(x[2]))); l = {"from": B[i], "to": s, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "official_id_crossref", "ev": {"src": "us-sec-edgar", "seen": DAY, "id": f"US-EIN:{i}"}}; W.put("links", B[i], l); st["joined_to_sec"] += 1
            if shard(s) != shard(B[i]): W.put("links", s, l)
print("us federal", dict(st), flush=True); W.close(dict(st))
