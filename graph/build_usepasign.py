"""usepasign-v1: the owner or officer who signs for American companies that handle hazardous waste: repair shops, dry cleaners, printers, factories, hospitals, shops (1.6 million sites since 1980). Environmental Protection Agency, RCRAInfo public export,
Site Identification Form 8700-12, renewed every week, a work of the US government: https://rcrapublic.epa.gov/rcra-public-export/ . Three tables: who certified the form (name, title, day), the owners and operators of each site, and the sites.
A person counts only when the title is an owner's or an officer's (president, owner, member, partner, chief, vice president, secretary, treasurer, principal, director, general manager), or when the business's registered operator is a person. The owner of a site alone may be its landlord and is not taken. Environmental staff and consultants are left out.
A company carries the same record number as in usown-v1 (name and state), so they meet. Kept: name, town, state, ZIP code, person, title, day signed. Not kept: street, telephone, e-mail. Prints counts only.   Usage: build_usepasign.py [test]"""
import collections, csv, io, json, os, re, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); PAGE = "https://rcrapublic.epa.gov/rcra-public-export/"; run = json.loads(curl(PAGE + "rest/api/v1/public/export/current/CSV", 120)); TMP = tempfile.mkdtemp(prefix="rcra")
def table(name):
    for f in next(t for t in run["tables"] if t["tableName"] == name)["files"]:
        p = os.path.join(TMP, f["fileName"]); curl("https://s3.amazonaws.com/rcrainfo-ftp/" + f["s3Key"], 1800, p); z = zipfile.ZipFile(p)
        for m in z.namelist():
            R = csv.reader(io.TextIOWrapper(z.open(m), "utf-8", "replace", newline="")); H = {h: i for i, h in enumerate(next(R))}
            for r in R: yield H, r
        z.close(); os.remove(p)
OFFICE = re.compile(r"\b(PRESIDENT|PRES|OWNER|CO OWNER|CEO|C E O|CHIEF (EXECUTIVE|FINANCIAL|OPERATING) OFFICER|CFO|COO|CHAIRMAN|VICE PRES\w*|VP|V P|SECRETARY|TREASURER|MEMBER|PARTNER|PRINCIPAL|PROPRIETOR|DIRECTOR|GENERAL MANAGER|GEN MGR|GM|MANAGING \w+|TRUSTEE)\b")
NOT = re.compile(r"\b(ENVIRONMENTAL|ENVIRONMENT|EHS|EH S|HSE|SAFETY|CONSULTANT|ENGINEER\w*|COMPLIANCE|ASSISTANT|ASST|HAZ\w*|WASTE|TECHNICIAN|SPECIALIST|COORDINATOR|SCIENTIST|FACILITIES|MAINTENANCE|PUBLIC WORKS|REGULATORY|QUALITY|LAB\w*|TO THE|STORE)\b"); OWN = re.compile(r"\b(OWNER|MEMBER|PARTNER|PROPRIETOR|PRINCIPAL)\b")
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|P C|PC|P A|COMPANY|CO|ASSOCIATES|PARTNERS|PARTNERSHIP|HOLDINGS|HOSPITAL|BANK)$|\b(LLC|INC|CORP|LTD)\b"); STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"(19[89]|20[0-4])\d(0[1-9]|1[0-2])([0-2]\d|3[01])", d or "") else None
def human(w):   # "SMITH, JOHN A" or "JOHN A SMITH" -> John A Smith; anything else -> None
    w = clean(w).strip(" ,."); 
    if re.search(r"\d|&|/|\bAND\b", w) or is_org(w) or firm(w): return None
    n = norm(w)
    if not 2 <= len(n) <= 4 or len(max(n, key=len)) < 3: return None
    return person_name(w)
