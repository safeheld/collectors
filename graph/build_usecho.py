"""usecho-v1: American workplaces and plants with a breach of environmental law on record (air, water, hazardous waste, drinking water), from the Environmental Protection Agency's own file of every facility it follows (ECHO Exporter, public domain, renewed weekly).
Kept: a facility with a formal action or a penalty in the last five years, or in breach now. One link per facility: how many quarters of the last twelve in breach, formal actions, penalties and their last day, which laws. The business keeps the number the open list of American organisations would give it (name, state, postcode), so both meet.
Public bodies and names that read as a private person's are left out. Not a finding by us: each record links to the agency's own page. Prints counts only.   Usage: build_usecho.py [test <csv>]"""
import collections, csv, io, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_usorg.py")).read(); exec(compile("import re\n" + s[s.index("LEX = "):s.index("W = writer(")], "usorg", "exec"), globals())
csv.field_size_limit(1 << 26); st = collections.Counter(); W = writer("usecho-v1"); done = set()
PUB = re.compile(r"\b(CITY OF|TOWN OF|VILLAGE OF|COUNTY OF|COUNTY|TOWNSHIP|BOROUGH|MUNICIPAL|USDA|US ARMY|USAF|NAVY|NAVAL|AIR FORCE|FEDERAL|DEPT|DEPARTMENT|SCHOOL|WWTP|WWTF|WTP|STP|POTW|WATER (?:SYSTEM|DISTRICT|WORKS|SUPPLY|DEPT|ASSOCIATION|ASSN)|SEWER|SANITARY DISTRICT|UTILITY DISTRICT|MOBILE HOME|MHP|SUBDIVISION|CAMPGROUND|CHURCH|PRISON|CORRECTIONAL|AUTHORITY|STATE PARK|DNR|FOREST SERVICE)\b")
f = lambda x: float(re.sub(r"[$,]", "", x)) if re.fullmatch(r"\$?-?[\d,]+(\.\d+)?", (x or "").strip()) else 0.0
day = lambda x: f"{x[6:10]}-{x[:2]}-{x[3:5]}" if re.match(r"\d\d/\d\d/\d{4}", x or "") else (x or "")[:10] if re.match(r"\d{4}-\d\d-\d\d", x or "") else None
def rows():
    if TEST: yield from csv.DictReader(open(ARGS[0], encoding="utf-8", errors="replace")); return
    curl("https://echo.epa.gov/files/echodownloads/echo_exporter.zip", 3600, "/tmp/echo.zip"); z = zipfile.ZipFile("/tmp/echo.zip"); n = max(z.infolist(), key=lambda i: i.file_size); print("file", n.filename, n.file_size, flush=True)
    yield from csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace"))
H = None
for r in rows():
    if H is None:
        H = list(r); print("columns", len(H), [c for c in H if c.startswith("FAC_")][:60], flush=True)
        for c in ("REGISTRY_ID", "FAC_NAME", "FAC_STATE", "FAC_ZIP", "FAC_CITY", "FAC_FORMAL_ACTION_COUNT", "FAC_TOTAL_PENALTIES", "FAC_QTRS_WITH_NC", "FAC_COMPLIANCE_STATUS"):
            if c not in H: raise SystemExit(f"the file has changed, no column {c}: nothing written")
    st["facilities"] += 1; acts, pen, q, now = f(r["FAC_FORMAL_ACTION_COUNT"]), f(r["FAC_TOTAL_PENALTIES"]), f(r["FAC_QTRS_WITH_NC"]), clean(r["FAC_COMPLIANCE_STATUS"] or ""); bad = re.search(r"(?i)violation|noncomplian|significant|high priority", now) and not re.search(r"(?i)^no viol|no violation", now)
    if not (acts > 0 or pen > 0 or bad): continue
    st["with a breach"] += 1; nm = clean(r["FAC_NAME"] or ""); nm = re.sub(r"(?i)[\s,-]*(?:\(?#\s*\d[\w-]*\)?|(?:store|unit|plant|location|branch|site|facility)\s*(?:no\.?|#)?\s*\d+).*$", "", nm).strip(" ,-") or nm; w = norm(nm); s_ = clean(r["FAC_STATE"] or "").upper(); z = re.sub(r"\D", "", r["FAC_ZIP"] or "")[:5]; town = clean(r["FAC_CITY"] or "").title()
    if PUB.search(" ".join(w)) or (r.get("FAC_FEDERAL_FLG") or "").upper() == "Y": st["public bodies, water systems and the like left out"] += 1; continue
    if len(nm) < 3 or len(nm) > 160 or not w or not s_ or not (z or town): st["name or place missing"] += 1; continue
    if not (firm(nm) or is_org(nm) or LEX.search(" ".join(w))) and len(w) in (1, 2, 3) and not re.search(r"\d", nm): st["may be a person's name or a place: left out"] += 1; continue
    b = company_bid("US-ORG", f"{' '.join(w)}|{s_}|{z or town.casefold()}"); url = f"https://echo.epa.gov/detailed-facility-report?fid={r['REGISTRY_ID']}"; ev = {"src": "us-epa-echo", "url": url, "seen": DAY}
    if b not in done: done.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": "US", "region": s_, "city": town or None, "postcode": z or None, "identity": "unresolved", "ev": ev}))
    law = [n for c, n in (("AIR_FLAG", "Clean Air Act"), ("NPDES_FLAG", "Clean Water Act"), ("RCRA_FLAG", "hazardous waste law (RCRA)"), ("SDWIS_FLAG", "Safe Drinking Water Act")) if (r.get(c) or "").upper() == "Y"]
    link(W, {"from": b, "to": b, "type": "event", "event": "environmental_compliance", "facility": r["REGISTRY_ID"], "from_date": day(r.get("FAC_DATE_LAST_FORMAL_ACTION")) or day(r.get("FAC_DATE_LAST_PENALTY")), "as_of": DAY, "status": "in breach now" if bad else "past breach", "agency_status": now or None, "quarters_in_breach_of_12": int(q) or None, "formal_actions_5_years": int(acts) or None, "penalty": round(pen) or None, "currency": "USD" if pen else None, "last_penalty": day(r.get("FAC_DATE_LAST_PENALTY")), "law": law or None,
        "site": ", ".join(x for x in (town, s_) if x), "basis": "source_states", "conf": 0.95, "method": "named_by_the_regulator", "ev": ev}); st["records"] += 1; st["in breach now"] += bool(bad); st["with a penalty"] += pen > 0
st["BUSINESSES"] = len(done)
if not TEST and st["records"] < 20_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
