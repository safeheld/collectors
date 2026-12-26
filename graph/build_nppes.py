"""nppes-v1: US health care organisations (National Provider Identifier register, Centers for Medicare & Medicaid Services, released under the Freedom of Information Act): every organisation that bills for care, the person authorised to act for it,
and its parent organisation where it names one. Organisations only: no individual practitioner is read. Not kept: street, telephone, fax, e-mail, practitioner numbers. Prints counts only.   Usage: build_nppes.py | build_nppes.py test <csv>"""
import collections, csv, io, os, re, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
BASE = "https://download.cms.gov/nppes/"; st = collections.Counter()
if TEST: T = open(ARGS[0], encoding="utf-8")
else:
    f = [x for x in set(re.findall(r"NPPES_Data_Dissemination_[A-Z][a-z]+_20\d\d(?:_V\d)?\.zip", curl(BASE + "NPI_Files.html", 120).decode("utf-8", "replace")))]
    if len(f) != 1: raise SystemExit(f"the monthly file is not clear, nothing written: {f}")
    curl(BASE + f[0], 5000, "/tmp/nppes.zip"); z = zipfile.ZipFile("/tmp/nppes.zip"); T = io.TextIOWrapper(z.open(next(n for n in z.namelist() if re.match(r"npidata_pfile_\d+-\d+\.csv$", os.path.basename(n)))), "utf-8", "replace")
R = csv.reader(T); H = {n: i for i, n in enumerate(next(R))}; g = lambda r, n: clean(r[H[n]])
O, L, S = "Provider Organization Name (Legal Business Name)", "Provider Business Practice Location Address ", "Authorized Official "; need = ["NPI", "Entity Type Code", O, L + "City Name", L + "State Name", S + "Last Name", S + "First Name", S + "Title or Position", "Parent Organization LBN", "NPI Deactivation Date", "Provider Enumeration Date", "Last Update Date"]
if [n for n in need if n not in H]: raise SystemExit(f"columns missing, nothing written: {[n for n in need if n not in H]}")
CC = L + "Country Code (If outside U.S.)"; W = writer("nppes-v1"); P = {}
OWN = re.compile(r"\b(co-?)?owners?\b|\bproprietor\b", re.I); NOT = re.compile(r"\b(assist|agent|represent|spouse|wife|husband|on behalf|for owner|non)\w*", re.I)   # the title the organisation itself gave the person
for r in R:
    st["rows"] += 1
    if g(r, "Entity Type Code") != "2": continue
    n, nm = g(r, "NPI"), g(r, O)
    if len(nm) < 2 or not n.isdigit() or g(r, "NPI Deactivation Date"): st["no name or withdrawn"] += 1; continue
    who = clean(f"{g(r, S + 'First Name')} {g(r, S + 'Last Name')}"); k = " ".join(sorted(norm(who))); same = (" ".join(norm(nm)), g(r, L + "State Name"), k)
    if k and same in P:   # one organisation may hold a number for each place it works from: one record, all its numbers
        b = P[same]; W.put("ids", b, {"id": f"US-NPI:{n}", "bid": b, "method": "same_name+state+official"}); st["further numbers of one organisation"] += 1; continue
    b = company_bid("US-NPI", n); P[same] = b; ev = {"src": "us-nppes", "seen": DAY, "url": f"https://npiregistry.cms.hhs.gov/provider-view/{n}"}; c = g(r, CC) if CC in H else "US"; as_of = iso(g(r, "Last Update Date"))
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"US-NPI:{n}"], "country": c if len(c) == 2 else "US", "region": g(r, L + "State Name"), "city": g(r, L + "City Name").title(), "status": "Active health care provider registration", "activity": "Health care (US provider register)", "parent_named": g(r, "Parent Organization LBN") or None, "ev": ev}))
    W.put("ids", b, {"id": f"US-NPI:{n}", "bid": b, "method": "official_id"}); st["organisations"] += 1; st["naming a parent"] += bool(g(r, "Parent Organization LBN"))
    if len(norm(who)) < 2 or re.search(r"[\d@]", who): st["no official named"] += 1; continue
    x = person_bid(f"US-NPI-LOCAL:{n}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); st["authorised officials"] += 1
    tt = g(r, S + "Title or Position"); own = bool(OWN.search(tt)) and not NOT.search(tt); st["named as owner"] += own
    link(W, {"from": x, "to": b, "type": "controls" if own else "officer_of", "role": ("Stated owner: " if own else "Authorised official: ") + (tt.capitalize() or "not stated"), "as_of": as_of, "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
print(dict(st))
if not TEST and st["organisations"] < 1_000_000: raise SystemExit("too few organisations read: nothing written")
W.close(dict(st))
