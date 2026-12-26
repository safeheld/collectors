"""fcc-v1: every company that holds a radio licence in the United States, who signed for it and who owns it, from the Federal Communications Commission's licence files (US government work, public domain, whole files new every week:
https://www.fcc.gov/uls/transactions/daily-weekly). Microwave, land mobile, paging, cellular, broadcast auxiliary, aircraft, ship, coast and auctioned licences; the amateur, family radio and personal operator files are not read. Kept: firm, the
Commission's own number for it (FRN), town, state, ZIP code, kind of firm, how many licences are in force, first grant, the officer who signed and his title, the owner where the file names one. Not kept: people who hold a licence in their own name,
street, telephone, e-mail, contact persons. Prints counts only.   Usage: build_fcc.py [test]"""
import collections, io, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; from firmname import firm; import foreign
st = collections.Counter(); CO, S, OWN = {}, {}, {}; U = "https://data.fcc.gov/download/pub/uls/complete/l_{}.zip"; FILES = ["LMpriv", "micro", "LMcomm", "market", "cell", "paging", "LMbcast", "mdsitfs", "coast", "ship", "aircr"]
KIND = {"C": "Corporation", "L": "Limited liability company", "D": "General partnership", "E": "Limited partnership", "F": "Limited liability partnership", "P": "Partnership", "J": "Joint venture", "N": "Non-profit organisation", "U": "Association", "O": "Consortium"}
TITLE = re.compile(r"\b(PRESIDENT|CEO|CHIEF|CHAIR\w*|DIRECTOR|SECRETARY|TREASURER|MEMBER|PARTNER|OWNER|PRINCIPAL|MANAGER|OFFICER|CFO|COO|VP|PROPRIETOR|TRUSTEE|COUNSEL)\b", re.I)
def day(s): m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s or ""); return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else None
def lines(z, n):
    if n in z.namelist():
        with z.open(n) as f:
            for l in io.TextIOWrapper(f, "latin-1", newline="\n"): yield l.rstrip("\r\n").split("|")
for name in FILES[1:3] if TEST else FILES:
    f = f"/tmp/fcc_{name}.zip"
    if not (TEST and os.path.exists(f)): curl(U.format(name), 3000, to=f)
    z = zipfile.ZipFile(f); H = {}
    for a in lines(z, "HD.dat"):
        if len(a) > 34: H[a[1]] = (a[5], day(a[7]), clean(" ".join((a[30], a[31], a[32], a[33]))), clean(a[34]), day(a[42]) if len(a) > 42 else None)
    if len(H) < 1000: raise SystemExit(f"{name}: the file has changed: nothing written")
    who = {}
    for a in lines(z, "EN.dat"):
        if len(a) < 24: continue
        nm, frn, kind = clean(a[7]).strip(' ,"'), re.sub(r"\D", "", a[22]), a[23]
        if a[5] == "L":
            st["licences"] += 1
            if kind in ("I", "B", "G", "M", "R", "T") or not nm or kind not in KIND and not firm(nm) and not is_org(nm): st["held by a person or a public body, left out"] += 1; continue
            k = frn if len(frn) == 10 else None; k = k or "N|" + " ".join(norm(nm)) + "|" + a[17].upper()[:2]; h = H.get(a[1]); who[a[1]] = k
            o = CO.get(k) or CO.setdefault(k, [nm, clean(a[16]).title(), a[17].upper()[:2], re.sub(r"\D", "", a[18])[:5], KIND.get(kind), 0, None, None]); st["companies' licences"] += 1
            if not h: continue
            o[5] += h[0] == "A"; o[6] = min(filter(None, (o[6], h[1])), default=None)
            if (h[4] or "") > (o[7] or ""): o[:4] = [nm, clean(a[16]).title(), a[17].upper()[:2], re.sub(r"\D", "", a[18])[:5]]; o[7] = h[4]
            if len(norm(h[2])) > 1 and TITLE.search(h[3]) and not re.search(r"\d", h[2]):
                q = (k, " ".join(sorted(norm(h[2])))); p = S.get(q)
                if p is None: S[q] = [h[2], h[3], h[4] or h[1], h[4] or h[1]]
                else: d = h[4] or h[1]; p[1] = h[3] if (d or "") > (p[3] or "") else p[1]; p[2] = min(filter(None, (p[2], d)), default=None); p[3] = max(filter(None, (p[3], d)), default=None)
    for a in lines(z, "EN.dat"):
        if len(a) > 23 and a[5] == "O" and a[1] in who:
            nm = clean(a[7]).strip(' ,"') or clean(" ".join((a[8], a[9], a[10]))); st["owners named"] += 1
            if len(nm) > 4 and " ".join(norm(nm)) != " ".join(norm(CO[who[a[1]]][0])): OWN[(who[a[1]], " ".join(norm(nm)))] = (nm, a[23], (H.get(a[1]) or (None,) * 5)[4])
    print(name, len(CO), "companies", len(S), "people who signed", len(OWN), "owners", flush=True); TEST or os.remove(f)
