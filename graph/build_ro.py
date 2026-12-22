"""Romania's trade register into the graph (National Trade Register Office open data): every company with its tax number, register
number, legal form, status, seat and parent country, and its legal representatives (same person = same name and full birth date;
only the birth month is kept). Registered individuals and family businesses are left out. Prints headers and counts only."""
import collections, csv, io, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
SIZE = {}
def fetch(u, f=None, tries=10):
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
                if not f: return r.read()
                n = 0
                with open(f, "wb") as w:
                    while True:
                        b = r.read(1 << 22)
                        if not b: break
                        w.write(b); n += len(b)
                want = max(int(r.headers.get("Content-Length") or 0), int(0.98 * SIZE.get(u, 0)))
                if want and n < want: raise IOError(f"short read {n} of {want}")
                print("read", u.rsplit("/", 1)[-1], n, flush=True); return f
        except Exception as e: print("retry", u.rsplit("/", 1)[-1][:60], type(e).__name__, str(e)[:80], flush=True); time.sleep(20 * (t + 1))
    raise SystemExit("not available: " + u)
def rows(f):
    r = csv.reader(open(f, encoding="utf-8-sig", errors="ignore", newline=""), delimiter="^", quoting=csv.QUOTE_NONE); h = [x.strip().upper() for x in next(r)]; print("fields", h, flush=True)
    for x in r:
        if len(x) >= len(h) - 2: yield dict(zip(h, x))
# the site answers only some of GitHub's machines: several start together, the first that gets an answer does the work
import random
time.sleep(random.random() * 40); claim = f"src/claims/ro-{os.environ.get('GITHUB_RUN_ID', 'x')}.json"
try: urllib.request.urlopen(urllib.request.Request("https://data.gov.ro/api/3/action/site_read", headers=UA), timeout=45).read()
except Exception as e: print("no route from this machine", type(e).__name__, flush=True); sys.exit(0)
if store.get(claim): print("another machine has it", flush=True); sys.exit(0)
store.put(claim, b"{}")
ds = json.loads(fetch("https://data.gov.ro/api/3/action/package_search?rows=20&sort=metadata_modified%20desc&q=firme"))["result"]["results"]
ds = next(p for p in ds if any((r.get("name") or "").upper().startswith("OD_FIRME") for r in p["resources"])); R = {(r.get("name") or "").upper().split(".")[0]: r["url"] for r in ds["resources"]}; SIZE.update({r["url"]: int(r.get("size") or 0) for r in ds["resources"]}); print("dataset", ds["name"], sorted(R), flush=True)
STAT = {"1048": "Active", "1084": "Struck off"}   # the two codes whose meaning is certain; other codes are left without a status until the register publishes its list
try:   # the register's own list of status codes, when published alongside
    for p in json.loads(fetch("https://data.gov.ro/api/3/action/package_search?rows=10&q=nomenclator%20stare%20firma", tries=2))["result"]["results"]:
        for r in p["resources"]:
            if "STARE" in (r.get("name") or "").upper() and "OD_" not in (r.get("name") or "").upper():
                for x in csv.reader(io.StringIO(fetch(r["url"], tries=3).decode("utf-8-sig", "ignore")), delimiter="^"):
                    if len(x) >= 2 and x[0].strip().isdigit(): print("status code", x[0], x[1], flush=True)