C = {}   # site -> up to three officers who signed, the newest first
for H, r in table("HD_CERTIFICATION"):
    if len(r) < 10: continue
    st["certifications"] += 1; t = " ".join(norm(r[H["CERT TITLE"]]))
    if not OFFICE.search(t) or NOT.search(t): continue
    fn, mi, ln = (clean(r[H[k]]) for k in ("CERT FIRST NAME", "CERT MIDDLE INITIAL", "CERT LAST NAME")); who = clean(f"{fn} {mi} {ln}")
    if len(fn) < 2 or len(ln) < 2 or re.search(r"\d", who) or is_org(who): continue
    st["certifications by an owner or officer"] += 1; d = day(r[H["CERT SIGNED DATE"]]); L = C.setdefault(r[0], []); k = " ".join(sorted(norm(f"{fn} {ln}"))); o = next((x for x in L if x[1] == k), None)
    if o: L.remove(o); d = max(filter(None, (d, o[0])), default=None)
    L.append((d, k, who, clean(r[H["CERT TITLE"]]))); L.sort(key=lambda x: x[0] or "", reverse=True); del L[3:]
print("sites with an owner or officer who signed", len(C), flush=True); O = {}   # site -> [operator firm, owner firm, person who owns, person who operates], each with the day it began and the number of the form
for H, r in table("HD_OWNER_OPERATOR"):
    if len(r) < 10: continue
    st["owner and operator lines"] += 1
    if r[H["OWNER OPERATOR TYPE"]] != "P" or clean(r[H["DATE ENDED CURRENT"]]) or r[H["OWNER OPERATOR INDICATOR"]] not in ("CO", "CP"): continue
    nm = clean(r[H["OWNER OPERATOR NAME"]]).strip(" ,."); n = norm(nm); f = bool(FORM.search(" ".join(n))) or firm(nm)
    if not n: continue
    w = None if f else human(nm)
    if not f and not w: continue
    i = {("CP", True): 0, ("CO", True): 1, ("CO", False): 2, ("CP", False): 3}[(r[H["OWNER OPERATOR INDICATOR"]], f)]
    if f and r[0] not in C: continue   # a firm without anybody named behind it adds nothing here
    k = (day(r[H["DATE BECAME CURRENT"]]) or "", int(r[H["SEQ NUMBER"]] or 0) if r[H["SEQ NUMBER"]].isdigit() else 0); x = O.setdefault(r[0], [None] * 4)
    if x[i] is None or k >= x[i][0]: x[i] = (k, nm if f else w)
print("sites with an owner or operator of use", len(O), flush=True); CO, P, SH = {}, {}, {}
def company(nm, town, s, z, d, act):
    w = " ".join(norm(nm)); k = (w, s); o = CO.setdefault(k, {"n": nm, "seen": collections.Counter(), "a": d, "b": d, "act": act}); o["seen"][(town, z)] += 1
    if d: o["a"] = min(filter(None, (o["a"], d))); o["b"] = max(filter(None, (o["b"], d)))
    return k
def person(k, who, kind, role, d):
    w = " ".join(sorted(norm(who))); q = P.setdefault((k, w), [who, kind, role, d, d])
    if d: q[3] = min(filter(None, (q[3], d))); q[4] = max(filter(None, (q[4], d)))
shown = 0
for H, r in table("HD_REPORTING"):
    if not shown: shown = 1; NAME = next(h for h in H if "HANDLER NAME" in h); TOWN = next(h for h in H if "LOCATION CITY" in h); STA = next(h for h in H if "LOCATION STATE" in h); ZIP = next(h for h in H if "LOCATION ZIP" in h)
    st["sites"] += 1; h = r[0]
    if h not in C and h not in O: continue
    nm, s, town, z = clean(r[H[NAME]]).strip(" ,."), clean(r[H[STA]]).upper()[:2], clean(r[H[TOWN]]).title(), re.sub(r"\D", "", r[H[ZIP]])[:5]
    if s not in STATES or len(nm) < 3: continue
    x = O.get(h) or [None] * 4; own = bool(FORM.search(" ".join(norm(nm)))) or firm(nm); f = x[0][1] if x[0] else nm if own else x[1][1] if x[1] else None
    if f and len(norm(f)) > 1:
        for d, _, who, title in C.get(h, []): k = company(f, town, s, z, d, "Handles hazardous waste (site registered with the Environmental Protection Agency)"); o_ = bool(OWN.search(" ".join(norm(title)))); person(k, who, "controls" if o_ else "officer_of", title.capitalize()[:60] + (" (share not stated)" if o_ else ""), d)
    elif not own:   # a shop: its owner or operator is a person, or somebody signs as its owner
        W_ = {}
        for d, _, who, title in C.get(h, []): W_[" ".join(sorted(norm(who)))] = (who, title.capitalize()[:60], d, bool(OWN.search(" ".join(norm(title)))))
        for i, role in ((3, "Operator of the business, as registered with the authority"),):   # the owner of the site alone may be the landlord: not taken
            if x[i] and " ".join(sorted(norm(x[i][1]))) not in W_: W_[" ".join(sorted(norm(x[i][1])))] = (x[i][1], role, x[i][0][0] or None, True)
        W_ = {k: v for k, v in W_.items() if set(norm(nm)) - set(k.split())}
        if W_: SH[h] = (nm, town, s, z, W_)
