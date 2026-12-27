"""usresp-v1: the person who answers for an American company, from open licence files that print the company and that person side by side:
 fl  Florida, Department of Business and Professional Regulation: building, electrical and architecture licences (the licensed person who qualifies the company) and estate agencies (their brokers); renewed daily, public records under chapter 119 of the Florida Statutes, https://www2.myfloridalicense.com/instant-public-records/
 ca  California, Department of Real Estate: estate agencies and their designated officers, renewed daily, https://www.dre.ca.gov/Licensees/ExamineeLicenseeListDataFiles.html
 or  Oregon, Construction Contractors Board: contractors and their responsible managing individual, https://data.oregon.gov/d/g77e-6bhs
 ph  City of Philadelphia, Licenses and Inspections: owners named on business licences, https://opendataphilly.org/datasets/licenses-and-inspections-business-licenses/
 sb  Small Business Administration, SBIR and STTR awards: the officer who speaks for each research firm (US government work), https://www.sbir.gov/data-resources
A company carries the same record number as in usown-v1 (name and state), so the two meet. Kept: company, trading name, town, state, ZIP code, licence, the person's name and what he is to the company. Not kept: street, telephone, e-mail, race or sex, anybody trading in his own name.
Prints counts only.   Usage: build_usresp.py [test] [fl|ca|or|ph|sb]"""
import collections, csv, io, json, os, re, sys, urllib.parse, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; import foreign
from states import ST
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
def turn(who):   # "WALTERS, DENNIS D" or "KEARNEY, RAYMOND J JR"
    return person_name(who)
FL = "https://www2.myfloridalicense.com/sto/file_download/extracts/"
def rows(url, enc="latin-1"): return csv.reader(l.replace("\0", "") for l in curl_lines(url, enc))
def fl():
    for f, act in (("/CONSTRUCTIONLICENSE_1.csv", "Building contractor licensed in Florida"), ("lic08el.csv", "Electrical contractor licensed in Florida"), ("lic02ai.csv", "Architect or interior designer licensed in Florida")):
        for r in rows(FL + f):   # board, class, person, company, -, street x3, town, state, ZIP, county, number, C = current, A = active, first day, status day, last day
            if len(r) < 18: continue
            st["Florida licences"] += 1; firmn, who = r[3], r[2]
            if not clean(firmn) or "," not in who: continue
            last, day = iso(r[17]), iso(r[16]); now = r[13] == "C" and r[14] != "I" and (last or "") >= DAY
            k = company(firmn, None, r[8], r[9], r[10], "us-fl-dbpr", DAY if now else min(filter(None, (last, day, DAY)), default=None), act); person(k, turn(who), "officer_of", "Licensed person who answers for the company's work (qualifying agent)", "us-fl-dbpr", DAY if now else min(filter(None, (last, day)), default=None))
    for n in range(1, 15):   # estate agents: a broker (rank BK) is entered with the company whose broker he is
        for r in rows(FL + f"RE_rgn{n}.csv"):
            if len(r) < 21: continue
            st["Florida estate agents"] += 1; last = iso(r[17]); now = r[14] == "Current" and (last or "") >= DAY; day = DAY if now else last
            if r[1].startswith("2502"): company(r[2], r[3], r[8], r[9], r[10], "us-fl-dbpr", day, "Estate agency licensed in Florida"); continue
            if r[4].startswith("BK") and clean(r[21] if len(r) > 21 else ""): k = company(r[21], None, None, "FL", None, "us-fl-dbpr", day, "Estate agency licensed in Florida"); person(k, turn(r[2]), "officer_of", "Broker of the company", "us-fl-dbpr", day)
def ca():
    z = zipfile.ZipFile(io.BytesIO(curl("https://secure.dre.ca.gov/datafile/CurrList.zip")))
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "latin-1", newline="")):
        if r["lic_type"] != "Corporation": continue
        st["California estate agencies"] += 1; s = clean(r["state"]).upper()[:2]; k = company(r["lastname_primary"], None, r["city"], s if s in STATES else "CA", r["zip_code"], "us-ca-dre", DAY, "Estate agency licensed in California")
        if r["related_lic_type"] == "Officer": w = clean(f"{r['related_firstname_secondary']} {r['related_lastname_primary']} {r['related_name_suffix']}"); person(k, w, "officer_of", "Designated officer, answers to the state for the company", "us-ca-dre", DAY)
def or_():
    for r in socrata("data.oregon.gov", "g77e-6bhs"):
        st["Oregon contractors"] += 1; k = company(r["full_name"], None, r["city"], r["state"], r["zip_code"], "us-or-ccb", DAY, "Building contractor licensed in Oregon"); person(k, r["rmi_name"], "officer_of", "Responsible managing individual on the contractor licence", "us-or-ccb", DAY)
