"""usorgx-v1-<job>: the American organisations of OpenData.org's free file (Community Data License Agreement Permissive 2.0) that usorg-v1 left out: those whose state stands only inside the address line, and those left aside because the name could be read as a person's
although its words are ordinary trade words. With them come the executives the file "People + Business" names for them (uspeople's rule: only a person marked Executive). A company with no state anywhere is left out: nothing would tell it from its namesakes. A name that reads as a private person's stays out.
Prints counts only.   Usage: build_usorgx.py <job> <jobs> | build_usorgx.py test <people file> <organisations file>"""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H, "build_uspeople.py")).read(); i = s.rindex("W = wri" + "ter("); __file__ = os.path.join(H, "build_uspeople.py"); exec(compile(s[:i], "uspeople", "exec"), globals())   # the same reading of the people file, the same rules for names
L_ = os.path.join(H, "..", "leaders"); FIRST = {x.strip().upper() for x in open(os.path.join(L_, "firstnames.txt"), encoding="utf-8")}; COMMON = {x.upper() for x in open(os.path.join(L_, "commonwords.txt"), encoding="utf-8").read().split() if len(x) > 3}
NAMES = {k.upper(): v for k, v in ST.items() if len(k) > 2}; TAIL = re.compile(r"(?i)[,\s]+(?:USA?|U\.S\.A?\.?|UNITED STATES(?: OF AMERICA)?)\s*$"); FULL = re.compile(r"(?:^|,\s*|\s)(" + "|".join(sorted(map(re.escape, NAMES), key=len, reverse=True)) + r")$")
Z3 = "005 NY 006-009 PR 010-027 MA 028-029 RI 030-038 NH 039-049 ME 050-059 VT 060-069 CT 070-089 NJ 100-149 NY 150-196 PA 197-199 DE 200-205 DC 206-219 MD 220-246 VA 247-268 WV 270-289 NC 290-299 SC 300-319 GA 320-349 FL 350-369 AL 370-385 TN 386-397 MS 398-399 GA 400-427 KY 430-459 OH 460-479 IN 480-499 MI 500-528 IA 530-549 WI 550-567 MN 570-577 SD 580-588 ND 590-599 MT 600-629 IL 630-658 MO 660-679 KS 680-693 NE 700-714 LA 716-729 AR 730-749 OK 750-799 TX 800-816 CO 820-831 WY 832-838 ID 840-847 UT 850-865 AZ 870-884 NM 885 TX 889-898 NV 900-961 CA 967-968 HI 970-979 OR 980-994 WA 995-999 AK".split()
ZIP = {f"{k:03d}": Z3[j + 1] for j in range(0, len(Z3), 2) for k in range(int(Z3[j][:3]), int(Z3[j][-3:]) + 1)}
def where(a):   # state, town and postcode out of one written line, or nothing
    a = TAIL.sub("", clean(a).upper().strip(" ,.")); m = re.search(r"^(.*?)[\s,]+([A-Z]{2})[\s,]+(\d{5})-\d{0,4}(?:\s+[A-Z .]+)?$", a)   # Pennsylvania writes the county after the postcode
    if m and m[2] in CODES: t = m[1].split(",")[-1].split(); return m[2], t[-1].title() if t and t[-1].isalpha() and len(t[-1]) > 2 else "", m[3]
    z = re.search(r"[,\s](\d{5})(?:-?\d{4})?$", a); a = a[:z.start()].strip(" ,.") if z else a; z = z[1] if z else ""
    m = re.search(r"(?:^|[,\s])([A-Z]{2})$", a); st_ = m[1] if m and m[1] in CODES and (z or "," in a) else None
    if not st_: m = FULL.search(a); st_ = NAMES[m[1]] if m and (z or "," in a) else None
    if not st_ and z and z[:3] in ZIP and "," in a:   # Illinois writes street, town, county and postcode, and no state
        t = [x.strip() for x in re.sub(r",\s*COOK-NOT IN CITY,\s*OF CHICAGO$|,[^,]*$", "", a).split(",")][-1]; return ZIP[z[:3]], t.title() if re.match(r"[A-Z][A-Z .'-]{2,28}$", t) else "", z
    if not st_: return None
    P_ = [x.strip() for x in a[:m.start(1)].strip(" ,.").split(",") if x.strip() and not re.search(r"\bCOUNTY$", x.strip())]; town = P_[-1] if P_ else ""
    return st_, town.title() if re.match(r"[A-Z][A-Z .'-]{2,28}$", town) and not re.search(r"\b(ST|STREET|AVE|AVENUE|ROAD|RD|BLVD|DRIVE|DR|LANE|LN|SUITE|STE|FLOOR|HWY|BOX)$", town) else "", z
