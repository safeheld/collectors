"""Who stands behind US investment firms and private companies, from filings with the Securities and Exchange Commission (US public domain):
Form ADV (every registered and exempt investment adviser, with its owners and executive officers from Schedules A and B) and
Form D (every company that raised money privately since 2008, with its directors, executive officers and promoters). Prints counts only."""
import collections, csv, datetime, io, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**9); DAY = time.strftime("%Y-%m-%d"); UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.com"; S = "https://www.sec.gov"; st = collections.Counter()
ENT = re.compile(r"\b(INC|INCORPORATED|LLC|L L C|LLP|LP|L P|LTD|LIMITED|CORP|CORPORATION|COMPANY|FUNDS?|TRUST|PARTNERS|PARTNERSHIP|CAPITAL|HOLDINGS?|GROUP|MANAGEMENT|ADVIS[OE]RS?|INVESTMENTS?|VENTURES?|EQUITY|BANK|FOUNDATION|ASSOCIATES|SERVICES|GP|PLC|GMBH|AG|SA|BV|NV)\b")
clean = lambda x: " ".join(str(x or "").split())
def curl(u, o=None):
    u = u if u.startswith("http") else S + u
    for t in range(7):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1500", "-A", UA, *(["-o", o] if o else []), u], capture_output=True)
        if r.returncode == 0: time.sleep(0.3); return o or r.stdout
        time.sleep(15 * (t + 1))
    raise SystemExit("not reachable: " + u[:140])
def zips(page): return list(dict.fromkeys(re.findall(r'href="([^"]+\.zip)"', curl(page).decode("utf-8", "replace"))))
import pycountry
def iso(x):
    x = clean(x); fix = {"United States": "US", "South Korea": "KR", "Korea, Republic of": "KR", "Virgin Islands, British": "VG", "British Virgin Islands": "VG", "Taiwan": "TW", "Russia": "RU", "": None}
    if x in fix: return fix[x]
    try: return pycountry.countries.lookup(x).alpha_2
    except LookupError: return None
def nice(s, person=True):
    s = clean(s)
    if person and "," in s: p = [x.strip() for x in s.split(",") if x.strip()]; s = " ".join(p[1:] + p[:1])
    return s.title() if s.isupper() and person else s
W = Writer("usfin-v1", ["entities", "ids", "links"]); no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}
def person(b, key, nm):
    x = person_bid(f"{key}|{' '.join(norm(nm))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": "unresolved_local"}); return x
def link(l):
    W.put("links", l["to"], l)
    if shard(l["from"]) != shard(l["to"]): W.put("links", l["from"], l)
# ---------- Form ADV ----------
def day(s): m = re.match(r"(\d\d?)/(\d\d?)/(\d{4})", s or ""); return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else ""
latest, sched = {}, collections.defaultdict(list); L = zips("/foia-services/frequently-requested-documents/form-adv-data")
print("adviser files", len(L), flush=True); keep = [u for u in L if re.search(r"adv[-_]filing[-_]data", u, re.I) and not re.search(r"part2|20111104", u, re.I)]
import json   # filings since January 2025 are published on the regulator's adviser site, month by month: "public information and may be distributed or copied" (https://adviserinfo.sec.gov)
F25 = "https://reports.adviserinfo.sec.gov/reports/foia/"; META = json.loads(curl(F25 + "reports_metadata.json"))["advFilingData"]; keep += [f"{F25}advFilingData/{y}/{f['fileName']}" for y in sorted(META) if y.isdigit() and y >= "2025" for f in META[y]["files"]]; print("with the months since 2025", len(keep), flush=True)
def members(z, rx): return [n for n in z.namelist() if re.search(rx, n, re.I) and n.lower().endswith(".csv")]
for u in keep:
    try: z = zipfile.ZipFile(curl(u, "/tmp/adv.zip"))
    except zipfile.BadZipFile: st["adviser files not a zip"] += 1; continue
    B = members(z, r"ADV_Base(_A)?_|ADV_Base_A")
    if not B: continue
    new = set()
    for n in B:
        reg = not re.search(r"ERA", os.path.basename(n))
        for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin1")):
            crd, nm, d = clean(r.get("1E1")), clean(r.get("1A")), day(r.get("DateSubmitted"))
            if not crd.isdigit() or not nm or not d or crd in latest and latest[crd][0] > d: continue
            latest[crd] = (d, r["FilingID"], nm, reg, {k: clean(r.get(k)) for k in ("1B1", "1F1-Private", "1F1-Street 1", "1F1-City", "1F1-State", "1F1-Country", "1F1-Postal", "3A", "3C-State", "3C-Country", "1P", "5F2c", "5A")}); new.add(crd)
    fid = {latest[c][1]: c for c in new}
    for c in new: sched.pop(c, None)
    for n in members(z, r"Schedule_A_B"):
        for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin1")):
            c = fid.get(r.get("FilingID"))
            if c: sched[c].append({k: clean(r.get(k)) for k in ("Full Legal Name", "DE/FE/I", "Schedule", "Entity in Which", "Title or Status", "Status Acquired", "Ownership Code", "Control Person", "OwnerID")})
    print(os.path.basename(u), "advisers", len(latest), "with owners", len(sched), flush=True); os.remove("/tmp/adv.zip")
