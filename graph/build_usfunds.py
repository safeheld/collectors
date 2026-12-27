"""usfunds-v1: private funds of the world (hedge, private equity, property, venture and debt funds in Delaware, the Cayman Islands, Luxembourg, Ireland and elsewhere), who manages each and who stands behind it as general partner, manager, trustee or director,
as their American advisers state them to the Securities and Exchange Commission in Form ADV, Schedule D, section 7.B.(1). Monthly files since January 2025, "public information and may be distributed or copied" (https://adviserinfo.sec.gov).
Only the newest filing of each adviser counts. Kept: fund name, official fund number, country and state, kind, gross value, adviser, partners and directors, master fund. Prints counts only.   Usage: build_usfunds.py [test] [folder with the files]"""
import collections, csv, io, json, os, re, sys, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import pycountry
st = collections.Counter(); F25 = "https://reports.adviserinfo.sec.gov/reports/foia/"
def iso2(x):
    x = clean(x); fix = {"United States": "US", "South Korea": "KR", "Virgin Islands, British": "VG", "British Virgin Islands": "VG", "Taiwan": "TW", "Russia": "RU", "Curacao": "CW", "": None}
    if x in fix: return fix[x]
    try: return pycountry.countries.lookup(x).alpha_2
    except LookupError: return None
def day(s): m = re.match(r"(\d\d?)/(\d\d?)/(\d{4})", s or ""); return f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m else ""
if ARGS: Z = sorted(os.path.join(ARGS[0], f) for f in os.listdir(ARGS[0]) if f.startswith("ADV_Filing_Data") and f.endswith(".zip"))
else:
    META = json.loads(curl(F25 + "reports_metadata.json"))["advFilingData"]; Z = [f"{F25}advFilingData/{y}/{f['fileName']}" for y in sorted(META) if y.isdigit() and y >= "2025" for f in META[y]["files"]]
