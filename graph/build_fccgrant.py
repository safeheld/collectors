"""fccgrant-v1: every firm that holds a code to put radio equipment on the American market (phones, toys, chargers, drones, routers): 50,153 firms, about 12,600 in China and 2,300 in Hong Kong. The code is the first part of the FCC ID printed on each product, so it ties a product to its maker.
Source: Federal Communications Commission, open data, "EAS Equipment Authorization Grantee Registrations" (https://opendata.fcc.gov/d/3b3k-34jp). US government work, public domain. THE FILE ENDS IN MARCH 2021: the live system refuses programs, so newer firms are missing; each record carries its day of registration.
Kept: name, code, town, state, country, day. Not kept: the contact person (the file gives no role), streets. A private person's name standing as the grantee is left out. Prints counts only.
Usage: build_fccgrant.py [test] [rows to read, for a trial]"""
from tradekit import *
import pycountry
N = next((int(a) for a in ARGS if a.isdigit()), None); st = collections.Counter(); by = collections.Counter(); PAGE = "https://opendata.fcc.gov/d/3b3k-34jp"; W = writer("fccgrant-v1"); seen = {}
C = {"USA": "US", "UNITED STATES": "US", "SOUTH KOREA": "KR", "KOREA, REPUBLIC OF": "KR", "KOREA": "KR", "TAIWAN": "TW", "ENGLAND": "GB", "SCOTLAND": "GB", "WALES": "GB", "NORTHERN IRELAND": "GB", "UNITED KINGDOM": "GB", "RUSSIA": "RU", "TURKEY": "TR", "VIETNAM": "VN", "CZECH REPUBLIC": "CZ", "MACAU": "MO", "IRAN": "IR", "HONG KONG": "HK", "CHINA": "CN", "THE NETHERLANDS": "NL", "BRITISH VIRGIN ISLANDS": "VG", "MACEDONIA": "MK"}
def iso2(c):
    c = clean(c).upper()
    if c not in C:
        try: C[c] = pycountry.countries.lookup(c).alpha_2
        except LookupError: C[c] = None
    return C[c]
WORK = re.compile(r"\b(WIRELESS|RADIO|ELECTRON\w*|COMMUNICATIONS?|TELECOM\w*|TECH\w*|LABS?|NETWORKS?|MICRO\w*|SEMICONDUCTORS?|DEVICES?|INSTRUMENTS?|SENSORS?|TOYS?|AUDIO|MEDICAL|AUTOMOTIVE|SECURITY|CONTROLS?|POWER|LIGHTING|ENERGY|ROBOT\w*|AEROSPACE|AVIONICS|DESIGN|PRODUCTS?|INNOVATIONS?|ENGINEERING|MANUFACTUR\w*|FACTORY|SMART\w*|DIGITAL|GAMES?|MOBILE|PHONES?|SYSTEMS?|DEFEN[CS]E|ARMY|NAVY|AIR FORCE)\b")
for r in socrata("opendata.fcc.gov", "3b3k-34jp", limit=N):
    st["grantees read"] += 1; nm, c, code = tidy(r["grantee_name"]), iso2(r["country"]), clean(r["grantee_code"]).upper()
    if not usable(nm) or not c or not code: st["no usable name, country or code"] += 1; continue
    w = norm(nm)
    if not (firm(nm) or supply_shape.is_org(nm) or WORK.search(" ".join(w)) or len(w) == 1 or re.search(r"\d|&", nm)): st["may be a private person's name, left out"] += 1; continue
    b = place(c, nm); us = c == "US"; town, state = clean(r["city"]), clean(r["state"]); no_ = lambda x: None if x.upper() in ("N/A", "NA", "NONE", "-") else x or None
    q = seen.setdefault(b, {"bid": b, "kind": "company", "name": nm, "country": c, "region": no_(state), "city": None if re.fullmatch(r"(NIL|N/?A|NONE|\W*)", town, re.I) else town.title() if town.isupper() else town, "fcc_grantee_codes": [], "activity": "Puts radio equipment on the market in the United States", "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": {"src": "us-fcc-grantees", "as_of": "2021-03-22", "seen": DAY, "url": PAGE}})
    if not q["fcc_grantee_codes"]: st["firms"] += 1; by[c] += 1
    q["fcc_grantee_codes"].append(code); d = (r["date_received"] or "")[:10]; st["codes"] += 1
    W.put("ids", b, {"id": f"US-FCC-GRANTEE:{code}", "bid": b, "method": "official_id"})
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "equipment_grantee", "reference": code, "country_of_sale": "US", "from_date": d or None, "note": "Registered to seek approval for radio equipment in the United States.", "basis": "source_states", "conf": 0.95, "method": "official_id", "ev": q["ev"]}))
for b, q in seen.items(): W.put("entities", b, no(q))
print("by country", by.most_common(14), "| countries not recognised", sum(v is None for v in C.values()), flush=True)
if not TEST and (N or st["firms"] < 35_000): raise SystemExit(f"a trial, or too few: {dict(st)}: nothing written")
W.close(dict(st))