W = writer("usepasign-v1"); ev = lambda d: no({"src": "us-epa-rcra-signers", "as_of": d, "seen": DAY, "url": PAGE}); OLD = f"{int(DAY[:4]) - 8}"; by = collections.defaultdict(list)
SP = collections.defaultdict(lambda: [set(), set()])   # a name with "owners" in more than three states, or more than six of them, is a brand with local operators, not one company: those owners are left out
for (k, w), q in P.items():
    if q[1] == "controls": SP[k[0]][0].add(k[1]); SP[k[0]][1].add(w)
BRAND = {n for n, (a, b) in SP.items() if len(a) > 3 or len(b) > 6}; st["names with too many owners to be one company"] = len(BRAND)
for (k, w), q in P.items():
    if q[1] == "controls" and k[0] in BRAND: st["owners left out for that"] += 1; continue
    by[k].append((q[4] or "", w, q))
for k, L in by.items():
    o = CO[k]; b = company_bid("US-LOCAL-RECORD", f"{k[0]}|{k[1]}"); town, z = o["seen"].most_common(1)[0][0]; old = not o["b"] or o["b"] < OLD
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "country": "US", "region": k[1], "city": town, "postcode": z, "activity": o["act"], "historic": old or None, "status": f"Known on {o['b']}, not confirmed since" if old and o["b"] else None, "first_seen": o["a"], "ev": ev(o["b"])})); st["companies with an owner or officer"] += 1; st["of these, signed in the last eight years"] += not old
    for _, w, (who, kind, role, a, z_) in sorted(L, reverse=True, key=lambda t: t[0])[:12]:
        x = person_bid(f"US-LOCAL-RECORD:{k[0]}|{k[1]}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); past = not z_ or z_ < OLD
        link(W, {"from": x, "to": b, "type": kind, "role": role, "from_date": a, "as_of": z_, "status": "historic" if past else "active", "basis": "source_states", "conf": 0.6 if kind == "controls" else 0.5, "method": "unresolved_local", "ev": ev(z_)}); st[kind] += 1
for h, (nm, town, s, z, W_) in SH.items():
    b = company_bid("US-EPA-SITE", h); d = max(filter(None, (v[2] for v in W_.values())), default=None); old = not d or d < OLD; W.put("entities", b, no({"bid": b, "kind": "company", "one_person": len(W_) == 1 or None, "name": nm, "ids": [f"US-EPA-SITE:{h}"], "country": "US", "region": s, "city": town, "postcode": z, "activity": "Handles hazardous waste (site registered with the Environmental Protection Agency)", "historic": old or None, "ev": ev(d)})); W.put("ids", b, {"id": f"US-EPA-SITE:{h}", "bid": b, "method": "official_id"}); st["shops with their owner"] += 1; st["shops, day within eight years"] += not old
    for w, (who, role, d1, own) in W_.items(): x = person_bid(f"US-EPA-SITE:{h}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); link(W, {"from": x, "to": b, "type": "controls" if own else "officer_of", "role": role, "as_of": d1, "status": "historic" if not d1 or d1 < OLD else "active", "basis": "source_states", "conf": 0.6, "method": "unresolved_local", "ev": ev(d1)})
if not TEST and st["companies with an owner or officer"] < 60_000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
