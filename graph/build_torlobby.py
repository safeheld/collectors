"""torlobby-v1: who heads the companies and trade bodies that lobby the City of Toronto (developers, landlords, retailers, builders: many of them small and private), who stands above them, and who controls the clients of hired lobbyists:
the Lobbyist Registry of the City, one zip with two XML files (active and closed registrations), renewed daily: https://open.toronto.ca/dataset/lobbyist-registry/ . A business that lobbies through its own staff is registered by a senior officer of it.
Licence: Open Government Licence - Toronto (https://open.toronto.ca/open-data-licence/): use "including for commercial purposes", source to be named; it leaves out "Personal Information" as Ontario's municipal privacy Act defines it, and the
regulator says that Act does not count a name and title in a business capacity (sections 2(2.1), 2(2.2): https://www.ipc.on.ca , bulletin on personal information).
Kept: business, trade name, town; the registrant with title (today's, where the registration is active) and other senior officers by the date they last lobbied; parent, subsidiary, controlling firm or person. Not kept: addresses, telephone, staff lobbyists, hired lobbyists, public office holders, meetings, earlier public posts, the town of a sole proprietor.
Prints counts only.   Usage: build_torlobby.py [zip] [test] [controllers]   (controllers = also the private people named as controlling a client; ask the lawyer first)"""
import collections, io, os, re, sys, zipfile
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import dated
import foreign, leibid, leinames; from legalname import legal; from whoiswhat import firm as firmlike; from titles_en import role
OWN = "controllers" in ARGS; ARGS[:] = [a for a in ARGS if a != "controllers"]   # the private people named as controlling a client: only when asked for
st = collections.Counter(); CK = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show?id=lobbyist-registry"; PAGE = "https://open.toronto.ca/dataset/lobbyist-registry/"
def fetch():
    import json; L = [r["url"] for r in json.loads(curl(CK, 60))["result"]["resources"] if r["url"].lower().endswith(".zip") and "activity" in (r["name"] + r["url"]).lower()]
    if len(L) != 1: raise SystemExit(f"the city's catalogue lists {len(L)} files where one is expected: nothing written")
    return curl(L[0], 900)
Z = zipfile.ZipFile(io.BytesIO(open(ARGS[0], "rb").read() if ARGS else fetch())); F = {k: [n for n in Z.namelist() if k in n.lower()] for k in ("active", "closed")}
if any(len(v) != 1 for v in F.values()): raise SystemExit(f"files in the zip have changed, nothing written: {Z.namelist()}")
t = lambda e, k: clean(e.findtext(k) or "") if e is not None else ""; day = lambda s: s[:10] if re.match(r"(19|20)\d\d-\d\d-\d\d", s) else ""; key = lambda s: " ".join(norm(s))
LAND = {"canada": "CA", "ca": "CA", "": "CA", "united states": "US", "usa": "US", "us": "US", "united states of america": "US"}
ORG, MEN, TIES = {}, {}, {}
def org(name, d, live, **more):
    k = key(name)
    if len(k) < 3: return None
    o = ORG.setdefault(k, {"d": "", "live": False, "home": None}); o["live"] |= live
    if d >= o["d"] or not o.get("name"): o.update({"d": max(d, o["d"]), "name": name, **{a: b for a, b in more.items() if b}})
    return k
def tie(a, b, kind, d, live):
    if a and b and a != b: x = TIES.setdefault((a, b, kind), {"d": "", "live": False}); x["d"] = max(x["d"], d); x["live"] |= live
def man(k, first, last, title, d, d0, live):
    if not (k and first and last and title): return
    m = MEN.setdefault((k, key(f"{first} {last}")), {"n": f"{first} {last}", "from": d0 or d, "d": "", "t": title, "live": False}); m["from"] = min(m["from"], d0 or d); m["live"] |= live
    if d >= m["d"]: m["d"], m["t"] = d, title
for which in ("closed", "active"):
    live = which == "active"
    with Z.open(F[which][0]) as f:
        for _, e in ET.iterparse(f):
            if e.tag != "SM": continue
            R = e.find("Registrant"); st[f"registrations, {which}"] += 1; house = t(e, "Type") == "In-house"; ds = [x for x in (day(t(e, "EffectiveDate")), day(t(R, "EffectiveDate"))) if x]; d = min(ds) if ds else ""; d0 = day(t(e, "InitialApprovalDate"))
            if not d or t(R, "Status") == "Not Accepted": st["left out: not accepted, or without a date"] += 1; e.clear(); continue
            if house:
                own = [x for x in e.iter("Firm") if t(x, "Type") == "In-house"]
                if len(own) == 1:
                    x = own[0]; sole = t(x, "BusinessType") == "Sole Proprietor"; k = org(t(x, "Name"), d, live, home=LAND.get(t(x, "BusinessAddress/Country").lower(), "??"), town="" if sole else t(x, "BusinessAddress/City").title(), trade=t(x, "TradeName"), kind=t(x, "BusinessType"))
                    staff = {key(t(c, "LobbyistFirstName") + " " + t(c, "LobbyistLastName")) for c in e.iter("Communication") if t(c, "LobbyistType") == "In-House Lobbyist"}
                    if key(t(R, "FirstName") + " " + t(R, "LastName")) in staff and role(t(R, "PositionTitle"), "") == "": st["registered by a member of staff, not named"] += 1
                    else: man(k, t(R, "FirstName"), t(R, "LastName"), t(R, "PositionTitle"), d, d0, live)
                    for c in e.iter("Communication"):
                        if t(c, "LobbyistType") != "Sr. Officer" or key(t(c, "LobbyistFirstName") + " " + t(c, "LobbyistLastName")) == key(t(R, "FirstName") + " " + t(R, "LastName")): continue
                        cd = day(t(c, "CommunicationDate"))   # everybody who ever lobbied under the registration stays listed: dated by the person's own last contact, never "today"
                        if cd and cd <= DAY: man(k, t(c, "LobbyistFirstName"), t(c, "LobbyistLastName"), t(c, "LobbyistPositionTitle"), cd, cd, False)
                        else: st["senior officers listed without a date, left out"] += 1
                    near = [(t(y, "Type"), t(y, "Name")) for y in e.iter("Firm")]
                else: k, near = None, []
            else:
                B = [(t(y, "Type"), t(y, "Name")) for y in e.iter("BENEFICIARY")]; C = [n for y, n in B if y == "Client"]; k = org(C[0], d, live, client=True) if len(C) == 1 and firmlike(C[0]) else None; near = B
            for y, n in near:
                kind = "up" if y in ("Parent", "Parent company") else "down" if y in ("Subsidiary", "Subsidiary company") else "rule" if y in ("Controlling Interest", "Controlling interest holder", "Person with Significant Control") else None
                if not k or not kind or len(n) < 4: continue
                if firmlike(n) or legal("CA", n)[1]: tie(k, org(n, d, live), kind, d, live)
                elif kind == "rule" and person_name(n) and not OWN: st["private people named as controlling a client, left out"] += 1
                elif kind == "rule" and person_name(n): tie(k, "P:" + re.sub(r"^(?:mrs?|ms|dr)\.? ", "", n, flags=re.I), kind, d, live)
                else: st["parents or subsidiaries whose name is not a firm's, left out"] += 1
            e.clear()