def ph():
    q = "select legalname, business_name, business_mailing_address, licensestatus, mostrecentissuedate, inactivedate, ownercontact1name a, ownercontact2name b from business_licenses where legalentitytype='Company' and (ownercontact1name is not null or ownercontact2name is not null)"
    for r in csv.DictReader(io.StringIO(curl("https://phl.carto.com/api/v2/sql?format=csv&q=" + urllib.parse.quote(q)).decode("utf-8", "replace"))):
        st["Philadelphia licences"] += 1; m = re.search(r"(.*?)[ ,]+([A-Z]{2})\s+(\d{5})", r["business_mailing_address"] or ""); d = DAY if r["licensestatus"] == "Active" else iso(r["mostrecentissuedate"])
        k = company(r["legalname"], r["business_name"], None, m.group(2) if m and m.group(2) in STATES else "PA", m.group(3) if m else None, "us-philadelphia", d, "Licensed to do business in Philadelphia")
        for w in (r["a"], r["b"]): person(k, w, "controls", "Owner named on the business licence (share not stated)", "us-philadelphia", d)
OFFICE = re.compile(r"\b(PRESIDENT|CEO|C E O|CHIEF|CFO|COO|CTO|OWNER|FOUNDER|MEMBER|PARTNER|PRINCIPAL|DIRECTOR|CHAIRMAN|TREASURER|SECRETARY|VP|MANAGER)\b"); NOTHEAD = re.compile(r"\b(PROGRAM|PROJECT|CONTRACTS?|GRANTS?|OFFICE|ACCOUNT\w*|BUSINESS DEVELOPMENT|MARKETING|SALES|PROPOSALS?|ENGINEERING|RESEARCH|SCIENTIST|ASSISTANT|ASSOCIATE|PRINCIPAL INVESTIGATOR|SCIENTIFIC|TECHNICAL|HR|PRODUCT|ADMINISTRATIVE|LAB\w*)\b")
def sb():
    for r in csv.DictReader(l.lstrip("\ufeff") for l in curl_lines("https://data.www.sbir.gov/mod_awarddatapublic_no_abstract/award_data_no_abstract.csv")):
        st["research awards"] += 1; s = ST.get(clean(r["State"]).upper(), clean(r["State"])[:2]); d = iso(r["Proposal Award Date"]) or (r["Award Year"] + "-01-01" if re.match(r"(19|20)\d\d$", r["Award Year"] or "") else None); u = clean(r["UEI"]).upper()
        k = company(r["Company"], None, r["City"], s, r["Zip"], "us-sbir", d, "Research firm funded by the United States government", f"US-UEI:{u}" if re.fullmatch(r"[A-Z0-9]{12}", u) else None); t = " ".join(norm(r["Contact Title"]))
        if OFFICE.search(t) and not NOTHEAD.search(t): own = re.search(r"\b(OWNER|MANAGING MEMBER)\b", t); person(k, r["Contact Name"], "controls" if own else "officer_of", clean(r["Contact Title"])[:60] + (" (share not stated)" if own else ""), "us-sbir", d)
URL = {"us-fl-dbpr": "https://www2.myfloridalicense.com/instant-public-records/", "us-ca-dre": "https://www.dre.ca.gov/Licensees/ExamineeLicenseeListDataFiles.html", "us-or-ccb": "https://data.oregon.gov/d/g77e-6bhs", "us-philadelphia": "https://opendataphilly.org/datasets/licenses-and-inspections-business-licenses/", "us-sbir": "https://www.sbir.gov/data-resources"}
# Florida's department refuses our jobs' machines (403, 27 December 2026): its lists are left out
LISTS = {"fl": fl, "ca": ca, "or": or_, "ph": ph, "sb": sb}
for n, f in LISTS.items():
    if n in ARGS or (not ARGS and n != "fl"): f(); print(n, len(CO), "companies", len({k for k, _ in P}), "with a person", flush=True)
W = writer("usresp-v1"); ev = lambda s, d: no({"src": s, "as_of": d, "seen": DAY, "url": URL[s]}); OLD = f"{int(DAY[:4]) - 8}"; by = collections.defaultdict(list)
for (k, w), o in P.items(): by[k].append((o[5] or "", w, o))
for k, o in CO.items():
    if k not in by: continue   # a company without a person adds nothing here
    b = company_bid("US-LOCAL-RECORD", f"{k[0]}|{k[1]}"); at = o["seen"].most_common(1); town, z = at[0][0] if at else (None, None); old = bool(o["b"]) and o["b"] < OLD
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["name"], "trading_name": o["trade"], "ids": sorted(o["ids"])[:3], "country": "US", "region": k[1], "city": town, "postcode": z, "activity": o["act"], "historic": old or None, "status": f"Known on {o['b']}, not confirmed since" if old else None, "first_seen": o["a"] if o["a"] != DAY else None, "ev": ev(o["src"], o["b"])})); st["companies"] += 1
    for i in sorted(o["ids"])[:3]: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
    for _, w, (who, kind, role, src, a, z_) in sorted(by[k], key=lambda t: t[0], reverse=True)[:15]:
        x = person_bid(f"US-LOCAL-RECORD:{k[0]}|{k[1]}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); past = bool(z_) and z_ < OLD
        link(W, {"from": x, "to": b, "type": kind, "role": role, "from_date": a if a != DAY else None, "as_of": z_, "status": "historic" if past else "active", "basis": "source_states", "conf": 0.6 if kind == "controls" else 0.5, "method": "unresolved_local", "ev": ev(src, z_)}); st[kind] += 1
if ARGS and not TEST: raise SystemExit("one list alone is for a trial: nothing written")
if not TEST and st["companies"] < 50_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
