"""vehmakers-v1: every maker of vehicles and vehicle parts that has filed with the United States road safety agency, with the person at its head and that person's title: 23,364 makers, 2,782 of them Chinese, whose own register is closed to us.
Source: National Highway Traffic Safety Administration, Product Information Catalog (vPIC), makers' filings under 49 CFR Part 566; US government work, public domain; open interface without a key (https://vpic.nhtsa.dot.gov/api/).
Kept: name, other trading names, town, state, country, what it makes, name and title of the head, day of the filing. Not kept: street, telephone, e-mail, and the person who only sent the form. A filing can be years old: each link carries its date.
One call a maker, four at a time. Prints counts only.   Usage: build_vehmakers.py [test] [how many makers to read, for a trial] [CN]"""
import os, sys, collections, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from foreign import bid as foreign_bid; from firmname import firm; import supply_shape
from concurrent.futures import ThreadPoolExecutor; import pycountry
A = "https://vpic.nhtsa.dot.gov/api/vehicles/"; st = collections.Counter(); by = collections.Counter(); N = next((int(a) for a in ARGS if a.isdigit()), None); ONLY = "CN" in ARGS
C = {"UNITED STATES (USA)": "US", "UNITED KINGDOM (UK)": "GB", "SOUTH KOREA": "KR", "KOREA (SOUTH)": "KR", "TAIWAN": "TW", "TURKEY": "TR", "RUSSIA": "RU", "VIETNAM": "VN", "CZECH REPUBLIC": "CZ", "HONG KONG": "HK", "MACAU": "MO", "IRAN": "IR", "PEOPLES REPUBLIC OF CHINA": "CN"}
def iso2(c):
    c = clean(c).upper()
    if c not in C:
        try: C[c] = pycountry.countries.lookup(c).alpha_2
        except LookupError: C[c] = None
    return C[c]
def get(u):
    for t in range(4):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "60", "-A", UA, u], capture_output=True)
        try: return json.loads(r.stdout)["Results"]
        except (ValueError, KeyError): time.sleep(3 * (t + 1))
    st["calls that failed"] += 1; return None
L, p = [], 1
while True:
    R = get(f"{A}GetAllManufacturers?format=json&page={p}")
    if R is None: raise SystemExit("the list broke off: nothing written")
    if not R: break
    L += [(r["Mfr_ID"], iso2(r["Country"])) for r in R]; p += 1
L = list(dict(L).items()); print("makers listed", len(L), flush=True)
if ONLY: L = [x for x in L if x[1] in ("CN", "HK")]
if N: L = L[::max(1, len(L) // N)][:N]
W = writer("vehmakers-v1"); have = set(); seen = set()
with ThreadPoolExecutor(4) as ex:
    for R in ex.map(lambda x: get(f"{A}GetManufacturerDetails/{x[0]}?format=json"), L):
        if not R: st["no details"] += 1; continue
        r = R[0]; nm = clean(r["Mfr_Name"]); c = iso2(r["Country"] or ""); i = r["Mfr_ID"]
        if not nm or not c: st["no name or country"] += 1; continue
        who = clean(f"{r.get('PrincipalFirstName') or ''} {r.get('PrincipalLastName') or ''}"); role = clean(r.get("PrincipalPosition")); d = re.search(r"\((\d{12,13})", r.get("LastUpdated") or ""); d = time.strftime("%Y-%m-%d", time.gmtime(int(d.group(1)) / 1000)) if d else None
        us = c == "US"; s = clean(r.get("StateProvince")); s = s.upper() if len(s) == 2 else s.title(); b = company_bid("US-NHTSA-MFR", str(i)) if us else foreign_bid(c, None, nm)[0]; ev = {"src": "us-nhtsa-vpic", "as_of": d, "seen": DAY, "url": "https://vpic.nhtsa.dot.gov/mid/"}
        if who and norm(who) == norm(nm) and not firm(nm): st["a private person building in their own name"] += 1; continue
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": clean(r.get("DBAs")) or None, "country": c, "region": s or None, "city": clean(r.get("City")).title() or None, "activity": "Maker of " + (", ".join(sorted({x["Name"].split("(")[0].strip().lower() for x in r.get("VehicleTypes") or []})) or clean(r.get("PrimaryProduct")).lower() or "vehicles or vehicle parts"),
            "nhtsa_maker_no": i, "identity": None if us else "unresolved", "status_as_of": d, "ev": ev})); have.add(b); by[c] += 1; st["makers"] += 1
        if us: W.put("ids", b, {"id": f"US-NHTSA-MFR:{i}", "bid": b, "method": "official_id"})
        if len(who) < 4 or not re.search(r"[A-Za-z]{2}", who) or firm(who) or supply_shape.is_org(who) or re.search(r"\d|N/A|UNKNOWN|SAME AS", who, re.I): st["no usable name of the head"] += 1; continue
        x = person_bid(f"NHTSA-LOCAL:{b}|{' '.join(norm(who))}")
        if (x, b) in seen: continue
        seen.add((x, b)); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"})   # a person is known inside one firm only
        link(W, {"from": x, "to": b, "type": "officer_of", "role": role.title() if role.isupper() or role.islower() else role or "Head of the firm", "as_of": d, "status": "active" if d and d[:4] >= str(int(DAY[:4]) - 3) else "unknown", "basis": "source_states", "conf": 0.6, "method": "unresolved_local", "ev": ev}); st["heads named"] += 1; st["Chinese firms with the head named"] += c == "CN"; st["filed in the last three years"] += bool(d) and d[:4] >= str(int(DAY[:4]) - 3)
print("by country", by.most_common(20), flush=True)
if not TEST and (ONLY or N or st["heads named"] < 12_000): raise SystemExit(f"a trial, or too few: {dict(st)}: nothing written")
W.close(dict(st))