keep = {k for k, _ in MEN} | {x for a, b, _ in TIES for x in (a, b) if not x.startswith("P:")}; ORG = {k: o for k, o in ORG.items() if k in keep}; st["organisations"] = len(ORG)
if not TEST and (len(ORG) < 2500 or st["registrations, active"] < 1000): raise SystemExit(f"too few: {dict(st)}: nothing written")
HOLD = ("CA", "US", "GB", "FR", "NL", "DE", "JP", "LU", "IE", "CH", "AU", "KR", "SE", "ES", "IT")
N = leinames.load({(c, o["name"]) for o in ORG.values() for c in ([o["home"]] if o["home"] in ("CA", "US") else HOLD)}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("torlobby-v1"); seen = set(); BID = {}; HOW = {}
for k, o in sorted(ORG.items()):
    ev = {"src": "ca-toronto-lobby", "seen": DAY, "as_of": o["d"], "url": PAGE}; home = o["home"]; own = home in ("CA", "US")
    H = [h for c in ((home,) if own else HOLD) if (h := N.find(c, o["name"]))]
    if H and len({h[0] for h in H}) == 1: BID[k], HOW[k] = of(H[0][0]), ("country+legal_name_unique", H[0][2]); st["joined to an LEI"] += 1; continue
    b = foreign.bid(home if own else None, None, o["name"])[0]; BID[k], HOW[k] = b, ("country+name" if own else "name_only", .8 if own else .6)
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": o["name"], "country": home if own else None, "town": o.get("town"), "trade_name": o.get("trade") if o.get("trade") and key(o["trade"]) != k else None, "identity": "unresolved", "note": "Registered to lobby the City of Toronto" if own else None, "ev": ev}))
named = set(); live = set()
for (k, q), m in sorted(MEN.items()):
    ev = {"src": "ca-toronto-lobby", "seen": DAY, "as_of": m["d"], "url": PAGE}; x = person_bid(f"CA-TOR-LOBBY-LOCAL:{k}|{q}")
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": m["n"], "method": "unresolved_local", "ev": ev}); st["people"] += 1
    r = role(m["t"], "Officer"); st["senior officers now" if m["live"] else "senior officers, as last stated"] += 1; st[f"{r}, now"] += m["live"]; named.add(k); live |= {k} if m["live"] else set()
    link(W, {"from": x, "to": BID[k], "type": "officer_of", "role": r, "role_local": m["t"], "first_reported": m["from"], "as_of": m["d"], "status": "active" if m["live"] else dated.WORD, "basis": "source_states", "conf": .95, "method": "unresolved_local", "ev": ev})
for (a, b, kind), v in sorted(TIES.items()):
    ev = {"src": "ca-toronto-lobby", "seen": DAY, "as_of": v["d"], "url": PAGE}; s = "active" if v["live"] else dated.WORD
    if b.startswith("P:"):
        n = b[2:]; x = person_bid(f"CA-TOR-LOBBY-LOCAL:{a}|{key(n)}"); st["people who control a client"] += 1; how, sure = "unresolved_local", .9
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev})
    elif BID[a] == BID[b]: continue
    else: x, (how, sure) = BID[b], HOW[b]
    f, to, ty, r = (x, BID[a], "parent_of", "Parent company") if kind == "up" else (BID[a], x, "parent_of", "Parent company") if kind == "down" else (x, BID[a], "controls", "Controlling interest")
    st["parent companies" if kind == "up" else "subsidiaries" if kind == "down" else "controlling interests"] += 1
    link(W, {"from": f, "to": to, "type": ty, "role": r + ", as registered with the city", "as_of": v["d"], "status": s, **(dated.owner(v["d"], b[2:] if b.startswith("P:") else ORG[b]["name"], ORG[a]["name"], None, "The lobbyist registry of the City of Toronto") if ty == "controls" and not v["live"] else {}), "basis": "source_states", "conf": min(sure, .85), "method": how, "ev": ev})
st["organisations with a named officer"] = len(named); st["organisations with an officer named today"] = len(live); W.close(dict(st))
