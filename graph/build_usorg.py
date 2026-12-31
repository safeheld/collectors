"""usorg-v1-<job>: every organisation in the United States that OpenData.org gives away (86.7m: name, town, state, ZIP code, website and, where known, its LEI, SEC, health care or federal supplier number; Community Data License Agreement
Permissive 2.0: anybody may use, change and pass it on). It is put together from public filings, not a register: a record says that the organisation is known, never that it is open today, and stays `unresolved` until a register confirms it.
Left out: names that read as a private person's, organisations with no American state, second copies. Not kept: street, telephone, social media pages. The file is read from our own storage (src/names/usorg/), where the copy we asked for is put.
Prints counts only.   Usage: build_usorg.py <job> <jobs> | build_usorg.py test <a file with one record a line>"""
import collections, io, json, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; from states import ST
st = collections.Counter(); CODES = set(ST.values()) | {"PR", "GU", "VI", "AS", "MP"}; seen = set()
JOB, JOBS = (int(ARGS[0]), int(ARGS[1])) if len(ARGS) == 2 else (0, 1)
class Parts(io.RawIOBase):   # the pieces of one large file in storage, read as if they were one, with only one piece in memory
    def __init__(self, keys): self.k = keys; self.at = 0; self.i = None; self.buf = b""; self.start = [0]; [self.start.append(self.start[-1] + n) for _, n in keys]
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.at
    def seek(self, o, w=0): self.at = o if w == 0 else self.at + o if w == 1 else self.start[-1] + o; return self.at
    def readinto(self, b):
        if self.at >= self.start[-1]: return 0
        i = next(j for j in range(len(self.k)) if self.start[j] <= self.at < self.start[j + 1])
        if i != self.i: self.buf = store.get(self.k[i][0]); self.i = i; assert len(self.buf) == self.k[i][1], "a piece is not whole"
        o = self.at - self.start[i]; n = min(len(b), len(self.buf) - o); b[:n] = self.buf[o:o + n]; self.at += n; return n
def lines():
    if TEST: yield from open(ARGS[0], encoding="utf-8"); return
    k = sorted(store.ls("src/names/usorg/")); print("pieces", len(k), "bytes", sum(n for _, n in k), flush=True)
    if not k: raise SystemExit("the file is not in storage yet: nothing written")
    z = zipfile.ZipFile(io.BufferedReader(Parts(k), 1 << 22))
    names = sorted(m for m in z.namelist() if re.search(r"\.(jsonl?|ndjson|txt)$", m, re.I)); st["files in the pack"] = len(names)
    for m in names[JOB::JOBS]:   # each machine reads its own share; the same company met by two machines carries the same identity and is one record
        with z.open(m) as f: yield from io.TextIOWrapper(f, "utf-8", "replace")
def flat(r):   # the record's features, whichever way the file nests them
    out = [r]
    for v in r.values():
        if isinstance(v, list): out += [x for x in v if isinstance(x, dict)]
        elif isinstance(v, dict): out.append(v)
    return out
LEX = re.compile(r"\b(SHOP|STORE|SALON|SPA|CAFE|RESTAURANT|GRILL|PIZZA|BAR|FARMS?|RANCH|AUTO|TRUCKING|REPAIR|CLEANING|LANDSCAP\w*|PLUMBING|ELECTRIC\w*|ROOFING|PAINTING|CONSTRUCTION|BUILDERS?|HOMES|REALTY|DESIGNS?|STUDIOS?|PHOTOGRAPHY|DENTAL|MEDICAL|CLINIC|THERAPY|CARE|FITNESS|SCHOOL|ACADEMY|MINISTR\w+|LAW|INSURANCE|"
                 r"FINANCIAL|TAX|CONSULTING|MARKETING|MEDIA|LOGISTICS|TRANSPORT\w*|ENTERPRISES?|WORKS|CREATIONS|PRODUCTIONS|IMPORTS?|EXPORTS?|SUPPLY|TOOLS|PARTS|MARKET|FOODS?|BAKERY|LAUNDRY|MOTORS|TOWING|HAULING|LAWN|TREE|POOLS?|PET|VETERINARY|APARTMENTS|HOTEL|MOTEL|INN|LODGE|TOWN OF|VILLAGE OF|DEPARTMENT|OFFICE)\b")