if len(latest) < 30000: raise SystemExit("adviser files broke off")
CRD = {c: company_bid("US-CRD", c) for c in latest}; byname = collections.defaultdict(set)
for c, v in latest.items(): byname[" ".join(norm(v[2]))].add(c)
A = {"A": "5 to 10%", "B": "10 to 25%", "C": "25 to 50%", "D": "50 to 75%", "E": "75 to 100%"}; TITLE = re.compile(r"director|officer|ceo|cfo|coo|cco|president|chair|chief|manager|counsel|secretary|treasurer|principal|partner|trustee", re.I)
for c, (d, f, nm, reg, r) in latest.items():
    b = CRD[c]; cc = iso(r["1F1-Country"]) or "US"; ev = {"src": "us-sec-adv", "seen": DAY, "as_of": d, "url": f"https://adviserinfo.sec.gov/firm/summary/{c}"}; st["advisers"] += 1
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"US-CRD:{c}"], "country": cc, "region": "CRD" if cc == "US" else None, "legal_form": r["3A"] or None, "formed_in": r["3C-State"] or r["3C-Country"] or None, "address": r["1F1-Street 1"] if r["1F1-Private"] != "Y" else None, "city": r["1F1-City"], "state": r["1F1-State"], "postcode": r["1F1-Postal"] if r["1F1-Private"] != "Y" else None,   # a home office is not shown
                                
                                 "trading_name": r["1B1"] if r["1B1"] and r["1B1"].upper() != nm.upper() else None, "status": ("Investment adviser registered with the SEC" if reg else "Adviser exempt from registration, reporting to the SEC") + f", filing of {d}", "website": None, "ev": ev}))
    W.put("ids", b, {"id": f"US-CRD:{c}", "bid": b})
    for o in sched.get(c, ()):
        kind, sch, code = o["DE/FE/I"], o["Schedule"], o["Ownership Code"]; name_ = nice(o["Full Legal Name"], kind == "I")
        if len(name_) < 3 or kind == "I" and len(name_.split()) < 2: continue
        band = A.get(code); m = re.match(r"(\d\d)/(\d{4})", o["Status Acquired"]); since = f"{m.group(2)}-{m.group(1)}" if m else None
        if kind == "I":
            if ENT.search(" ".join(norm(name_))) and re.search(r"\b(TRUST|LLC|LP|INC)\b", " ".join(norm(name_))): st["trusts named as people"] += 1; continue
            x = person(b, f"US-CRD-PERSON:{o['OwnerID']}" if o["OwnerID"].isdigit() else f"US-CRD-LOCAL:{c}", name_)
        else:
            t = o["OwnerID"] if o["OwnerID"] in CRD else next(iter(byname[" ".join(norm(name_))])) if len(byname.get(" ".join(norm(name_)), ())) == 1 else None
            if t == c: continue
            if t: x = CRD[t]
            else: x = company_bid("US-ADV-OWNER", f"{c}|{' '.join(norm(name_))}"); W.put("entities", x, no({"bid": x, "kind": "company", "name": name_, "country": "US" if kind == "DE" else None, "identity": "unresolved", "ev": ev}))
        base = {"from": x, "to": b, "status": "active", "from_date": since, "as_of": d, "basis": "source_states", "conf": 0.9 if kind == "I" else 1.0, "method": "source_filing", "ev": ev}
        if sch == "A":
            if band or o["Control Person"] == "Y" and kind != "I": link(no({**base, "type": "controls", "share_band": band, "control": "Control person" if o["Control Person"] == "Y" else None})); st["owners"] += 1
            if kind == "I" and TITLE.search(o["Title or Status"]): link(no({**base, "type": "officer_of", "role": o["Title or Status"].capitalize()[:90]})); st["officers"] += 1
        elif o["Entity in Which"]:   # Schedule B: an owner of an owner
            v = byname.get(" ".join(norm(o["Entity in Which"])), ()); via = CRD[next(iter(v))] if len(v) == 1 else company_bid("US-ADV-OWNER", f"{c}|{' '.join(norm(o['Entity in Which']))}")
            if via != x: link(no({**base, "to": via, "type": "controls", "share_band": band, "control": "General partner, trustee or managing member" if code == "F" else None})); st["owners of owners"] += 1
print("advisers done", dict(st), flush=True); sched.clear()
# ---------- Form D ----------
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def fday(s):
    m = re.match(r"(\d\d?)-([A-Z]{3})-(\d{4})", (s or "").upper()); return f"{m.group(3)}-{MON[m.group(2)]:02d}-{int(m.group(1)):02d}" if m else (s or "")[:10] if re.match(r"\d{4}-\d\d", s or "") else ""
