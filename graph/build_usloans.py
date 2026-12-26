"""usloans-v1: more US companies known from federal loan records, as dated history: the Small Business Administration's guaranteed loans since 1991 (programmes 7(a) and 504, renewed every quarter), its disaster loans and grants
of 2020 (EIDL) and the restaurant fund of 2021. US government work, public domain. Each record says that the company existed and where it stood on the day, never that it is open today.
Kept: name, trading name, town, state, ZIP code, kind of company, line of business, first and last day seen. Not kept: street, sums, race, sex, service. Left out: anybody without a company form in the name or in the file (people
borrowing in their own name), and every company already known from the loan programme of 2020 and 2021 (usppp-v1). Prints counts only.   Usage: build_usloans.py [test]"""
import collections, csv, gzip, io, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from supply_shape import *; from readkit import *
from concurrent.futures import ThreadPoolExecutor
U = "https://data.sba.gov/sites/default/files/"; st = collections.Counter(); F = {}
FOIA = ["FOIA_504_FY1991_FY2009", "FOIA_504_FY2010_Present", "FOIA_7a_FY1991_FY1999", "FOIA_7a_FY2000_FY2009", "FOIA_7a_FY2010_FY2019", "FOIA_7a_FY2020_Present"]
LOANS, GRANTS, RRF = U + "distribution/SBA-ODA-2022-08-002/april-2021-delivery-of-eidl-data-through-november-2020.zip", U + "distribution/SBA-ODA-2022-08-001/12-01-20-eidl-advance-data.zip", U + "distribution/SBA-OCA-2022-09-001/rrf_foia.csv"
CO = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|PC|P C|PA|P A|COMPANY|CO)$"); KIND = {"CORPORATION": "Corporation", "PARTNERSHIP": "Partnership"}
def key(nm, s, z): return hash((" ".join(norm(nm)), s, z))
def add(nm, trade, town, s, z, day, kind=None, no_=None, naics=None):
    nm = clean(nm).strip(' ,"'); s = clean(s).upper()[:2]; z = re.sub(r"\D", "", z or "")[:5].zfill(5)
    if len(nm) < 4 or not re.match(r"[A-Z]{2}$", s) or z == "00000" or not day: st["no name, state, ZIP code or day"] += 1; return
    w = " ".join(norm(nm)); formed = bool(CO.search(w)) and len(w.split()) > 1
    if not formed and (kind not in KIND.values() or not re.search(r"[A-Za-z]{2}", nm)): st["a person in his own name, or no company form"] += 1; return
    k = key(nm, s, z)
    if k in HELD: st["already known from the programme of 2020 and 2021"] += 1; return
    x = F.get(k)
    if x is None: F[k] = [nm, clean(trade) if trade and norm(trade) != norm(nm) else None, clean(town).title(), s, z, day, day, kind, no_, naics]
    else:
        st["seen again"] += 1; x[5] = min(x[5], day); x[6] = max(x[6], day)
        for i, v in ((1, clean(trade) if trade and norm(trade) != norm(nm) else None), (7, kind), (8, no_), (9, naics)): x[i] = x[i] or v
