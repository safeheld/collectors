"""usfrs-v1: the owner or officer named for American companies in the Environmental Protection Agency's joint register of sites (Facility Registry Service: 4.6 million contact lines from about 90 federal and State registers: water discharge, air, hazardous waste, storage tanks, small water systems, pesticides). Whole national file, renewed every month, a work of the US government: https://www.epa.gov/frs/epa-state-combined-csv-download-files .
Three parts of one zip file are streamed and nothing is saved on disk (1.4 GB in all, 600 MB read): contacts (name, title), organisations (operator, owner, permit holder of the same record), sites (name, town, state).
A person counts only when the title is an owner's or an officer's; environmental staff, managers, consultants and public bodies are left out. The company is the operator or permit holder of the same record, or the site itself when it carries a company form. A shop without a company form is taken only where the title is plainly "owner". A record that leaves two companies possible is dropped. Where the same company name has "owners" in more than three states or more than six of them, it is a brand with local operators: those owners are left out.
Most lines carry no day: they are marked "recorded", not "active". A company carries the same record number as in usown-v1 (name and state). Kept: company, town, state, ZIP code, person, title, day where stated. Not kept: street, telephone, e-mail. Prints counts only.   Usage: build_usfrs.py [test]"""
import collections, csv, io, json, os, re, struct, sys, time, urllib.request, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readkit; from readkit import *
from firmname import firm
st = collections.Counter(); PAGE = "https://www.epa.gov/frs/epa-state-combined-csv-download-files"; FILE = "https://ordsext.epa.gov/FLA/www3/state_files/national_combined.zip"
def ask(r): return urllib.request.urlopen(urllib.request.Request(FILE, headers={"Range": f"bytes={r}", "User-Agent": readkit.UA}), timeout=300)
TAIL = ask("-200000").read()
class Part(io.RawIOBase):   # one file inside the zip, unpacked as it arrives
    def __init__(s, name):
        p = TAIL.find(b"PK\x01\x02"); s.b = b""; s.left = None
        while p >= 0:
            cs, _, nl = struct.unpack("<IIH", TAIL[p+20:p+30])
            if TAIL[p+46:p+46+nl].decode() == name: break
            p = TAIL.find(b"PK\x01\x02", p + 46)
        else: raise SystemExit("part not found, nothing written: " + name)
        off = struct.unpack("<I", TAIL[p+42:p+46])[0]; a, b = struct.unpack("<HH", ask(f"{off}-{off+29}").read()[26:30]); s.at = off + 30 + a + b; s.end = s.at + cs; s.z = zlib.decompressobj(-15); s.r = ask(f"{s.at}-{s.end-1}")
    def readable(s): return True
    def readinto(s, m):
        while not s.b:
            if s.at >= s.end: s.b = s.z.flush(); break
            try: c = s.r.read(1 << 18)
            except Exception: c = b""
            if not c:   # the line dropped: go on from the same place
                st["reconnections"] += 1; time.sleep(5)
                if st["reconnections"] > 20: raise SystemExit("the server keeps dropping the line, nothing written")
                s.r = ask(f"{s.at}-{s.end-1}"); continue
            s.at += len(c); s.b = s.z.decompress(c)
        n = min(len(m), len(s.b)); m[:n] = s.b[:n]; s.b = s.b[n:]; return n