I, P = {}, {}; L = zips("/data-research/sec-markets-data/form-d-data-sets"); print("private offering files", len(L), flush=True)
for u in L:
    z = zipfile.ZipFile(curl(u, "/tmp/fd.zip")); mem = lambda s: csv.DictReader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.upper().endswith(s))), encoding="utf-8", errors="replace"), delimiter="\t", quoting=csv.QUOTE_NONE)
    sub = {r["ACCESSIONNUMBER"]: fday(r.get("FILING_DATE")) for r in mem("FORMDSUBMISSION.TSV") if (r.get("TESTORLIVE") or "LIVE").strip().upper() == "LIVE"}; iss = {}
    ind = {r["ACCESSIONNUMBER"]: (clean(r.get("INDUSTRYGROUPTYPE")), clean(r.get("TOTALAMOUNTSOLD"))) for r in mem("OFFERING.TSV")}
    for r in mem("ISSUERS.TSV"):
        a = r["ACCESSIONNUMBER"]; cik = (r.get("CIK") or "").lstrip("0"); d = sub.get(a)
        if not d or not cik: continue
        if (r.get("IS_PRIMARYISSUER_FLAG") or "").upper() == "YES": iss[a] = cik
        if cik not in I or I[cik][0] <= d:
            I[cik] = (d, clean(r.get("ENTITYNAME")), clean(r.get("ENTITYTYPE")), clean(r.get("JURISDICTIONOFINC")), clean(r.get("STREET1")), clean(r.get("CITY")), clean(r.get("STATEORCOUNTRY")), clean(r.get("STATEORCOUNTRYDESCRIPTION")), clean(r.get("ZIPCODE")), ind.get(a, ("", ""))[0], (r.get("YEAROFINC_VALUE_ENTERED") or "").strip()[:4])
    for r in mem("RELATEDPERSONS.TSV"):
        a = r["ACCESSIONNUMBER"]; cik, d = iss.get(a), sub.get(a)
        if not cik or not d: continue
        F = [clean(r.get(k)) for k in ("FIRSTNAME", "MIDDLENAME", "LASTNAME")]; F = [x for x in F if x and x.upper() not in ("N/A", "NA", "NONE", "-", ".")]; nm = " ".join(F)
        if len(F) < 2 or len(nm) > 60 or ENT.search(" ".join(norm(nm))): st["related companies left out"] += 1; continue
        k = (cik, " ".join(norm(nm))); rel = {clean(r.get(f"RELATIONSHIP_{i}")) for i in (1, 2, 3)} - {""}; o = P.get(k)
        if not o: P[k] = [d, d, nm, rel]
        else: o[0] = min(o[0], d); o[1] = max(o[1], d); o[3] |= rel
    print(os.path.basename(u), "issuers", len(I), "people", len(P), flush=True)
US = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()); recent = (datetime.date.today() - datetime.timedelta(days=5 * 365)).isoformat()
held = {json.loads(l)["id"][8:] for i in range(NS) for l in gzip.decompress(store.get(f"src/graph/sec-v1/ids/{i:03d}.jl.gz") or gzip.compress(b"")).decode().split("\n") if '"SEC-CIK:' in l}   # listed companies already have their own fuller record
for cik, (d, nm, typ, jur, s1, city, sc, sd, zp, grp, yr) in I.items():
    if not nm or cik in held: st["issuers held already"] += bool(nm); continue
    b = company_bid("SEC-CIK", cik); cc = "US" if sc in US else iso(sd.title()) or iso(sd); ev = {"src": "us-sec-formd", "seen": DAY, "as_of": d, "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=D"}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"SEC-CIK:{cik}"], "country": cc, "region": "CIK" if cc == "US" else None, "legal_form": typ, "formed_in": jur.title() or None, "founded": yr if re.fullmatch(r"(18|19|20)\d\d", yr) else None, "address": s1, "city": city, "state": sc if cc == "US" else None, "postcode": zp, "activity": grp or None,
                                 "status": f"Raised money privately, latest filing {d}", "ev": ev})); W.put("ids", b, {"id": f"SEC-CIK:{cik}", "bid": b}); st["issuers"] += 1
for (cik, k), (a, z, nm, rel) in P.items():
    if cik not in I: continue
    old = z < recent; st["people last named over five years ago, kept as past"] += old
    b = company_bid("SEC-CIK", cik); x = person(b, f"SEC-FORMD-LOCAL:{cik}", nm.title() if nm.isupper() or nm.islower() else nm); role = ", ".join(r for r in ("Director", "Executive Officer", "Promoter") if r in rel) or "Related person"
    link({"from": x, "to": b, "type": "officer_of", "role": role.capitalize(), "status": "historic" if old else "active", "from_date": a[:7], "to_date": z[:7] if old else None, "as_of": z, "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {"src": "us-sec-formd", "seen": DAY, "as_of": z, "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=D"}}); st["people"] += 1
print(dict(st), flush=True); W.close(dict(st))
