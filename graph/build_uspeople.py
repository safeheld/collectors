"""uspeople-v1-<job>: the executives of American organisations, from OpenData.org's free file "People + Business" (101.5m people tied to the organisations of its other file, usorg-v1; Community Data License Agreement Permissive 2.0). Only a person the file marks as an executive is kept, with the organisation, never an ordinary employee.
The file says "executive", not owner, and each link says so. Both files are read from our own storage (src/names/uspeople/ and src/names/usorg/); a person meets an organisation by the file's own number for it, and the organisation carries the same record as in usorg-v1. Kept: the person's name and the word executive. Not kept: the LinkedIn address, or where he lives.
Each of the machines takes the organisations whose number falls to it. Prints counts only.   Usage: build_uspeople.py <job> <jobs> | build_uspeople.py test <people file> <organisations file>"""
import collections, io, json, os, re, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); from readkit import *
from usperson import person
s = open(os.path.join(H, "build_usorg.py")).read(); a, b = s.index("class Parts"), s.index("def lines():"); exec(compile("import io\n" + s[a:b], "parts", "exec"), globals()); a, b = s.index("def flat(r):"), s.index("W = writer("); exec(compile("import re\n" + s[a:b], "usorg", "exec"), globals())
from firmname import firm; from states import ST
CODES = set(ST.values()) | {"PR", "GU", "VI", "AS", "MP"}; JOB, JOBS = (0, 1) if TEST else (int(ARGS[0]), int(ARGS[1])); st = collections.Counter()
def lines(folder, n):
    if TEST: yield from open(ARGS[n], encoding="utf-8", errors="replace"); return
    k = sorted(store.ls(folder)); print(folder, "pieces", len(k), "bytes", sum(x for _, x in k), flush=True)
    if not k: raise SystemExit("not in storage yet: nothing written")
    z = zipfile.ZipFile(io.BufferedReader(Parts(k), 1 << 22))
    for m in sorted(m for m in z.namelist() if re.search(r"\.(jsonl?|ndjson|txt|csv)$", m, re.I)):
        with z.open(m) as f: yield from io.TextIOWrapper(f, "utf-8", "replace")
get = lambda F, *K: next((clean(x[k]) for k in K for x in F if x.get(k) not in (None, "")), "")
EXEC = re.compile(r"(?i)^(1|true|yes|executive|exec.*|principal|owner|officer|director|ceo|president)$"); P = {}   # organisation's number -> up to four executives
for l in lines("src/names/uspeople/", 1):
    l = l.strip().rstrip(",")
    if not l.startswith("{"): continue
    r = json.loads(l); st["people"] += 1; F = flat(r); o = get(F, "bq_id", "REL_POINTER_KEY")
    if not o.isdigit(): st["no organisation"] += 1; continue
    x = get(F, "bq_person_business_executive_indicator", "EXECUTIVE_INDICATOR", "REL_POINTER_ROLE"); st["marked " + x[:20]] += 1
    if not EXEC.match(x): continue
    st["executives"] += 1; o = int(o)
    if o % JOBS != JOB: continue
    f, m, g = get(F, "bq_person_business_first_name", "NAME_FIRST"), get(F, "bq_person_business_middle_name", "NAME_MIDDLE"), get(F, "bq_person_business_last_name", "NAME_LAST")
    nm = person(f, m, g) if f and g else person(get(F, "bq_person_business_name", "NAME_FULL") or "-")
    if not nm: st["no usable name"] += 1; continue
    L = P.setdefault(o, [])
    if len(L) < 4 and nm not in L: L.append(nm)
print("people read", dict(st), "organisations with an executive for this machine", len(P), flush=True)
W = writer(f"uspeople-v1-{JOB}" if JOBS > 1 else "uspeople-v1"); done = set(); ev = {"src": "opendata-org", "as_of": os.environ.get("USORG_DAY", "2026-03-05"), "seen": DAY, "url": "https://opendata.org/data/"}
for l in lines("src/names/usorg/", 2):
    l = l.strip().rstrip(",")
    if not l.startswith("{"): continue
    m = re.search(r'"(?:RECORD_ID|bq_id|REL_ANCHOR_KEY)"\s*:\s*"?(\d+)', l)
    if not m or int(m[1]) not in P: continue
    F = flat(json.loads(l)); names = [clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG")]
    if not names: continue
    nm = next((clean(x["NAME_ORG"]) for x in F if x.get("NAME_ORG") and x.get("NAME_TYPE") == "LEGAL"), "") or names[0]; w = norm(nm); s = get(F, "ADDR_STATE").upper(); s = s if s in CODES else ST.get(s, ""); zc = re.sub(r"\D", "", get(F, "ADDR_POSTAL_CODE"))[:5]; town = get(F, "ADDR_CITY").title()   # the same words and the same record number as build_usorg.py
    if not s or not w or len(nm) < 3 or len(nm) > 160: st["organisation left out"] += 1; continue
    if not (firm(nm) or is_org(nm) or LEX.search(" ".join(w))) and (len(w) in (2, 3) or "," in nm) and not re.search(r"\d", nm): st["organisation left out: may be a person's name"] += 1; continue
    b = company_bid("US-ORG", f"{' '.join(w)}|{s}|{zc or town.casefold()}"); st["organisations met"] += 1
    if b not in done: done.add(b); st["ORGANISATIONS NAMED"] += 1
    for who in P[int(m[1])]:
        x = person_bid(f"US-ODO:{b}|{' '.join(sorted(norm(who)))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "country": "US", "method": "unresolved_local"})
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Executive (as listed by OpenData.org; not stated to be an owner)", "as_of": ev["as_of"], "status": "active", "basis": "source_states", "conf": 0.7, "method": "unresolved_local", "ev": ev}); st["executives written"] += 1
if not TEST and st["ORGANISATIONS NAMED"] < 200_000 // JOBS: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