def part(name): return csv.DictReader(io.TextIOWrapper(io.BufferedReader(Part(name), 1 << 20), "latin-1", newline=""))
OFFICE = re.compile(r"\b(PRESIDENT|PRES|OWNER|CO OWNER|CEO|C E O|CHIEF (EXECUTIVE|FINANCIAL|OPERATING) OFFICER|CFO|COO|CHAIRMAN|VICE PRES\w*|VP|V P|SECRETARY|TREASURER|MEMBER|PARTNER|PRINCIPAL|PROPRIETOR|GENERAL MANAGER|GEN MGR|GM|MANAGING \w+|TRUSTEE)\b|^(EXECUTIVE |MANAGING )?DIRECTOR$")
NOT = re.compile(r"\b(ENVIRONMENTAL|ENVIRONMENT|EHS|EH S|HSE|SAFETY|CONSULTANT|ENGINEER\w*|COMPLIANCE|ASSISTANT|ASST|HAZ\w*|WASTE|TECHNICIAN|SPECIALIST|COORDINATOR|SCIENTIST|FACILITIES|MAINTENANCE|PUBLIC WORKS|REGULATORY|QUALITY|LAB\w*|TO THE|STORE|SCHOOL|COUNCIL|BOARD|LAND|PROPERTY|HOME ?OWNER|FORMER|PREVIOUS|PAST|CITY|TOWN|COUNTY|VILLAGE|HOA|UTILITY|WATER|REPRESENTATIVE|REP|AGENT|TENANT)\b"); OWN = re.compile(r"\b(OWNER|MEMBER|PARTNER|PROPRIETOR|PRINCIPAL)\b")
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|P C|PC|P A|COMPANY|CO|ASSOCIATES|PARTNERS|PARTNERSHIP|HOLDINGS|HOSPITAL|BANK)$|\b(LLC|INC|CORP|LTD)\b"); STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
PUBLIC = re.compile(r"\b(CITY|TOWN|TOWNSHIP|TWP|VILLAGE|BOROUGH|COUNTY|STATE|DEPT|DEPARTMENT|DISTRICT|SCHOOLS?|AUTHORITY|COMMISSION|FEDERAL|US|U S|USDA|ARMY|NAVY|AIR FORCE|MUNICIPAL\w*|UNIVERSITY|UTILITY|HOMEOWNERS?|HOA|PROPERTY OWNERS|SAME AS|UNKNOWN|OWNERNAME|VARIOUS)\b")
MON = {m: f"{i:02d}" for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
def day(s):   # 26-FEB-01 -> 2001-02-26
    m = re.fullmatch(r"(\d\d)-([A-Z]{3})-(\d\d)", clean(s).upper())
    if not m or m[2] not in MON: return None
    y = int(m[3]); y += 2000 if y <= int(DAY[2:4]) else 1900; d = f"{y}-{MON[m[2]]}-{m[1]}"; return d if "1970" < d <= DAY else None
def human(w):   # "SMITH, JOHN A" or "JOHN A SMITH" -> John A Smith; anything else -> None
    w = clean(w).strip(" ,.")
    if re.search(r"\d|&|/|@|\bAND\b", w) or is_org(w) or firm(w): return None
    n = norm(w); return person_name(w) if 2 <= len(n) <= 4 and len(max(n, key=len)) >= 3 and len(n[0]) + len(n[-1]) > 3 else None
CUT = re.compile(r"(?i)^(.{3,}?\b(?:LLC|L\.L\.C\.?|LLP|INC|INCORPORATED|CORP|CORPORATION|LTD|PLLC|P\.C|PC)\b\.?)(?=\s*(?:-|#|\(|/|:|,|@)|\s+(?:NO\.?|STORE|PLANT|SITE|FACILITY|DBA|D/B/A)\b).*$")   # "ACME INC - NORTH PLANT" -> "ACME INC"
C = {}   # record -> the persons with an owner's or officer's title; and the sites they belong to
for r in part("NATIONAL_CONTACT_FILE.CSV"):
    st["contact lines"] += 1; t = " ".join(norm(r["TITLE"]))
    if not t or not OFFICE.search(t) or NOT.search(t): continue
    st["lines with an owner's or officer's title"] += 1; w = human(r["FULL_NAME"])
    if not w: st["title but no person's name"] += 1; continue
    C.setdefault((r["PGM_SYS_ACRNM"], r["PGM_SYS_ID"]), {}).setdefault(" ".join(sorted(norm(w))), (w, clean(r["TITLE"]).strip(" .,"), r["AFFILIATION_TYPE"], day(r["START_DATE"]), day(r["END_DATE"]), r["REGISTRY_ID"]))
print("records with an owner or officer", len(C), flush=True); O = {}; RUN = ("OPERATOR", "PERMITTEE", "PERMITEE", "OWNER/OPERATOR", "RESPONSIBLE ENTITY", "RESPONSIBLE PARTY", "LEGALLY RESPONSIBLE ENTITY", "APPLICANT", "LICENSEE", "COMPANY", "OWNER")
for r in part("NATIONAL_ORGANIZATION_FILE.CSV"):
    st["organisation lines"] += 1; k = (r["PGM_SYS_ACRNM"], r["PGM_SYS_ID"])
    if k not in C or r["AFFILIATION_TYPE"] not in RUN or clean(r["END_DATE"]) or r["ORG_TYPE"] not in ("PRIVATE", "OTHER", "UNKNOWN", ""): continue
    nm = CUT.sub(r"\1", clean(r["ORG_NAME"])).strip(" ,."); w = " ".join(norm(nm))
    if len(norm(nm)) > 1 and FORM.search(w) and not PUBLIC.search(w): O.setdefault(k, {}).setdefault(r["AFFILIATION_TYPE"], {})[w] = nm
print("records with a company", len(O), flush=True); NEED = {v[5] for p in C.values() for v in p.values()}; F = {}
for r in part("NATIONAL_FACILITY_FILE.CSV"):
    st["sites"] += 1
    if r["REGISTRY_ID"] in NEED: F[r["REGISTRY_ID"]] = (clean(r["PRIMARY_NAME"]).strip(" ,."), clean(r["CITY_NAME"]).title(), clean(r["STATE_CODE"]).upper(), re.sub(r"\D", "", r.get("POSTAL_CODE") or "")[:5])
NOSHOP = re.compile(r"^\d|\b(LOTS?|RESIDENCE|PROPERTY|SUBDIVISION|ESTATES?|HOUSE|HOME|APARTMENTS?|PARCEL|SPILL|WELL|FORMER|VACANT|ABANDONED|UNNAMED|UNKNOWN|ROAD|RD|STREET|ST|AVE|AVENUE|HWY|HIGHWAY|PIT|PHASE)\b"); SELF = re.compile(r"^(CO )?(OWNER|PROPRIETOR|SOLE PROPRIETOR)S?( (OPERATOR|MANAGER|PRESIDENT|PRES))?$|^(PRESIDENT|PRES|MANAGER|OPERATOR) (AND )?OWNER$")
def role_of(t): t = clean(t); return t if len(t.split()) <= 3 and "," not in t else OFFICE.search(" ".join(norm(t)))[0]   # a long title may carry a name: only the office is kept
CO, SH = {}, {}
for k, ps in C.items():
    for w, (who, title, aff, a, z, reg) in ps.items():
        f = F.get(reg)
        if not f or f[2] not in STATES: st["site outside the states or not found"] += 1; continue
        f = (CUT.sub(r"\1", f[0]).strip(" ,"), *f[1:]); title = role_of(title); o = O.get(k, {}); same = o.get(aff) or {}; every = {x: n for v in o.values() for x, n in v.items()}; run = next((o[a_] for a_ in RUN if o.get(a_)), {}); fw = " ".join(norm(f[0]))
        pick = same if len(same) == 1 else every if len(every) == 1 else run if len(run) == 1 and len(every) <= 3 else {fw: f[0]} if not every and k[0] != "NPDES" and FORM.search(fw) and not PUBLIC.search(fw) and len(norm(f[0])) > 1 else {}
        if not pick:
            if not every and k[0] != "NPDES" and not z and SELF.search(" ".join(norm(title))) and len(f[0]) > 4 and not PUBLIC.search(fw) and not NOSHOP.search(fw) and set(fw.split()) - set(norm(who)): i = f"US-EPA-SITE:{k[1]}" if k[0] == "RCRAINFO" else f"US-EPA-FRS:{reg}"; SH.setdefault(i, (f, {}))[1][w] = (who, title, a)
            else: st["no company, or more than one possible"] += 1
            continue
        (cw, nm), = pick.items()
        if set(norm(who)) >= set(cw.split()): continue
        c = CO.setdefault((cw, f[2]), {"n": nm, "seen": collections.Counter(), "p": {}, "reg": set()}); c["seen"][(f[1], f[3])] += 1; c["reg"].add(k[0]); q = c["p"].setdefault(w, [who, title, a, z]); q[2] = max(filter(None, (q[2], a)), default=None); own = bool(OWN.search(" ".join(norm(title))))
        if own and not OWN.search(" ".join(norm(q[1]))): q[1] = title
isown = lambda q: bool(OWN.search(" ".join(norm(q[1])))); SP = collections.defaultdict(lambda: [set(), set()])
for (cw, s), c in CO.items():
    for w, q in c["p"].items():
        if isown(q): SP[cw][0].add(s); SP[cw][1].add(w)
BRAND = {cw for cw, (a, b) in SP.items() if len(a) > 3 or len(b) > 6}; st["names with too many owners to be one company"] = len(BRAND); W = writer("usfrs-v1"); ev = lambda d: no({"src": "us-epa-frs", "as_of": d, "seen": DAY, "url": PAGE}); OLD = f"{int(DAY[:4]) - 8}"
for (cw, s), c in CO.items():
    P = {w: q for w, q in c["p"].items() if not (cw in BRAND and isown(q))}
    if not P: continue
    b = company_bid("US-LOCAL-RECORD", f"{cw}|{s}"); town, zc = c["seen"].most_common(1)[0][0]; W.put("entities", b, no({"bid": b, "kind": "company", "name": c["n"], "country": "US", "region": s, "city": town, "postcode": zc if len(zc) == 5 else None, "activity": "Runs a site registered with the Environmental Protection Agency", "ev": ev(None)})); st["companies"] += 1; st["companies with an owner named"] += any(isown(q) for q in P.values()); st["companies whose names come from the hazardous waste register alone"] += c["reg"] == {"RCRAINFO"}
    for w, (who, title, a, z) in sorted(P.items(), key=lambda x: (x[1][3] is not None, not isown(x[1]), x[1][2] or ""))[:12]:
        x = person_bid(f"US-LOCAL-RECORD:{cw}|{s}|{w}"); o = isown((0, title)); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "method": "unresolved_local"}); ro = title.capitalize()[:60] + (" (share not stated)" if o else "")
        link(W, {"from": x, "to": b, "type": "controls" if o else "officer_of", "role": ro, "from_date": a, "to_date": z, "status": "ended" if z else "active" if a and a >= OLD else "recorded", "basis": "source_states", "conf": 0.5 if o else 0.45, "method": "unresolved_local", "ev": ev(a)}); st["owner links" if o else "officer links"] += 1; st["links with a day stated"] += bool(a or z)
for i, (f, P) in SH.items():
    if len(P) > 4: st["shops with too many owners"] += 1; continue
    s_, v = i.split(":", 1); b = company_bid(s_, v); W.put("entities", b, no({"bid": b, "kind": "company", "one_person": len(P) == 1 or None, "name": f[0], "ids": [i], "country": "US", "region": f[2], "city": f[1], "postcode": f[3] if len(f[3]) == 5 else None, "activity": "Runs a site registered with the Environmental Protection Agency", "ev": ev(None)})); W.put("ids", b, {"id": i, "bid": b, "method": "official_id"}); st["shops with their owner"] += 1
    for w, (who, title, a) in P.items(): x = person_bid(f"{i}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "method": "unresolved_local"}); link(W, {"from": x, "to": b, "type": "controls", "role": title.capitalize()[:60] + " (share not stated)", "from_date": a, "status": "active" if a and a >= OLD else "recorded", "basis": "source_states", "conf": 0.55, "method": "unresolved_local", "ev": ev(a)})
if not TEST and st["companies"] < 60_000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
