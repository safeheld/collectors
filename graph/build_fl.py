"""fl-v1: every company on Florida's register, open and closed, with its officers and members (Department of State, Division of Corporations: the quarterly file it gives away for anybody to use, https://dos.fl.gov/sunbiz/other-services/data-downloads/ ,
layout https://dos.sunbiz.org/data-definitions/cor.html : 1,440 characters a company, up to six people each).
Kept: number, name, kind, status, state it was formed in, town and ZIP code, day of filing, last yearly report, and each officer's name and office. A member of a limited liability company owns part of it: "managing member" and
"authorized member" are written as owners, share not stated. Not kept: any street, any officer's address, the registered agent, the federal tax number. Prints counts only.
The state asks for its public sign-in; the job takes it from this project's own secrets (FL_USER, FL_PASS), where the owner of the project typed it.
Usage: build_fl.py <folder with cordata0.txt to cordata9.txt or cordata.zip> [test]"""
import collections, glob, io, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
st = collections.Counter(); D = ARGS[0]; url = "https://dos.fl.gov/sunbiz/other-services/data-downloads/"; seen_day = os.environ.get("FL_DAY") or DAY; ev = {"src": "us-fl-sos", "seen": seen_day, "url": url}
KIND = {"DOMP": "Corporation", "DOMNP": "Non-profit corporation", "FORP": "Corporation formed elsewhere, registered in Florida", "FORNP": "Non-profit corporation formed elsewhere, registered in Florida", "DOMLP": "Limited partnership", "FORLP": "Limited partnership formed elsewhere, registered in Florida",
        "FLAL": "Limited liability company", "FORL": "Limited liability company formed elsewhere, registered in Florida", "NPREG": "Non-profit registration", "TRUST": "Declaration of trust"}
ROLE = {"P": "President", "V": "Vice president", "VP": "Vice president", "S": "Secretary", "T": "Treasurer", "D": "Director", "C": "Chair", "CH": "Chair", "CEO": "Chief executive", "CFO": "Chief financial officer", "COO": "Chief operating officer", "MGR": "Manager", "MNGR": "Manager", "MG": "Manager", "MGRM": "Managing member (owner, share not stated)",
        "AMBR": "Authorised member (owner, share not stated)", "MBR": "Member (owner, share not stated)", "MEMB": "Member (owner, share not stated)", "MEM": "Member (owner, share not stated)", "AR": "Authorised representative", "AP": "Authorised person", "AUTH": "Authorised person", "GP": "General partner (owner, share not stated)", "G": "General partner (owner, share not stated)", "LP": "Limited partner", "TR": "Trustee", "OWNR": "Owner", "SEC": "Secretary", "TREA": "Treasurer", "PRES": "President", "DIR": "Director", "PD": "President and director", "PST": "President, secretary and treasurer", "ST": "Secretary and treasurer", "VPD": "Vice president and director", "DP": "Director and president", "PSTD": "President, secretary, treasurer and director", "PTD": "President, treasurer and director", "VD": "Vice president and director", "SD": "Secretary and director", "TD": "Treasurer and director", "STD": "Secretary, treasurer and director"}
OWNS = {"MGRM", "AMBR", "MBR", "MEMB", "MEM", "GP", "G", "OWNR"}
def role(t, llc):
    t = t.strip().upper().replace(".", "").replace("/", "")
    if t in ROLE: return ROLE[t], t in OWNS and (llc or t in ("GP", "G", "OWNR"))
    L = [ROLE[c] for c in t if c in "PVSTDC"] if t and not set(t) - set("PVSTDC") else []
    return (", ".join(dict.fromkeys(L)).capitalize().replace("vice president", "vice president") if L else "Officer"), False
def person(n):   # "SMITH               JOHN          A" : last name, first name, middle, each in its own column
    p = [x for x in (n[:20].strip(), n[20:34].strip(), n[34:].strip()) if x] if re.search(r"\S\s{2,}\S", n) else None
    if p and len(p) > 1: return " ".join(p[1:] + p[:1]).title()
    a, c, b = n.partition(","); return clean(f"{b} {a}" if c and b.strip() else n).title()
