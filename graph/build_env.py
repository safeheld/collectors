"""Environmental record of companies from official sources, not from news.
EU Emissions Trading System: verified CO2 emissions and compliance of every installation, joined to its operator on LEI or company number.
US Greenhouse Gas Reporting Program: reported emissions of each facility, shared among parent companies by their stated ownership.
US Environmental Protection Agency: concluded enforcement cases with the law, the date and the penalty, by named defendant.
US names join only when the full legal name fits one listed company or LEI holder, or one company in the facility's state."""
import collections, csv, datetime, io, os, re, site, subprocess, sys, time, zipfile
subprocess.run("pip install -q openpyxl pyxlsb numpy", shell=True); sys.path.append(site.getusersitepackages()); import openpyxl
from pyxlsb import open_workbook
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_us import name as usname, DEAD
from resolve_keys import key, abroad
from foreign import national
import groups
from firmname import firm
_u = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_usorg.py")).read(); exec(compile("import re\n" + _u[_u.index("LEX = "):_u.index("W = writer(")], "usorg", "exec"), globals())
from readkit import is_org
DAY = time.strftime("%Y-%m-%d"); csv.field_size_limit(1 << 26)
def fetch(u, f):
    for t in range(5):
        r = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", "900", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f, "-w", "%{http_code}", u], capture_output=True)
        if r.stdout.decode().strip() == "200": print("read", u.rsplit("/", 1)[-1][-60:], os.path.getsize(f), flush=True); return f
        time.sleep(15 * (t + 1))
    raise SystemExit("not available: " + u)
f = lambda x: float(x) if re.match(r"-?\d+(\.\d+)?$", str(x or "").strip()) else 0.0
st = collections.Counter(); FACT = []   # (kind of key, keys to try in order, link fields)
# --- EU ETS
page = open(fetch("https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/union-registry_en", "/tmp/ets.html"), errors="ignore").read(); L = re.findall(r'href="([^"]+)"', page)
def doc(pat): return max((x for x in L if re.search(pat, x)), key=lambda x: re.findall(r"20\d\d", x.split("filename=")[-1]) or [""])
sheet = lambda f, need: next(([list(r) for r in s.iter_rows(values_only=True)] for s in openpyxl.load_workbook(f, read_only=True).worksheets if any(need in [str(c).strip() for c in r] for r in s.iter_rows(max_row=40, values_only=True))), None)
def table(rows, need): h = next(i for i, r in enumerate(rows) if need in [str(c).strip() for c in r]); H = [str(c or "").strip() for c in rows[h]]; return [dict(zip(H, r)) for r in rows[h + 1:]]
E = "https://climate.ec.europa.eu"
ops = table(sheet(fetch(E + doc(r"registry_operators_ets_en\.xlsx"), "/tmp/o.xlsx"), "Installation ID"), "Installation ID")
ver_u = doc(r"verified_emissions_20\d\d_en\.xlsx"); Y = int(re.search(r"emissions_(20\d\d)", ver_u).group(1)); ver = table(sheet(fetch(E + ver_u, "/tmp/v.xlsx"), "REGISTRY_CODE"), "REGISTRY_CODE")
cmp_ = table(sheet(fetch(E + doc(r"compliance_20\d\d_code_en\.xlsx"), "/tmp/c.xlsx"), "REGISTRY_CODE"), "REGISTRY_CODE")
EM = {(r["REGISTRY_CODE"], str(r["INSTALLATION_IDENTIFIER"])): (f(r.get(f"VERIFIED_EMISSIONS_{Y}")), f(r.get(f"VERIFIED_EMISSIONS_{Y - 1}"))) for r in ver}
CO = {(r["REGISTRY_CODE"], str(r["INSTALLATION_IDENTIFIER"])): (str(r.get("COMPLIANCE_CODE") or "").strip(), str(r.get("COMPLIANCE_STATUS_LATEST_YEAR") or "")) for r in cmp_}
A = {}
for r in ops:
    ms, i = str(r.get("MS Registry") or "").strip(), str(r.get("Installation ID") or "").strip(); e = EM.get((ms, i)); nm = str(r.get("Account Holder Name") or "").strip()
    if not e or not nm: continue
    c = str(r.get("Contact Country") or ms).strip().upper()[:2]; c = {"EL": "GR", "UK": "GB", "XI": "GB"}.get(c, c); ms2 = {"GR": "GR", "XI": "GB"}.get(ms, ms)
    lei = re.sub(r"[^A-Z0-9]", "", str(r.get("LEI") or "").upper()); reg = str(r.get("Company Registration Nr of Account Holde") or r.get("Company Registration Nr of Account Holder") or "")
    k = (lei if len(lei) == 20 else "", ms2, re.sub(r"[^A-Za-z0-9]", "", reg).upper(), nm); a = A.setdefault(k, {"t": 0.0, "p": 0.0, "n": 0, "bad": []}); a["t"] += e[0]; a["p"] += e[1]; a["n"] += 1
    q = CO.get((ms, i), ("", ""))
    if q[0] in ("B", "C", "D") and q[1] >= str(Y - 1): a["bad"].append({"installation": str(r.get("Installation Name") or i)[:80], "code": q[0], "year": q[1]})
for (lei, c, reg, nm), a in A.items():
    st["ets_operators"] += 1
    keys = ([("I", "LEI:" + lei)] if lei else []) + [("I", x) for x in (national(c, reg),) if x] + [("N", key(c, nm))]
    if a["t"] or a["p"]: FACT.append((keys, {"type": "emissions", "tonnes_co2e": round(a["t"]), "previous_tonnes": round(a["p"]) or None, "year": Y, "sites": a["n"], "to_date": f"{Y}-12-31", "scheme": "EU Emissions Trading System, verified", "ev": {"src": "eu-ets-registry", "url": "https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/union-registry_en", "seen": DAY}})); st["ets_emitters"] += 1
    if a["bad"]: FACT.append((keys, {"type": "event", "event": "environmental_noncompliance", "from_date": f"{a['bad'][0]['year']}-12-31", "to_date": None, "status": "recorded", "detail": "Emission allowances not surrendered in full" if any(x["code"] in "BC" for x in a["bad"]) else "No verified emissions report entered", "sites": a["bad"][:5], "ev": {"src": "eu-ets-registry", "url": "https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/union-registry_en", "seen": DAY}})); st["ets_noncompliant"] += 1
# --- US greenhouse gases by parent company
g = open(fetch("https://www.epa.gov/ghgreporting/data-sets", "/tmp/g.html"), errors="ignore").read(); G = re.findall(r'href="([^"]+)"', g)
par = open_workbook(fetch(next(x for x in G if re.search(r"parent_company\.xlsb", x)), "/tmp/p.xlsb")); z = zipfile.ZipFile(fetch(next(x for x in G if re.search(r"data_summary_spreadsheets\.zip", x)), "/tmp/s.zip"))
years = sorted(n for n in z.namelist() if re.search(r"ghgp_data_20\d\d\.xlsx$", n))[-2:]; T = {}
for n in years:
    y = int(re.search(r"(20\d\d)", n.rsplit("/", 1)[-1]).group(1)); wb = openpyxl.load_workbook(io.BytesIO(z.read(n)), read_only=True)
    for s in wb.worksheets:
        rows = [list(r) for r in s.iter_rows(values_only=True)]; h = next((i for i, r in enumerate(rows[:12]) if "Facility Id" in [str(c).strip() for c in r]), None)
        if h is None: continue
        H = [str(c or "").strip() for c in rows[h]]; tc = next((i for i, c in enumerate(H) if c.lower().startswith("total reported") and "emission" in c.lower()), None)
        if tc is None: continue
        for r in rows[h + 1:]:
            if r[H.index("Facility Id")]: k = (str(int(f(r[H.index("Facility Id")]))), y); T[k] = max(T.get(k, 0.0), f(r[tc]))
print("US facilities with emissions", len(T), years, flush=True); P = {}
for y in sorted({y for _, y in T}):
    with par.get_sheet(str(y)) as s:
        it = s.rows(); H = [str(c.v or "").strip() for c in next(it)]; ix = {c: i for i, c in enumerate(H)}
        for r in it:
            v = [c.v for c in r]; k = (str(int(f(v[ix["GHGRP FACILITY ID"]]))), y); nm = str(v[ix["PARENT COMPANY NAME"]] or "").strip()
            if k in T and nm: a = P.setdefault((usname(nm), str(v[ix["PARENT CO. STATE"]] or "")[:2]), {}).setdefault(y, [0.0, 0]); a[0] += T[k] * f(v[ix["PARENT CO. PERCENT OWNERSHIP"]]) / 100; a[1] += 1
last = max(y for _, y in T)
for (nm, state), a in P.items():
    if last not in a or a[last][0] < 1: continue
    FACT.append(([("U", nm), ("S", f"{nm}|{state}")], {"type": "emissions", "tonnes_co2e": round(a[last][0]), "previous_tonnes": round(a.get(last - 1, [0])[0]) or None, "year": last, "sites": a[last][1], "to_date": f"{last}-12-31", "scheme": "US Greenhouse Gas Reporting Program, reported, by ownership share", "ev": {"src": "us-epa-ghgrp", "url": "https://www.epa.gov/ghgreporting/data-sets", "seen": DAY}})); st["us_emitters"] += 1
# --- US EPA enforcement: concluded cases since ten years ago, one line per case and defendant
a = zipfile.ZipFile(fetch("https://echo.epa.gov/files/echodownloads/case_downloads.zip", "/tmp/z.zip")); R = lambda n: csv.DictReader(io.TextIOWrapper(a.open(n), encoding="utf-8", errors="replace")); since = datetime.date.today().year - 10
mdy = lambda x: f"{x[6:10]}-{x[:2]}-{x[3:5]}" if re.match(r"\d\d/\d\d/\d{4}", x or "") else None
C = {}
for r in R("CASE_ENFORCEMENT_CONCLUSIONS.csv"):
    if not (r["SETTLEMENT_FY"] or "").isdigit() or int(r["SETTLEMENT_FY"]) < since: continue
    o = C.setdefault(r["CASE_NUMBER"], {"d": None, "p": 0.0, "act": 0.0, "law": set()}); d = mdy(r["SETTLEMENT_ENTERED_DATE"]) or mdy(r["SETTLEMENT_LODGED_DATE"]) or f"{int(r['SETTLEMENT_FY']) - 1}-10-01"
    o["d"] = max(o["d"] or d, d); o["p"] += f(r["FED_PENALTY_ASSESSED_AMT"]) + f(r["STATE_LOCAL_PENALTY_AMT"]); o["act"] += f(r["COMPLIANCE_ACTION_COST"]) + f(r["COST_RECOVERY_AWARDED_AMT"]); o["law"].add(r["PRIMARY_LAW"])
SITE = {}
for r in R("CASE_FACILITIES.csv"):
    if r["CASE_NUMBER"] in C: SITE.setdefault(r["CASE_NUMBER"], (r["FACILITY_NAME"], r["CITY"], r["STATE_CODE"]))
LAW = {"CWA": "Clean Water Act", "CAA": "Clean Air Act", "FIFRA": "pesticides law (FIFRA)", "SDWA": "Safe Drinking Water Act", "RCRA": "hazardous waste law (RCRA)", "CERCLA": "Superfund law (CERCLA)", "TSCA": "Toxic Substances Control Act", "EPCRA": "chemical reporting law (EPCRA)"}
for r in R("CASE_DEFENDANTS.csv"):
    o = C.get(r["CASE_NUMBER"]); nm = (r["DEFENDANT_NAME"] or "").strip()
    if not o or len(nm) < 4: continue
    s = SITE.get(r["CASE_NUMBER"], ("", "", "")); law = sorted(LAW.get(x, x) for x in o["law"] if x); st["epa_defendants"] += 1
    FACT.append(([("U", usname(nm)), ("S", f"{usname(nm)}|{s[2]}"), ("O", f"{usname(nm)}|{s[2]}")], {"type": "event", "event": "environmental_enforcement", "from_date": o["d"], "to_date": o["d"], "status": "concluded", "penalty": round(o["p"]) or None, "currency": "USD", "remedy_cost": round(o["act"]) or None, "law": law, "_at": (nm, s[2], (s[1] or "").title()), "case": r["CASE_NUMBER"], "site": ", ".join(x.title() for x in s[:2] if x) + (f", {s[2]}" if s[2] else ""),
                 "ev": {"src": "us-epa-echo", "url": f"https://echo.epa.gov/enforcement-case-report?id={r['CASE_NUMBER']}", "seen": DAY}}))
print("facts", len(FACT), dict(st), flush=True)
WANT = {k for ks, _ in FACT for k in ks if k[1]}
def scan(t):
    b, kind, i = t; out = []; d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line: continue
        if kind == "ids":
            r = json.loads(line)
            if ("I", r["id"]) in WANT: out.append((("I", r["id"]), r["bid"], True))
            continue
        if '"kind":"company"' not in line or '"unresolved"' in line and b[:5] != "usorg": continue
        e = json.loads(line)
        if b[:5] == "usorg":   # the open list of American organisations, used only where no register knows the company
            if ("O", f"{usname(e.get('name'))}|{e.get('region')}") in WANT: out.append((("O", f"{usname(e.get('name'))}|{e.get('region')}"), e["bid"], True))
            continue
        if abroad(e) == 1: continue
        c = str(e.get("country") or "")[:2]; live = not DEAD.search(str(e.get("status") or ""))
        if c == "US":
            n = usname(e.get("name"))
            if b != "us-v1" and ("U", n) in WANT: out.append((("U", n), e["bid"], live))
            if b == "us-v1" and ("S", f"{n}|{e.get('region')}") in WANT: out.append((("S", f"{n}|{e.get('region')}"), e["bid"], live))
        else:
            k = key(c, e.get("name"))
            if ("N", k) in WANT: out.append((("N", k), e["bid"], live))
    return out
if __name__ == "__main__":
    canon = groups.load(); lead = lambda b: canon.get(b, b); hit = collections.defaultdict(dict)
    NAT = ("uk-v1", "fr-v1", "no-v1", "fi-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "es-v1", "ee-v1", "lv-v1", "ro-v1", "ww-v1", "pl-v1", "de-v1", "cysi-v1")
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for res in pool.imap_unordered(scan, [(b, "ids", i) for b in NAT for i in range(NS)] + [(b, "entities", i) for b in NAT + ("us-v1", "sec-v1", *(f"{x}-v1-{q}" for x in ("usorg", "usorgx") for q in range(8))) for i in range(NS)], chunksize=4):
            for k, b, live in res: hit[k][lead(b)] = hit[k].get(lead(b), False) or live
    def pick(k):
        x = hit.get(k) or {}; w = [b for b, l in x.items() if l] or list(x); return w[0] if len(w) == 1 else None
    W = Writer("env-v1", ["entities", "links"]); em = {}
    for ks, l in FACT:
        k, b = next(((k, b) for k in ks for b in (pick(k),) if b), (None, None)); kind = l.get("event") or l["type"]
        at = l.pop("_at", None)
        if not b and at and at[1] and at[2]:   # nobody else knows it: the defendant the agency names becomes a record of its own
            w = norm(at[0])
            if not (firm(at[0]) or is_org(at[0]) or LEX.search(" ".join(w))) and len(w) in (1, 2, 3): st["may be a person's name: left out"] += 1
            elif w and len(at[0]) <= 160: b, k = company_bid("US-ORG", f"{' '.join(w)}|{at[1]}|{at[2].casefold()}"), ("D",); W.put("entities", b, {"bid": b, "kind": "company", "name": at[0], "country": "US", "region": at[1], "city": at[2], "identity": "unresolved", "ev": l["ev"]}); st["defendants kept as records of their own"] += 1
        if not b: st["no_match_" + kind] += 1; continue
        st[f"{kind}_{k[0]}"] += 1; l = {"from": b, "to": b, **l, "basis": "source_states" if k[0] == "I" else "buckingham_infers", "conf": {"I": 1.0, "O": 0.75, "D": 0.95}.get(k[0], 0.85), "method": {"O": "state+name_in_open_list", "D": "named_by_the_regulator", "I": "official_number", "U": "us_full_legal_name_unique", "S": "state+full_legal_name_unique", "N": "country+exact_legal_name_unique"}[k[0]]}
        if l["type"] == "emissions":   # one operator can hold several accounts
            o = em.get((b, l["scheme"]))
            if o: o["tonnes_co2e"] += l["tonnes_co2e"]; o["previous_tonnes"] = (o["previous_tonnes"] or 0) + (l["previous_tonnes"] or 0) or None; o["sites"] += l["sites"]
            else: em[(b, l["scheme"])] = l
        else: W.put("links", b, l)
    for (b, _), l in em.items(): W.put("links", b, l)
    st["companies_with_emissions"] = len({b for b, _ in em}); print("environment", dict(st), flush=True); W.close(dict(st))
