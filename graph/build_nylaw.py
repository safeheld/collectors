"""nylaw-v1: the lawyers behind law firms: every attorney registered in New York State, wherever he practises, with the firm he names (New York State Unified Court System, 436,000 attorneys, 274,000 with a firm; Open NY): https://data.ny.gov/d/eqw2-r5nb .
The register does not say who owns a firm. Taken only: a small firm (five registered attorneys or fewer) that carries the attorney's own surname, and a firm where one attorney alone is registered in the whole list. Each link says which. Large firms, companies' legal departments and public bodies are left out as far as their names tell.
Kept: firm, town, state, ZIP code, attorney's name. Not kept: street, telephone, law school. Prints counts only.   Usage: build_nylaw.py [test] [named]   ("named" keeps only firms that carry the attorney's surname)"""
import collections, csv, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); PAGE = "https://data.ny.gov/d/eqw2-r5nb"; LAW = re.compile(r"\b(LAW|LAWYERS?|ATTORNEYS?|LEGAL|ESQ|ESQUIRE|COUNSEL|COUNSELORS?|LLP|PLLC|P L L C|P C|PC|L L P|ASSOCIATES|PARTNERS)\b")
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()); PUBLIC = re.compile(r"\b(COURT|COUNTY|CITY|STATE|DEPARTMENT|DEPT|UNIVERSITY|DISTRICT|JUDICIAL|GOVERNMENT|LEGAL AID|LEGAL SERVICES|ATTORNEY GENERAL|PUBLIC DEFENDER|UNITED STATES|US|U S|NYS|NYC|BOARD|COMMISSION|AUTHORITY|SCHOOL|ARMY|NAVY)\b"); NONE = re.compile(r"^(N A|NA|NONE|SELF|SELF EMPLOYED|RETIRED|SOLO|SOLO PRACTITIONER|ATTORNEY AT LAW|LAW OFFICE|LAW OFFICES|UNEMPLOYED)$")
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|INC|CORP|CORPORATION|LTD|PLLC|P L L C|P C|PC|P A|PA)$"); F = {}
for r in socrata("data.ny.gov", "eqw2-r5nb", where="company_name%20is%20not%20null"):
    st["attorneys"] += 1; nm = clean(r["company_name"]).strip(" ,."); s = clean(r["state"]).upper(); w = norm(nm); full = clean(f"{r['first_name']} {r['middle_name']} {r['last_name']} {r['suffix']}"); own = norm(full)
    if len(nm) < 4 or s not in STATES or not w or NONE.match(" ".join(w)) or re.search(r"(?i)retired|deceased|resign|suspend|disbar", r["status"] or ""): st["no firm, no state, or no longer in practice"] += 1; continue
    if not set(w) - set(own) - {"ESQ", "ESQUIRE", "ATTORNEY", "AT", "LAW", "JR", "SR", "ATTY"}: st["works in his own name"] += 1; continue
    if PUBLIC.search(" ".join(w)) or not LAW.search(" ".join(w)): st["public body, or not a law firm by its name"] += 1; continue
    F.setdefault((" ".join(w), s), []).append((nm, full, norm(r["last_name"]), clean(r["city"]).title(), re.sub(r"\D", "", r["zip"] or "")[:5]))
W = writer("nylaw-v1"); ev = {"src": "us-ny-attorneys", "as_of": DAY, "seen": DAY, "url": PAGE}
for (w, s), L in F.items():
    words = set(w.split()); named = [x for x in L if len(L) <= 5 and x[2] and len(x[2][-1]) > 2 and x[2][-1] in words]; take = [(x, "Attorney whose name the firm carries", 0.7) for x in named[:5]] or ([(L[0], "The firm's only attorney registered in New York", 0.5)] if len(L) == 1 else [])
    if "all" not in ARGS and not named: continue
    if not take: st["firms with several attorneys, none in the name, or too large"] += 1; continue
    nm, _, _, town, zc = take[0][0]; formed = bool(FORM.search(w)); b = company_bid("US-LOCAL-RECORD", f"{w}|{s}") if formed else company_bid("US-LAW-FIRM", f"{w}|{s}")
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": "US", "region": s, "city": town, "postcode": zc if len(zc) == 5 else None, "activity": "Law firm", "ev": ev})); st["firms"] += 1; st["firms with a company form"] += formed; st["firms, " + ("carry the person's name" if named else "one attorney alone")] += 1
    for x, role, cf in take: i = person_bid(f"US-NY-ATTY:{w}|{s}|{' '.join(sorted(norm(x[1])))}"); W.put("entities", i, {"bid": i, "kind": "person", "name": x[1].title() if x[1].isupper() or x[1].islower() else x[1], "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "officer_of", "role": role, "as_of": DAY, "status": "active", "basis": "source_states", "conf": cf, "method": "unresolved_local", "ev": ev})
if not TEST and st["firms"] < 10_000: raise SystemExit("too few firms read: nothing written")
W.close(dict(st))
