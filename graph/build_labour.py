"""Safety and pay record of companies in the United States, from the regulators' own files (US Department of Labor open data, public domain, no key needed).
Workplace safety: Occupational Safety and Health Administration citations with a penalty, and deaths at work it investigated. Mines: Mine Safety and Health Administration penalties.
Pay and hours: Wage and Hour Division cases with violations, back pay and penalties. One link per company, agency and year. A company joins only when the full legal name fits one listed company or
LEI holder, or one company in the state of the workplace. No worker is named or read. Prints counts only."""
import collections, csv, datetime, gzip, io, json, os, re, subprocess, sys, time, zipfile
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_us import name as usname, DEAD
import groups
from firmname import firm
_u = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_usorg.py")).read(); exec(compile("import re\n" + _u[_u.index("LEX = "):_u.index("W = writer(")], "usorg", "exec"), globals())
from readkit import is_org
csv.field_size_limit(1 << 26); DAY = time.strftime("%Y-%m-%d"); Y0 = int(DAY[:4]) - 10; st = collections.Counter(); TEST = os.environ.get("TEST_MB")
def table(p):
    a, d = p.split("/"); u = f"https://data.dol.gov/data-catalog/{a}/{d}/{a}_{d}.zip"; f = f"/tmp/{a}_{d}.zip"
    if TEST:   # the files are stored, not packed: the start of one reads as text
        b = subprocess.run(["curl", "-s", "-m", "300", "-r", f"0-{int(TEST) * 1000000}", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", u], capture_output=True).stdout; b = b[b.find(b"\xef\xbb\xbf") + 3:]; yield from csv.DictReader(io.StringIO(b[:b.rfind(b"\n")].decode("utf8", "ignore"))); return
    for t in range(6):
        if subprocess.run(["curl", "-sSfL", "-C", "-", "--connect-timeout", "20", "--max-time", "3000", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f, u]).returncode in (0, 33): break
        time.sleep(20 * (t + 1))
    z = zipfile.ZipFile(f)
    for n in sorted(z.namelist()): yield from csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig", errors="replace"))
    z.close(); os.remove(f)
f = lambda x: float(x) if re.match(r"-?\d+(\.\d+)?$", str(x or "").strip()) else 0.0
def clean(n):   # "WALMART INC. #1234", "Acme Corp dba Fresh Foods Store 12"
    n = re.sub(r"\s+", " ", n or "").strip(); n = re.split(r"(?i)\s+(?:d/?b/?a|a/?k/?a|t/a|doing business as)\b\.?", n)[0]
    return re.sub(r"(?i)[\s,-]*(?:\(?#\s*\d[\w-]*\)?|(?:store|unit|plant|location|branch|restaurant|site|facility)\s*(?:no\.?|#)?\s*\d+).*$", "", n).strip(" ,-")
Z = {}   # (name, state, agency, year) -> figures
def add(nm, state, agency, d, case, pen, url, site, at=None, **k):
    n = usname(clean(nm))
    if len(n) < 5 or not re.search(r"[A-Z]{3}", n): st["name_too_short"] += 1; return
    o = Z.setdefault((n, state, agency, d[:4]), {"first": d, "last": d, "cases": set(), "penalty": 0.0, "top": (-1.0,), "k": collections.Counter(), "nm": clean(nm), "at": at})
    o["first"] = min(o["first"], d); o["last"] = max(o["last"], d); o["cases"].add(case); o["penalty"] += pen
    if pen > o["top"][0]: o["top"] = (pen, d, case, url, site)
    for a, b in k.items(): o["k"][a] += b
# --- workplace safety: penalties per inspection, then the employer of each inspection
P = {}
for r in table("OSHA/violation"):
    d = (r["ISSUANCE_DATE"] or "")[:10]; p = f(r["CURRENT_PENALTY"])
    if p <= 0 or r["DELETE_FLAG"] == "X" or not d[:4].isdigit() or int(d[:4]) < Y0: continue
    o = P.setdefault(r["ACTIVITY_NR"], [d, 0.0, 0, 0, 0]); o[0] = max(o[0], d); o[1] += p; o[2] += r["VIOL_TYPE"] == "S"; o[3] += r["VIOL_TYPE"] == "W"; o[4] += r["VIOL_TYPE"] == "R"; st["osha_citations"] += 1
print("inspections with a penalty", len(P), flush=True); DEATH = collections.Counter()
if not TEST:
    for r in table("OSHA/accident_injury"):
        if str(r.get("DEGREE_OF_INJ") or r.get("DEGREE_OF_INJURY") or "").split(".")[0] == "1": DEATH[r.get("REL_INSP_NR") or ""] += 1
    print("inspections with a death", len(DEATH), flush=True)
for r in table("OSHA/inspection"):
    i = r["ACTIVITY_NR"]; p = P.get(i); dead = DEATH.get(i, 0); d = p[0] if p else (r["OPEN_DATE"] or "")[:10]
    if not p and not dead or not d[:4].isdigit() or int(d[:4]) < Y0: continue
    if r["OWNER_TYPE"] in ("B", "C", "D"): st["public_bodies"] += 1; continue   # local, state and federal government
    add(r["ESTAB_NAME"], r["SITE_STATE"], "osha", d, i, p[1] if p else 0.0, f"https://www.osha.gov/ords/imis/establishment.inspection_detail?id={i}.015", f"{(r['SITE_CITY'] or '').title()}, {r['SITE_STATE']}", at=((r["SITE_CITY"] or "").title(), re.sub(r"\D", "", r.get("SITE_ZIP") or "")[:5]), serious=p[2] if p else 0, wilful=p[3] if p else 0, repeat=p[4] if p else 0, deaths=dead); st["osha_inspections"] += 1
P.clear()
# --- pay and hours
for r in table("WHD/enforcement"):
    d = (r["FINDINGS_END_DATE"] or "")[:10]; bw, cmp_ = f(r["BW_ATP_AMT"]), f(r["CMP_ASSD"])
    if f(r["CASE_VIOLTN_CNT"]) <= 0 or bw + cmp_ < 1 or not d[:4].isdigit() or int(d[:4]) < Y0 or d > DAY: continue
    add(r["LEGAL_NAME"] or r["TRADE_NM"], r["ST_CD"], "whd", d, r["CASE_ID"], cmp_, "https://data.dol.gov/datasets/10362", f"{(r['CTY_NM'] or '').title()}, {r['ST_CD']}", at=((r["CTY_NM"] or "").title(), re.sub(r"\D", "", r.get("ZIP_CD") or "")[:5]), back_pay=bw, workers=f(r["EE_ATP_CNT"]), child_labour=f(r["FLSA_CL_MINOR_CNT"])); st["whd_cases"] += 1
# --- mines: the operator or contractor that was fined
for r in table("MSHA/assessed_violations"):
    d = (r["FINAL_ORDER_DATE"] or "")[:10]; p = f(r["CURRENT_ASSESSMENT_AMT"])
    if p <= 0 or not d[:4].isdigit() or int(d[:4]) < Y0 or d > DAY: continue
    add(r["VIOLATOR_NAME"], "", "msha", d, r["CITATION_NBR"], p, "https://www.msha.gov/data-and-reports/mine-data-retrieval-system", ""); st["msha_citations"] += 1
print("company, state and year records", len(Z), dict(st), flush=True)
if TEST:
    for k, o in sorted(Z.items(), key=lambda x: -x[1]["penalty"])[:25]: print(k, round(o["penalty"]), len(o["cases"]), dict(o["k"]))
    sys.exit()
WU = {k[0] for k in Z}; WS = {f"{k[0]}|{k[1]}" for k in Z if k[1]}; MINE = {k[0] for k in Z if k[2] == "msha"}
def scan(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"US' not in line or '"kind":"company"' not in line or '"unresolved"' in line and b[:5] != "usorg": continue
        e = json.loads(line)
        if str(e.get("country") or "")[:2] != "US": continue
        n = usname(e.get("name")); live = not DEAD.search(str(e.get("status") or ""))
        if b[:5] == "usorg":   # the open list of American organisations: a name and a state, used only where no register knows the company
            if f"{n}|{e.get('region')}" in WS: out.append(("O", f"{n}|{e.get('region')}", e["bid"], str(e.get("postcode") or "")))
            continue
        if b != "us-v1" and n in WU: out.append(("U", n, e["bid"], live))
        if b == "us-v1":
            if f"{n}|{e.get('region')}" in WS: out.append(("S", f"{n}|{e.get('region')}", e["bid"], live))
            if n in MINE: out.append(("M", n, e["bid"], live))
    return out
if __name__ == "__main__":
    canon = groups.load(); lead = lambda b: canon.get(b, b); hit = collections.defaultdict(dict)
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for res in pool.imap_unordered(scan, [(b, i) for b in ("us-v1", "sec-v1", "uk-v1", "ww-v1", *(f"{x}-v1-{q}" for x in ("usorg", "usorgx") for q in range(8))) for i in range(NS)], chunksize=4):
            for a, n, b, live in res:
              if a == "O": hit[(a, n)][b] = live
              else: hit[(a, n)][lead(b)] = hit[(a, n)].get(lead(b), False) or live
    def pick(k):
        x = hit.get(k) or {}; w = [b for b, l in x.items() if l] or list(x); return w[0] if len(w) == 1 else None
    EV = {"osha": ("workplace_safety", "us-osha"), "msha": ("mine_safety", "us-msha"), "whd": ("pay_and_hours", "us-whd")}; G, NEW = {}, {}
    for (n, s, a, y), o in Z.items():
        k, b = next(((k, b) for k in ((("U", n), ("S", f"{n}|{s}")) if s else (("U", n), ("M", n))) for b in (pick(k),) if b), (None, None))
        if not b and s and o["at"] and o["at"][1]:   # no register knows it: the open list's one organisation of that name in the state, or at that postcode; else the workplace becomes a record of its own, under the same number the open list would give it
            x = hit.get(("O", f"{n}|{s}")) or {}; z = [q for q, v in x.items() if v == o["at"][1]]; w = norm(o["nm"])
            if len(x) == 1: b, k = lead(next(iter(x))), ("O",)
            elif len(z) == 1: b, k = lead(z[0]), ("O",)
            elif not (firm(o["nm"]) or is_org(o["nm"]) or LEX.search(" ".join(w))) and len(w) in (1, 2, 3): st["may be a person's name: left out"] += 1
            elif w and 3 <= len(o["nm"]) <= 160: b, k = company_bid("US-ORG", f"{' '.join(w)}|{s}|{o['at'][1]}"), ("N",); NEW[b] = (o["nm"], s, *o["at"], a, o["top"][3])
        if not b: st["no_match_" + a] += 1; continue
        st[f"{a}_{k[0]}"] += 1; g = G.setdefault((b, a, y), {"first": o["first"], "last": o["last"], "cases": set(), "penalty": 0.0, "top": (-1.0,), "k": collections.Counter(), "how": k[0]})
        g["first"] = min(g["first"], o["first"]); g["last"] = max(g["last"], o["last"]); g["cases"] |= o["cases"]; g["penalty"] += o["penalty"]; g["k"] += o["k"]; g["top"] = max(g["top"], o["top"], key=lambda t: t[0])
    W = Writer("labour-v1", ["entities", "links"]); cap = lambda x: x.title() if x.isupper() else x
    for b, (nm, s, city, z, a, url) in NEW.items(): W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "country": "US", "region": s, "city": city or None, "postcode": z, "identity": "unresolved", "ev": {"src": EV[a][1], "url": url, "seen": DAY}}); st["workplaces kept as records of their own"] += 1
    for (b, a, y), g in G.items():
        ev, src = EV[a]; t = g["top"]
        W.put("links", b, {"from": b, "to": b, "type": "event", "event": ev, "from_date": f"{y}-01-01", "last_date": g["last"], "status": "recorded", "year": int(y), "cases": len(g["cases"]), "penalty": round(g["penalty"]) or None, "currency": "USD", **{x: round(v) for x, v in g["k"].items() if v}, "largest": {"penalty": round(t[0]) or None, "date": t[1], "case": t[2], "site": t[4] or None},
            "basis": "buckingham_infers", "conf": {"M": 0.8, "O": 0.75, "N": 0.95}.get(g["how"], 0.85), "method": {"U": "us_full_legal_name_unique", "S": "state+full_legal_name_unique", "O": "state+name_in_open_list", "N": "named_by_the_regulator", "M": "us_registers_full_legal_name_unique"}[g["how"]], "ev": {"src": src, "url": t[3], "seen": DAY}}); st["links_" + a] += 1
    print("safety and pay", dict(st), "companies", len({b for b, _, _ in G}), flush=True); W.close(dict(st))