W = writer(f"usorg-v1-{JOB}" if JOBS > 1 else "usorg-v1"); NOW = os.environ.get("USORG_DAY", "2026-03-05")
for l in lines():
    l = l.strip().rstrip(",")
    if not l.startswith("{"): continue
    st["records"] += 1; F = flat(json.loads(l)); g = lambda k: next((clean(x[k]) for x in F if x.get(k)), "")
    names = [clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG")]; legal = next((clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG") and x.get("NAME_TYPE") == "LEGAL"), "")
    if not names: st["no name"] += 1; continue
    nm = legal or names[0]; w = norm(nm); s = g("ADDR_STATE").upper(); s = s if s in CODES else ST.get(s, ""); z = re.sub(r"\D", "", g("ADDR_POSTAL_CODE"))[:5]; town = g("ADDR_CITY").title(); land = g("ADDR_COUNTRY").upper()
    if land and land not in ("US", "USA", "UNITED STATES") or not s: st["not in the United States, or no state"] += 1; continue
    if len(nm) < 3 or len(nm) > 160 or not w: st["name not usable"] += 1; continue
    if not (firm(nm) or is_org(nm) or LEX.search(" ".join(w))) and (len(w) in (2, 3) or "," in nm) and not re.search(r"\d", nm): st["names that may be a person's"] += 1; continue
    b = company_bid("US-ORG", f"{' '.join(w)}|{s}|{z or town.casefold()}")
    h = int(b[3:19], 16)
    if h in seen: st["second copies"] += 1; continue
    seen.add(h); web = re.sub(r"^https?://(www\.)*|^(www\.)+|[/?#].*$", "", g("WEBSITE_ADDRESS").lower()); web = web if re.match(r"[a-z0-9-]+(\.[a-z0-9-]+)+$", web) else None
    O = {x.get("OTHER_ID_TYPE"): clean(x.get("OTHER_ID_NUMBER")) for x in F if x.get("OTHER_ID_TYPE")}; ids = []
    if re.match(r"[A-Z0-9]{18}\d\d$", g("LEI_NUMBER")): ids.append(("LEI", g("LEI_NUMBER")))
    if re.match(r"\d{10}$", g("NPI_NUMBER")): ids.append(("US-NPI", g("NPI_NUMBER")))
    if re.match(r"[A-Z0-9]{12}$", O.get("SAM_UEI") or ""): ids.append(("US-UEI", O["SAM_UEI"]))
    if re.match(r"\d{1,10}$", O.get("CIK") or ""): ids.append(("SEC-CIK", O["CIK"].lstrip("0")))
    ev = {"src": "opendata-org", "as_of": NOW, "seen": DAY, "url": "https://opendata.org/data/"}; trade = next((x for x in names if norm(x) != w), None)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": trade, "ids": [f"{a}:{i}" for a, i in ids] or None, "country": "US", "region": s, "city": town or None, "postcode": z or None, "website": web, "identity": "unresolved" if not ids else None, "ev": ev})); st["organisations"] += 1; st["with a website"] += bool(web)
    for a, i in ids:
        W.put("ids", b, {"id": f"{a}:{i}", "bid": b, "method": "official_id"}); t = company_bid(a, i); st["with " + a] += 1
        # the free list sometimes writes a parent's number beside its subsidiary (Canadian Solar USA with Canadian Solar Inc.'s): the number alone joins nothing. resolve_usorg.py joins the two where the legal names agree too
        if t != b: link(W, {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.6, "method": "usorg_number_only", "ev": ev})
    if st["organisations"] % 2_000_000 == 0: print(dict(st), flush=True)
if not TEST and st["organisations"] < 32_000_000 // JOBS: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