day = lambda x: f"{x[4:8]}-{x[:2]}-{x[2:4]}" if re.match(r"(0[1-9]|1[0-2])[0-3]\d(19|20)\d\d$", x) else f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.match(r"(18|19|20)\d\d(0[1-9]|1[0-2])[0-3]\d$", x) else None
def files():
    z = glob.glob(D + "/*.zip")
    for f in z:
        y = zipfile.ZipFile(f)
        for n in sorted(y.namelist()):
            if n.lower().endswith(".txt"): 
                try: b = y.open(n)
                except NotImplementedError:   # the state packs with "deflate64", which only the unzip program opens
                    import subprocess; b = subprocess.Popen(["unzip", "-p", f, n], stdout=subprocess.PIPE).stdout
                yield n, io.TextIOWrapper(b, encoding="latin-1", newline="")
    if not z:
        for f in sorted(glob.glob(D + "/*.txt")): yield f, open(f, encoding="latin-1", newline="")
W = writer("fl-v1"); have = set()
for name, h in files():
    for l in h:
        l = l.rstrip("\r\n")
        if len(l) < 220: st["short lines"] += bool(l.strip()); continue
        l = l.ljust(1440); num, nm, kind = l[0:12].strip(), clean(l[12:204]), l[205:220].strip()
        if kind == "AGENT" or not num or len(nm) < 2: st["not a company"] += 1; continue
        if num in have: st["seen twice"] += 1; continue
        have.add(num); b = company_bid("US-FL", num); live = l[204] == "A"; llc = kind in ("FLAL", "FORL"); st["companies"] += 1; st["open" if live else "closed"] += 1
        home = clean(l[503:505]).upper(); rep = max((y for y in (l[505:509], l[518:522], l[531:535]) if re.match(r"(19|20)\d\d$", y)), default=None); c = clean(l[344:346]).upper()
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"US-FL:{num}"], "country": "US", "region": "FL", "state": clean(l[332:334]).upper() or None, "city": clean(l[304:332]).title() or None, "postcode": re.sub(r"\D", "", l[334:344])[:5] or None, "legal_form": KIND.get(kind, kind or None),
            "status": "Active" if live else "Inactive", "founded": day(l[472:480]), "formed_in": home if kind.startswith("FOR") and re.match(r"[A-Z]{2}$", home) else "FL", "last_report_year": rep, "ev": ev})); W.put("ids", b, {"id": f"US-FL:{num}", "bid": b, "method": "official_id"})
        got = {}
        for k in range(6):
            o = 668 + 128 * k; t, ty, n = l[o:o + 4], l[o + 4], l[o + 5:o + 47]
            if len(n.strip()) < 3: continue
            r, own = role(t, llc)
            if ty == "C" or is_org(n) and not re.search(r"\S\s{2,}\S", n): x, meth = foreign.bid("US", None, clean(n))[0], "country+name"; rec = {"bid": x, "kind": "company", "name": clean(n), "country": "US", "identity": "unresolved", "ev": ev}
            else: w = person(n); x, meth = person_bid(f"US-FL-LOCAL:{num}|{' '.join(sorted(norm(w)))}"), "unresolved_local"; rec = {"bid": x, "kind": "person", "name": w, "method": meth}
            q = got.setdefault(x, [rec, [], False, meth]); q[1].append(r); q[2] = q[2] or own
        for x, (rec, R, own, meth) in got.items():
            W.put("entities", x, rec); st["people" if x[:2] == "pe" else "firms as officers"] += 1; s = "active" if live else "ended"; st["owners named"] += own; w = "; ".join(dict.fromkeys(R))
            link(W, {"from": x, "to": b, "type": "controls" if own else "officer_of", "role": w, "status": s, "as_of": seen_day, "basis": "source_states", "conf": 0.9, "method": meth, "ev": ev})
    print(name[-20:], dict(st), flush=True)
if not TEST and st["companies"] < 5_000_000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