NEW, FUND, GP = {}, collections.defaultdict(dict), {}
for u in Z:
    z = zipfile.ZipFile(u if ARGS else (curl(u, 1500, "/tmp/adv.zip") and None) or "/tmp/adv.zip"); rows = lambda rx: (r for n in z.namelist() if re.search(rx, n) for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin1"))); fresh = {}
    for r in rows(r"ADV_Base(_A)?_\d"):
        c, d = clean(r.get("1E1")), day(r.get("DateSubmitted"))
        if c.isdigit() and d and (c not in NEW or NEW[c][0] <= d): NEW[c] = (d, r["FilingID"], clean(r.get("1A"))); fresh[c] = r["FilingID"]
    fid = {NEW[c][1]: c for c in fresh}
    for c in fresh: FUND.pop(c, None)
    ref = {}
    for r in rows(r"Schedule_D_7B1_\d"):
        c = fid.get(r["FilingID"])
        if c and clean(r.get("Fund Name")): FUND[c][r["ReferenceID"]] = {k: clean(r.get(k)) for k in ("Fund Name", "Fund ID", "State", "Country", "Fund Type", "Fund Type Other", "Gross Asset Value", "Master Fund", "Feeder Fund", "Master Fund Name", "Master Fund ID")}; FUND[c][r["ReferenceID"]]["gp"] = []
    for r in rows(r"Schedule_D_7B1A3a_\d"):
        c = fid.get(r["FilingID"]); f = FUND[c].get(r["ReferenceID"]) if c else None
        if f is not None and clean(r.get("Name of Partner, etc.")): f["gp"].append(clean(r["Name of Partner, etc."]))
    print(os.path.basename(u), "advisers", len(NEW), "with funds", sum(bool(v) for v in FUND.values()), "funds", sum(map(len, FUND.values())), flush=True)
byname = collections.defaultdict(set)
for c, v in NEW.items(): byname[" ".join(norm(v[2]))].add(c)
import leinames, leibid   # a fund outside America is joined to its global ID when one active company of its country alone carries the full name, legal form included; American funds are joined by name and state in resolve_us.py
LN = leinames.load({(iso2(x["Country"]), x["Fund Name"]) for R in FUND.values() for x in R.values() if iso2(x["Country"]) not in (None, "US")}) if not ARGS else None; of = leibid.load() if not TEST and not ARGS else (lambda v: company_bid("LEI", v))
W = writer("usfunds-v1"); seen = set(); ROLE = re.compile(r"(?i)\s*[-–(,:]+\s*((?:managing |sole |independent |co-?)?(?:general partner|gp|managing member|manager|director|trustee|member|owner trustee|partner|administrative agent|collateral manager|issuer|co-issuer|board member|limited partner)s?)\b\.?\)?.*$"); FORM = re.compile(r"\b(L\.?L\.?C|L\.?P|LLP|INC|LTD|LIMITED|CORP|CORPORATION|TRUST|COMPANY|N\.?A|PLC|S\.?A\.?R\.?L|S\.?A|GMBH|B\.?V|ASSOCIATION|FSB|SCSP|GP|PARTNERS|CAPITAL|MANAGEMENT|ADVISORS|ADVISERS|HOLDINGS|GROUP|FUND|BANK|INVESTMENTS?|VENTURES|EQUITY|ASSOCIATES|GENPAR|SERVICES|INVESTORS|ASSET|HOLDCO|LLLP|DAC|PTE|PTY|KK)\b\.?", re.I)
KIND = {"Private Equity Fund": "Private equity fund", "Hedge Fund": "Hedge fund", "Real Estate Fund": "Property fund", "Venture Capital Fund": "Venture capital fund", "Securitized Asset Fund": "Securitised asset fund", "Liquidity Fund": "Liquidity fund", "Other Private Fund": "Private fund"}
def human(n):
    p = [x.strip() for x in n.split(",") if x.strip()]; n = " ".join(p[1:] + p[:1]) if len(p) in (2, 3) and len(p[0].split()) == 1 else n; return n.title() if n.isupper() or n.islower() else n
for c, R in sorted(FUND.items()):
    d, f, nm = NEW[c]; a = company_bid("US-CRD", c); ev = {"src": "us-sec-adv", "seen": DAY, "as_of": d, "url": f"https://adviserinfo.sec.gov/firm/summary/{c}"}
    if R: st["advisers with funds"] += 1
    for x in R.values():
        i = x["Fund ID"]
        if not re.fullmatch(r"805-\d{6,12}", i): st["no official fund number"] += 1; continue
        b = company_bid("SEC-FUND", i); cc = iso2(x["Country"]) or ("US" if x["State"] else None); v = re.sub(r"\D", "", x["Gross Asset Value"].split(".")[0])
        if b not in seen:
            seen.add(b); st["funds"] += 1; st["funds " + str(cc)] += 1
            W.put("entities", b, no({"bid": b, "kind": "company", "name": x["Fund Name"], "ids": [f"SEC-FUND:{i}"], "country": cc, "region": "SFD" if cc == "US" else None, "formed_in": x["State"] or None, "legal_form": KIND.get(x["Fund Type"], "Private fund"), "status": f"Private fund reported to the US Securities and Exchange Commission, filing of {d}", "status_as_of": d, "size": f"Gross value USD {int(v):,}" if v and int(v) else None, "ev": ev}))
            W.put("ids", b, {"id": f"SEC-FUND:{i}", "bid": b, "method": "official_id"})
            hit = LN.find(cc, x["Fund Name"]) if LN and cc and cc != "US" else None
            if hit: link(W, {"from": b, "to": of(hit[0]), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .92, "method": "country+legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": DAY, "lei": hit[0]}}); st["joined to a global ID"] += 1
        link(W, {"from": a, "to": b, "type": "manages_fund", "role": "Investment adviser", "status": "active", "as_of": d, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["fund and adviser"] += 1
        m = x["Master Fund ID"]
        if re.fullmatch(r"805-\d{6,12}", m or "") and m != i: link(W, {"from": b, "to": company_bid("SEC-FUND", m), "type": "affiliated_with", "role": "Feeder fund of this master fund", "status": "active", "as_of": d, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["feeder and master"] += 1
        for g in dict.fromkeys(x["gp"]):
            q = ROLE.search(g); role = (q[1].strip().capitalize() if q else "General partner, manager, trustee or director"); role = "General partner" if role.lower() == "gp" else role; n = clean(ROLE.sub("", g)).strip(" ,-;")
            if len(n) < 3 or re.fullmatch(r"(?i)n/?a|none|not applicable|see .*", n): st["no name given"] += 1; continue
            if FORM.search(n) or len(n.split()) > 5 or re.search(r"\d", n):
                k = " ".join(norm(n)); t = next(iter(byname[k])) if len(byname.get(k, ())) == 1 else None; y = company_bid("US-CRD", t) if t else company_bid("US-ADV-OWNER", f"{c}|{k}")
                if y == b: continue
                if not t and y not in seen: seen.add(y); W.put("entities", y, {"bid": y, "kind": "company", "name": n, "identity": "unresolved", "ev": ev}); st["general partners and managers"] += 1
                link(W, {"from": y, "to": b, "type": "controls", "role": role, "control": role, "status": "active", "as_of": d, "basis": "source_states", "conf": .95, "method": "source_filing", "ev": ev}); st["fund and general partner"] += 1
            elif len(n.split()) >= 2:
                h = human(n); y = person_bid(f"US-CRD-LOCAL:{c}|{' '.join(norm(h))}")
                if y not in seen: seen.add(y); W.put("entities", y, {"bid": y, "kind": "person", "name": h, "method": "unresolved_local", "ev": ev}); st["people"] += 1
                link(W, {"from": y, "to": b, "type": "officer_of", "role": role, "status": "active", "as_of": d, "basis": "source_states", "conf": .9, "method": "source_filing", "ev": ev}); st["fund and person"] += 1
print({k: v for k, v in st.items() if not k.startswith("funds ")}, collections.Counter({k[6:]: v for k, v in st.items() if k.startswith("funds ")}).most_common(14), flush=True)
if not TEST and st["funds"] < 60_000: raise SystemExit("too few: nothing written")
W.close({k: v for k, v in st.items() if not k.startswith("funds ")})