def trade(w): U = [x.upper() for x in w]; return not (U[0] in FIRST or U[-1] in FIRST) and any(x in COMMON for x in U)
W = writer(f"usorgx-v1-{JOB}" if JOBS > 1 else "usorgx-v1"); done, seen = set(), set(); NOW = os.environ.get("USORG_DAY", "2026-03-05"); ev = {"src": "opendata-org", "as_of": NOW, "seen": DAY, "url": "https://opendata.org/data/"}
for l in lines("src/names/usorg/", 2):
    m = re.search(r'"(?:RECORD_ID|bq_id|REL_ANCHOR_KEY)"\s*:\s*"?(\d+)', l)
    if not m or int(m[1]) % JOBS != JOB: continue
    st["organisations read"] += 1; n = int(m[1]); F = flat(json.loads(l.strip().rstrip(","))); names = [clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG")]
    if not names: continue
    nm = next((clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG") and x.get("NAME_TYPE") == "LEGAL"), "") or names[0]; w = norm(nm); s = get(F, "ADDR_STATE").upper(); s = s if s in CODES else ST.get(s, ""); zc = re.sub(r"\D", "", get(F, "ADDR_POSTAL_CODE"))[:5]; town = get(F, "ADDR_CITY").title()
    if get(F, "ADDR_COUNTRY").upper() not in ("", "US", "USA", "UNITED STATES") or not w or len(nm) < 3 or len(nm) > 160: continue
    like = not (firm(nm) or is_org(nm) or LEX.search(" ".join(w))) and (len(w) in (2, 3) or "," in nm) and not re.search(r"\d", nm); had = bool(s)
    if had and not like: continue   # held already
    if not s:
        r = where(get(F, "ADDR_LINE1"))
        if not r: st["no state anywhere: left out"] += 1; continue
        s, town, zc = r
        if not (town or zc): st["state but no town"] += 1
    if like and not trade(w): st["reads as a person's name: left out"] += 1; continue
    b = company_bid("US-ORG", f"{' '.join(w)}|{s}|{zc or town.casefold()}")
    if b in done: st["second copies"] += 1; continue
    done.add(b); web = re.sub(r"^https?://(www\.)*|^(www\.)+|[/?#].*$", "", get(F, "WEBSITE_ADDRESS").lower()); web = web if re.match(r"[a-z0-9-]+(\.[a-z0-9-]+)+$", web) else None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": "US", "region": s, "city": town or None, "postcode": zc or None, "website": web, "identity": "unresolved", "ev": ev})); st["ORGANISATIONS ADDED"] += 1; st["added, state from the address line" if not had else "added, trade name"] += 1
    if n in P: st["ORGANISATIONS NAMED"] += 1
    for who in P.get(n, ()):
        x = person_bid(f"US-ODO:{b}|{' '.join(sorted(norm(who)))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "method": "unresolved_local"})
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Executive (as listed by OpenData.org; not stated to be an owner)", "as_of": NOW, "status": "active", "basis": "source_states", "conf": 0.7, "method": "unresolved_local", "ev": ev}); st["executives written"] += 1
if not TEST and st["ORGANISATIONS ADDED"] < 1_000_000 // JOBS: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