HELD = set()
def held(i):
    d = store.get(f"src/graph/usppp-v1/entities/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if l: e = json.loads(l); out.append(key(e["name"], e["region"], e["postcode"]))
    return out
if not TEST:
    for a in ThreadPoolExecutor(8).map(held, range(NS)): HELD.update(a)
    if len(HELD) < 4_000_000: raise SystemExit(f"only {len(HELD)} companies of usppp-v1 found: nothing written")
    print("known already", len(HELD), flush=True)
def stream(url, most=None):
    p = subprocess.Popen(["curl", "-sS", "--fail", "--compressed", "--retry", "5", "-A", UA, *(["-r", f"0-{most}"] if most else []), url], stdout=subprocess.PIPE); n = 0
    for r in csv.DictReader(io.TextIOWrapper(p.stdout, encoding="utf-8", errors="replace", newline="")): n += 1; yield r
    if p.wait() and not most or n < 100: raise SystemExit(f"a file stopped part way after {n} rows: nothing written")
page = curl("https://data.sba.gov/data.json").decode()   # the newest quarter's files, by the names the agency gives them
for f in FOIA:
    u = max(re.findall(rf'https:[^"\s]*{f}_asof_\d+\.csv', page.replace("\\/", "/")), default=None)
    if not u: raise SystemExit("no file named " + f)
    for r in stream(u, 3_000_000 if TEST else None):
        st["guaranteed loans"] += 1
        add(r["BorrName"], r.get("FranchiseName"), r["BorrCity"], r["BorrState"], r["BorrZip"], iso(r["ApprovalDate"]), KIND.get(clean(r["BusinessType"]).upper()), None, clean(r["NaicsCode"])[:6])
    print(f, dict(st), len(F), flush=True)
def acts(lines, tag):   # disaster loans and grants, in the form federal awards are published in
    for r in csv.DictReader(lines):
        st[tag] += 1; q = r.get("AWARDEEORRECIPIENTLEGALENTITYNAME") or r.get("AWARDEEORRECIPIENTLEGALENTITYNAMEANDDOINGBUSINESSAS") or ""; n, _, t = re.sub(r"\s+", " ", q).partition(" DBA "); d = r.get("ACTIONDATE") or ""
        if (r.get("BUSINESSTYPES") or "")[:1] == "P" and not CO.search(" ".join(norm(n))): st["a person in his own name, or no company form"] += 1; continue
        add(n, t, r.get("LEGALENTITYCITYNAME"), r.get("LEGALENTITYSTATECD"), r.get("LEGALENTITYZIP5"), f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.match(r"20\d{6}$", d) else None, None, clean(r.get("FAIN")).split(":")[-1] if tag.endswith("loans") else None)
def zipped(url):
    f = "/tmp/sba.zip"; curl(url, 3600, to=f); return zipfile.ZipFile(f)
if not TEST or "zip" in ARGS:
    z = zipped(LOANS)
    for n in z.namelist():
        if n.lower().endswith(".csv"): acts(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace", newline=""), "disaster loans"); print(n, len(F), flush=True)
    z = zipped(GRANTS)
    for n in z.namelist():
        if not n.lower().endswith(".zip"): continue
        y = zipfile.ZipFile(io.BytesIO(z.read(n)))
        for m in y.namelist():
            if m.lower().endswith(".csv"): acts(io.TextIOWrapper(y.open(m), encoding="utf-8", errors="replace", newline=""), "disaster grants")
        print(n[-30:], len(F), flush=True)
for r in stream(RRF, 2_000_000 if TEST else None): st["restaurant grants"] += 1; add(r["BusinessName"], None, r["BusinessCity"], r["BusinessState"], r["BusinessZip"], iso(r["ApprovalDate"]), None, None, "722511")
W = writer("usloans-v1"); FORMS = (("PLLC", "Professional limited liability company"), ("LLLP", "Limited liability limited partnership"), ("LLC", "Limited liability company"), ("LLP", "Limited liability partnership"), ("LP", "Limited partnership"), ("INC", "Corporation"), ("CORP", "Corporation"), ("INCORPORATED", "Corporation"), ("CORPORATION", "Corporation"), ("PC", "Professional corporation"), ("PA", "Professional association"))
for nm, trade, town, s, z, a, b, kind, no_, naics in F.values():
    x = company_bid("US-SBA-RECORD", f"{' '.join(norm(nm))}|{s}|{z}"); w = "".join(norm(nm)[-1:]); form = next((v for k, v in FORMS if w == k), None) or kind; i = f"US-SBA:{no_}" if no_ and re.match(r"\d{8,12}$", no_) else None
    W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "trading_name": trade, "ids": [i] if i else None, "country": "US", "region": s, "city": town or None, "postcode": z, "legal_form": form, "status": f"Known on {b}, not confirmed since", "historic": True, "activity": f"NAICS {naics}" if re.match(r"\d{2,6}$", naics or "") else None,
                             "first_seen": a, "ev": {"src": "us-sba-loans", "as_of": b, "url": "https://data.sba.gov/"}}))
    if i: W.put("ids", x, {"id": i, "bid": x, "method": "official_id"})
st["companies"] = len(F)
if not TEST and len(F) < 1_000_000: raise SystemExit("too few companies: nothing written")
W.close(dict(st))