except BaseException as e: print("no code list", type(e).__name__, flush=True)
W = Writer("ro-v1", ["entities", "ids", "links"]); st = collections.Counter(); codes = collections.defaultdict(set)
for r in rows(fetch(R["OD_STARE_FIRMA"], "/tmp/s.csv")): codes[r["COD_INMATRICULARE"].strip()].add(r["COD"].strip()); st["code_" + r["COD"].strip()] += 1
print("status codes", {k: v for k, v in st.most_common(25)}, flush=True); st = collections.Counter()
SKIP = {"PF", "PFA", "II", "IF", "AF", "PFI", "PFL"}; keep = {}
FORMS = {"SRL": "Limited liability company (SRL)", "SA": "Joint-stock company (SA)", "SNC": "General partnership (SNC)", "SCS": "Limited partnership (SCS)", "RA": "State company (RA)", "OC": "Cooperative", "SCA": "Partnership limited by shares (SCA)"}
ymd = lambda x: "-".join(reversed(x.split("/"))) if re.match(r"\d\d/\d\d/\d{4}$", x or "") else None
for r in rows(fetch(R["OD_FIRME"], "/tmp/f.csv")):
    reg, cui, nm, form = r["COD_INMATRICULARE"].strip(), (r["CUI"] or "").strip().lstrip("0"), r["DENUMIRE"].strip(), (r["FORMA_JURIDICA"] or "").strip().upper()
    if not reg or not nm: continue
    if form in SKIP or reg[:1] == "F": st["individuals_left_out"] += 1; continue
    b = company_bid("RO-CUI", cui) if len(cui) >= 2 else company_bid("RO-ONRC", reg); c = codes.get(reg, set()); s = next((STAT[k] for k in ("1084", "1048") if k in c), None)
    keep[reg] = (b, s != "Struck off"); ids = ([f"RO-CUI:{cui}"] if len(cui) >= 2 else []) + [f"RO-ONRC:{reg}"]
    addr = " ".join(x.strip() for x in (r.get("ADR_DEN_STRADA"), r.get("ADR_NR_STRADA")) if x and x.strip())
    e = {"bid": b, "kind": "company", "name": nm, "ids": ids, "country": "RO", "legal_form": FORMS.get(form, form) or None, "status": s, "founded": ymd(r["DATA_INMATRICULARE"]), "city": r["ADR_LOCALITATE"].strip() or None, "region": r["ADR_JUDET"].strip() or None, "address": addr or None,
         "postcode": (r.get("ADR_COD_POSTAL") or "").strip() or None, "website": (r.get("WEB") or "").strip().lower() or None, "parent_country": (r.get("TARA_FIRMA_MAMA") or "").strip() or None, "euid": (r.get("EUID") or "").strip() or None, "ev": {"src": "ro-onrc", "seen": DAY, "file": ds["name"]}}
    W.put("entities", b, {k: v for k, v in e.items() if v}); st["companies"] += 1; st["form_" + form] += 1; st["status_" + str(s)] += 1
    for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
print("companies", dict(st.most_common(30)), flush=True)
for r in rows(fetch(R["OD_REPREZENTANTI_LEGALI"], "/tmp/r.csv")):
    k = keep.get(r["COD_INMATRICULARE"].strip()); nm = " ".join((r["PERSOANA_IMPUTERNICITA"] or "").split())
    if not k or len(nm) < 5: st["representative_of_unkept"] += 1; continue
    b, live = k; dob = ymd((r.get("DATA_NASTERE") or "").strip()); role = (r.get("CALITATE") or "").strip().lower()
    if dob: x, m, c = person_bid(f"RO-PERSON:{' '.join(norm(nm))}|{dob}"), "name+dob", 0.85
    else: x, m, c = person_bid(f"RO-PERSON-LOCAL:{b}|{' '.join(norm(nm))}"), "unresolved_local", 0.5
    W.put("entities", x, {"bid": x, "kind": "person", "name": nm.title(), "birth": dob[:7] if dob else None, "nationality": (r.get("TARA") or "").strip() or None, "method": m})
    l = {"from": x, "to": b, "type": "officer_of", "role": {"administrator": "Administrator", "director": "Director", "lichidator": "Liquidator", "asociat": "Partner", "asociat unic": "Sole shareholder", "cenzor": "Auditor", "presedinte": "Chair", "director general": "Chief executive"}.get(role, role.capitalize() or "Legal representative"), "status": "active" if live else "ended", "basis": "source_states", "conf": c, "method": m, "ev": {"src": "ro-onrc", "seen": DAY}}
    W.put("links", b, l); W.put("links", x, l); st["representatives"] += 1; st["with_birth_date"] += bool(dob)
print("romania", dict(st.most_common(40)), flush=True); W.close(dict(st))
