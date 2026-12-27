"""udyam-v1: India's small and medium businesses as they registered with the Ministry of Micro, Small and Medium Enterprises (Udyam). Source: "List of MSME Registered Units under UDYAM", AIKosh / Open Government Data Platform India, Open Government Licence India (free for any use with the source named).
The file is downloaded by a person who has an account; its one-time address comes in the secret UDYAM_URL (or a file's path as argument). Kept: business name, state, district, post code, day of registration, first line of trade. Not kept: the street address (many are homes).
A tailor or a driver registered under his own name is marked as a one-person business. The list gives no registration number, so a record is the name, the post code and the day together, and stays `unresolved`.
Prints counts only.   Usage: build_udyam.py [test] [file]"""
import collections, csv, gzip, hashlib, io, json, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import readkit
from firmname import firm
F = ARGS[0] if ARGS else "/tmp/udyam.bin"; st = collections.Counter(); PIECES = [] if ARGS else sorted(k for k, _ in store.ls("src/reg/udyam/") if k.endswith(".jl.gz"))   # read piece by piece from the government's own interface (registers/udyam.py)
if PIECES:
    N = json.loads(store.get("src/reg/udyam/states.json")); want = sum(-(-n // 10000) for n in N["states"].values()); print("pieces", len(PIECES), "of", want, "list of", N["as_of"], flush=True)
    if len(PIECES) < 0.98 * want and not TEST: raise SystemExit("the list has not come whole yet: nothing written")
elif not ARGS:
    u = os.environ.get("UDYAM_URL") or ""
    if not u.startswith("https://"): raise SystemExit("no address in the secret UDYAM_URL")
    r = subprocess.run(["curl", "-sSL", "--fail", "--retry", "3", "--max-time", "14000", "-A", readkit.UA, "-o", F, "-K", "-"], input=f'url = "{u}"'.encode(), capture_output=True)   # the address never stands in the log
    if r.returncode: raise SystemExit(f"the file does not open ({r.returncode})")
if not PIECES: print("megabytes", os.path.getsize(F) >> 20, flush=True)
def streams():   # a plain table, a packed one, or many in one archive
    h = open(F, "rb").read(4)
    if h[:2] == b"PK":
        z = zipfile.ZipFile(F)
        for n in z.namelist():
            if n.lower().endswith((".csv", ".txt", ".json")): yield n.lower(), z.open(n)
            elif n.lower().endswith(".gz"): yield n.lower()[:-3], gzip.open(z.open(n))
            elif not n.endswith("/"): st["files of another kind, not read"] += 1
    elif h[:2] == b"\x1f\x8b": yield F.lower().removesuffix(".gz"), gzip.open(F)
    else: yield ("x.json" if h[:1] in (b"[", b"{") else F.lower()), open(F, "rb")
def rows():
    from concurrent.futures import ThreadPoolExecutor
    if PIECES:
        L = PIECES[::200] if TEST else PIECES
        with ThreadPoolExecutor(4) as ex:
            for i in range(0, len(L), 16):
                for d in ex.map(store.get, L[i:i + 16]):
                    for l in gzip.decompress(d).decode().split("\n"):
                        if l: yield dict(zip(("enterprisename", "state", "district", "pincode", "registrationdate", "activities"), json.loads(l)))
        return
    for n, b in streams():
        t = io.TextIOWrapper(b, "utf-8-sig", errors="replace", newline="")
        if n.endswith(".json"):
            c = t.read(1)
            if c == "[": yield from json.loads("[" + t.read())
            else:
                for l in io.StringIO(c + t.read()): yield from ([json.loads(l)] if l.strip() else [])
        else: yield from csv.DictReader(t)
WANT = {"name": ("enterprisename", "nameofenterprise", "unitname", "enterprise"), "pin": ("pincode", "pin"), "state": ("state", "statename"), "district": ("district", "districtname"), "day": ("registrationdate", "dateofregistration", "udyamregistrationdate"), "act": ("activities", "activity", "nic", "majoractivity"), "org": ("organisationtype", "typeoforganisation", "organizationtype")}
def columns(r):
    k = {re.sub(r"[^a-z]", "", str(c).lower()): c for c in r}; m = {w: next((k[x] for x in n if x in k), None) for w, n in WANT.items()}
    if not m["name"]: raise SystemExit(f"the columns are not the expected ones, nothing written: {list(r)}")
    print("columns", list(r), "read as", m, flush=True); return m
TRADE = re.compile(r"ENTERPRI|TRADER|TRADING|STORE|SHOP|WORK|INDUSTR|SERVICE|AGENC|MART|ELECTR|ENGINEER|CONSTRUCT|CONTRACT|TAILOR|TEXTILE|SAREE|GARMENT|FASHION|BOUTIQUE|BEAUTY|PARLOU?R|SALOON|SALON|DAIRY|DIARY|FARM|FOOD|BAK|SWEET|HOTEL|RESTAUR|DHABA|TEA|CAFE|CATER|KIRANA|GENERAL|PROVISION|MEDICAL|PHARMA|CLINIC|HOSPITAL|"
                   r"LAB|DIAGNOS|SCHOOL|ACADEM|COACHING|CLASSES|INSTITUTE|TUTOR|COMPUT|MOBILE|TELECOM|INFOTECH|TECH|SOFT|DIGITAL|CYBER|PHOTO|STUDIO|PRINT|PRESS|MEDIA|TRANSPORT|TRAVEL|TOUR|CAB|TAXI|LOGISTIC|AUTO|MOTOR|GARAGE|TYRE|STEEL|IRON|METAL|FURNITURE|WOOD|TIMBER|PLY|GLASS|PAINT|HARDWARE|SANITARY|TILE|MARBLE|"
                   r"STONE|BRICK|CEMENT|CRAFT|HANDLOOM|HANDICRAFT|WEAV|EMBROID|JEWEL|GOLD|SILVER|GEM|OPTIC|BOOK|STATION|GIFT|TOY|SPORT|GYM|FITNESS|YOGA|EVENT|DECOR|TENT|LIGHT|SOUND|MUSIC|FLOW|NURSERY|AGRO|AGRI|SEED|FERTI|POULTRY|FISH|MEAT|CHICKEN|FRUIT|VEG|OIL|MILL|FLOUR|RICE|DAL|SPICE|MASALA|PICKLE|PAPAD|WATER|ICE|"
                   r"CREAM|GAS|SOLAR|ENERGY|POWER|SECURITY|CONSULT|ADVIS|ASSOCIAT|SOLUTION|VENTURE|CREATION|COLLECTION|PRODUCT|CORNER|CENT(ER|RE)|POINT|HOUSE|WORLD|ZONE|PLAZA|BAZA?AR|EMPORIUM|PALACE|HUB|SONS|BROTHERS|BROS|SISTERS|GROUP|TRUST|SAMITI|SOCIETY|SANGH|MANDAL|FOUNDATION|CO[- ]?OP|PVT|LTD|LIMITED|LLP|"
                   r"PRIVATE|COMPANY|\bCO\b|CORP|FIRM|UDYOG|KENDRA|BHANDAR|BHAVAN|VASTRALAYA|ALAYA|NIWAS|\bM/?S\b|&|\d|'S\b", re.I)
RELIG = re.compile(r"^(SHREE|SHRI|SRI|SREE|JAI|JAY|MAA|OM|NEW|THE|ROYAL|STAR|BHARAT|INDIA|INDIAN|NATIONAL|MODERN|SUPER|CITY)\b", re.I)
def person(nm):   # two to four plain words with no word of trade in them are taken to be somebody's own name
    w = norm(nm); return 1 <= len(w) <= 4 and all(x.isalpha() for x in w) and not TRADE.search(nm) and not (RELIG.match(nm) and len(w) > 1) and not firm(nm)
def day(s):
    m = re.match(r"(\d\d)[/-](\d\d)[/-](\d{4})", s or ""); return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else iso(s)
def trade(x):
    m = re.search(r'"?Description"?\s*[:=]\s*"([^"]{4,160})', str(x or ""), re.I) or re.match(r"\s*([A-Za-z][^|;\[\]{}]{3,140})", str(x or "")); return clean(m.group(1)) if m else None
W = writer("udyam-v1"); seen = set(); M = None
for r in rows():
    M = M or columns(r); st["rows"] += 1; nm = clean(r.get(M["name"])).strip(" .,-*\"'")
    if len(nm) < 3 or not re.search(r"[^\W\d_]{2}", nm): st["no name"] += 1; continue
    own = person(nm); st["trades under the owner's own name"] += own   # a registered business all the same: kept with its name, town, trade and day, without the post code
    pin = re.sub(r"\D", "", str(r.get(M["pin"]) or ""))[:6]; d = day(clean(r.get(M["day"]))) if M["day"] else None; k = " ".join(norm(nm)) + f"|{pin}|{d}"; h = int.from_bytes(hashlib.blake2b(k.encode(), digest_size=8).digest(), "big")
    if h in seen: st["twice"] += 1; continue
    seen.add(h); b = company_bid("IN-UDYAM", k)
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True if own else None, "name": nm.title() if nm.isupper() or nm.islower() else nm, "country": "IN", "identity": "unresolved", "legal_form": clean(r.get(M["org"])) or None if M["org"] else None, "status": "Registered as a small or medium business", "founded": None, "registered_since": d, "region": clean(r.get(M["state"])).title() or None if M["state"] else None,
        "city": clean(r.get(M["district"])).title() or None if M["district"] else None, "postcode": pin if len(pin) == 6 and not own else None, "activity": trade(r.get(M["act"])) if M["act"] else None, "ev": {"src": "in-msme-udyam", "seen": N["as_of"] if PIECES else DAY, "as_of": d, "url": "https://data.gov.in/resource/list-msme-registered-units-under-udyam"}})); st["businesses"] += 1
    if st["rows"] % 5_000_000 == 0: print(dict(st), flush=True)
if not TEST and st["businesses"] < 1_000_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