W = writer("fcc-v1"); ev = lambda d: no({"src": "us-fcc", "as_of": d, "seen": DAY, "url": "https://wireless2.fcc.gov/UlsApp/UlsSearch/searchLicense.jsp"}); B = {}
for k, (nm, town, s, z_, kind, live, a, b) in CO.items():
    x = B[k] = company_bid("US-FCC", k); i = f"US-FRN:{k}" if k.isdigit() else None
    W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "ids": [i] if i else None, "country": "US", "region": s if len(s) == 2 else None, "city": town, "postcode": z_ if len(z_) == 5 and z_ != "00000" else None, "legal_form": kind, "activity": f"Holds {live} radio licence{'s' if live != 1 else ''} in force" if live else "Held radio licences, none in force",
        "historic": None if live else True, "status": None if live else f"Known on {b or a}, not confirmed since" if b or a else None, "first_seen": a, "ev": ev(b)})); st["companies"] += 1; st["with a licence in force"] += bool(live)
    if i: W.put("ids", x, {"id": i, "bid": x, "method": "official_id"})
by = collections.defaultdict(list)
for (k, w), p in S.items(): by[k].append((p[3] or "", w, p))
OLD = f"{int(DAY[:4]) - 8}"
for k, L in by.items():
    for _, w, (who, title, a, b) in sorted(L, key=lambda t: t[0], reverse=True)[:12]:
        x = person_bid(f"US-FCC-LOCAL:{k}|{w}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); old = bool(b) and b < OLD
        link(W, {"from": x, "to": B[k], "type": "officer_of", "role": f"{title[:60]} (signed for the company's radio licence)", "from_date": a, "as_of": b, "status": "historic" if old else "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev(b)}); st["people who signed"] += 1
    st["companies with somebody who signed"] += 1
for (k, w), (nm, kind, d) in OWN.items():
    if kind == "I" or not is_org(nm) and not firm(nm):
        if len(norm(nm)) < 2: continue
        x = person_bid(f"US-FCC-LOCAL:{k}|{' '.join(sorted(norm(nm)))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm.title() if nm.isupper() else nm, "method": "unresolved_local"}); m = "unresolved_local"
    else: x = foreign.bid("US", None, nm)[0]; W.put("entities", x, {"bid": x, "kind": "company", "name": nm, "country": "US", "identity": "unresolved", "ev": ev(d)}); m = "country+name"
    link(W, {"from": x, "to": B[k], "type": "controls", "role": "Owner of the licence holder (share not stated)", "as_of": d, "status": "active", "basis": "source_states", "conf": 0.7, "method": m, "ev": ev(d)}); st["owners"] += 1
if not TEST and (st["companies"] < 200_000 or st["people who signed"] < 50_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
