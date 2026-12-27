"""irs990-v1: who runs America's tax-exempt organisations, what they own, whom they give money to and whom they pay. Source: the newest return of each (Forms 990, 990-EZ, 990-PF; Internal Revenue Service, US government work, public domain), read by registers/irs990.py.
An organisation is its employer number, the same record as in usx-v1; a person is the same record as there too. A related organisation is an owner's only where the return says so: treated as part of it for tax, a stated share, or marked as controlled by it; the others are affiliates.
A grant to an organisation without a number is tied by full name and state, with ZIP code or town, to the one tax-exempt organisation that fits. Not kept: pay, streets, donors, private people who were helped. Prints counts only.   Usage: build_irs990.py [test] [file of returns]"""
import collections, gzip, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
from firmname import firm
st = collections.Counter(); W = writer("irs990-v1"); URL = "https://www.irs.gov/charities-non-profits/form-990-series-downloads"; OLD = f"{int(DAY[:4]) - 4}"; key = lambda x: " ".join(norm(x))
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()); LAND = {"UK": "GB", "EI": "IE", "SZ": "CH", "GM": "DE", "JA": "JP", "CH": "CN", "AS": "AU", "SP": "ES", "SW": "SE", "DA": "DK", "IS": "IL", "KS": "KR", "RP": "PH", "CJ": "KY", "BF": "BS", "SF": "ZA", "AU": "AT", "RS": "RU", "VM": "VN", "TU": "TR", "PO": "PT", "UP": "UA", "NI": "NG", "BD": "BM", "BG": "BD", "CI": "CL", "CS": "CR", "HO": "HN", "HA": "HT", "EZ": "CZ", "LO": "SK", "MX": "MX", "CA": "CA", "FR": "FR", "IT": "IT", "NL": "NL", "BE": "BE", "IN": "IN", "SN": "SG", "HK": "HK", "LU": "LU", "NO": "NO", "FI": "FI", "PL": "PL", "GR": "GR", "HU": "HU", "KE": "KE", "TZ": "TZ", "UG": "UG", "GH": "GH", "ZA": "ZM", "PE": "PE", "BR": "BR", "AR": "AR", "GT": "GT", "NU": "NI", "ES": "SV", "PM": "PA", "BB": "BB", "TD": "TT", "JM": "JM", "DR": "DO", "TW": "TW", "TH": "TH", "MY": "MY", "ID": "ID", "NZ": "NZ", "JO": "JO", "LE": "LB", "EG": "EG", "MO": "MA", "PK": "PK", "NP": "NP", "CE": "LK", "CB": "KH", "ET": "ET", "RW": "RW"}   # the tax office writes its own two letters for a country
ein = lambda s: (lambda d: d if len(d) == 9 and d[:2] != "00" and len(set(d)) > 1 else None)(re.sub(r"\D", "", s or "")); NIL = re.compile(r"\b(SAME|NONE|N A|UNKNOWN|VACANT|TBD|SEE|SCHEDULE|STATEMENT|ATTACHED|VARIOUS|NOT APPLICABLE)\b"); BODY = re.compile(r"\b(SCHOOLS?|MINISTR\w*|FOOD|BANK|YMCA|YWCA|LIBRAR\w*|MUSEUM|COLLEGE|CENTER|CENTRE|COUNCIL|LEAGUE|FRIENDS|HABITAT|HUMANE|RESCUE|TEMPLE|SYNAGOGUE|CONGREGATION|PARISH|ACADEMY|INSTITUTE|PROJECT|PROGRAMS?|HOUSE|HOMES?|MISSIONS?|ALLIANCE|NETWORK|DEPARTMENT|DEPT|FIRE|TOWN|VILLAGE|CITY|COUNTY|BOYS|GIRLS|SCOUTS?|CHARIT\w*|RED CROSS|ARMY|HOSPICE|HEALTH\w*|ORCHESTRA|SYMPHONY|THEATRE|THEATER|OPERA|BALLET|ZOO|AQUARIUM|PARK|TRUST|FUND|COMMUNITY|SHELTER|CAMP|COALITION|CONSERVANCY|LAND|VETERANS|LEGION|ROTARY|LIONS|KIWANIS|ST|SAINT|OUR LADY|CATHOLIC|JEWISH|LUTHERAN|BAPTIST|METHODIST|CHRISTIAN|EPISCOPAL|PRESBYTERIAN|UNITED WAY|RELIEF|RESEARCH|CLINIC|MEDICAL|DIOCESE|SEMINARY|HIGH|ELEMENTARY|PRESCHOOL|DAYCARE|KIDS|CHILDREN\w*|WOMEN\w*|ARTS?|MUSIC|HISTORICAL|HERITAGE|AMERICAN|NATIONAL|INTERNATIONAL)\b"); nice = lambda n: n.title() if n.isupper() or n.islower() else n
def returns():
    if ARGS: yield from open(ARGS[0]); return
    K = sorted(k for k, _ in store.ls("src/reg/irs990/")); M = [k for k in K if k.endswith(".meta")]
    if len(M) < 8: raise SystemExit(f"only {len(M)} years read: nothing written")
    for m in M:
        y = m.split("/")[-1][:4]
        for i in range(json.loads(store.get(m))["parts"]): yield from gzip.decompress(store.get(f"src/reg/irs990/{y}-{i:02d}.jl.gz")).decode().split("\n")
BY = collections.defaultdict(set); KNOWN = set()   # every organisation on the tax office's master file, by full name and state
for k in (1, 2, 3, 4):
    for r in csv.DictReader(io.StringIO(curl(f"https://www.irs.gov/pub/irs-soi/eo{k}.csv").decode("utf-8", "replace"))): e = r["EIN"].zfill(9); KNOWN.add(e); BY[(re.sub(r"^THE ", "", key(r["NAME"])), r["STATE"])].add((e, r["ZIP"][:5], key(r["CITY"])))
print("on the master file", len(KNOWN), flush=True)
def fits(name, a):
    L = BY.get((re.sub(r"^THE ", "", key(name)), a[1])) or (); X = {e for e, z, c in L if a[2] and z == a[2]} or {e for e, z, c in L if a[0] and c == key(a[0])}
    return next(iter(X)) if len(X) == 1 else None
had = set()
def org(e, name, a, **k):   # an organisation with a number: its own full record comes from its own return or from the master file
    b = company_bid("US-EIN", e)
    if b not in had: had.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": [f"US-EIN:{e}"], "country": "US", "city": nice(a[0]) or None, "state": a[1] or None, "postcode": a[2] or None, **k})); W.put("ids", b, {"id": f"US-EIN:{e}", "bid": b, "method": "official_id"}); st["organisations"] += 1
    return b
def named(name, a, ev):   # one without a number
    c = "US" if a[1] in STATES or a[3] in ("US", "") else LAND.get(a[3]) or None; b = foreign.bid(c, None, name)[0]
    if b not in had: had.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": c, "identity": "unresolved", "ev": ev})); st["organisations named without a number"] += 1
    return b
ALL = []; NAMES = {}
for l in returns():   # kept as text and opened one at a time: all of them open at once would not fit
    r = json.loads(l); e = ein(r.get("e"))
    if e and len(r.get("n") or "") > 2: ALL.append(l); NAMES[e] = r["n"]
print("returns", len(ALL), flush=True); GIVE, TAKE = {}, collections.Counter(); pairs = set()
for l in ALL:
    r = json.loads(l); r["e"] = ein(r["e"]); e, y, a = r["e"], r.get("y"), r.get("a") or ["", "", "", ""]; ev = {"src": "us-irs-990", "as_of": y, "seen": DAY, "url": URL}; live = "active" if (y or "") >= OLD else "historic"; w = (r.get("w") or "").strip().lower(); w = re.sub(r"^https?://", "", w); fy = r.get("fy") or ""
    G = r.get("G") or []; paid = sum(g[2] for g in G)
    b = org(e, r["n"], a, trading_name=r.get("dba"), founded=fy if re.match(r"(1[789]|20)\d\d$", fy) else None, website=w if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}(/\S*)?", w) else None, employees=r.get("emp") or None, grants_paid={"recipients": len(G), "total_usd": paid, "year_to": y} if paid else None, status="Newest return is more than four years old" if live == "historic" and e not in KNOWN else None, ev=ev)
    seen = set()
    for nm, title, role, co in r.get("P") or []:   # whoever holds an office
        nm = clean(nm or co).strip(" ,.*"); k = key(re.sub(r"\(.*?\)", "", nm)); past = "P" in role; t = clean(title).strip(" .,-*")
        if len(k) < 5 or len(k.split()) < 2 or re.search(r"\d", k) or NIL.search(k) or k in seen: st["no usable name"] += 1; continue
        seen.add(k); t = (t[:1].upper() + t[1:].lower() if t.isupper() or t.islower() else t) if len(t) > 1 and not re.search(r"\d", t) else "Trustee" if "T" in role else "Director" if "D" in role else "Officer"
        if firm(nm) or clean(nm) == clean(co) and is_org(nm): x = named(nm, ["", "", "", "US"], ev); meth, cf = "country+name", 0.6; st["firms in office"] += 1
        else: x = person_bid(f"US-EIN-LOCAL:{e}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nice(clean(re.sub(r"\(.*?\)", "", nm))), "method": "unresolved_local"}); meth, cf = "unresolved_local", 0.5; st["people in office"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": ("Former " + t[:1].lower() + t[1:]) if past else t[:60], "status": "ended" if past else live, "as_of": y, "basis": "source_states", "conf": cf, "method": meth, "ev": ev})
    me = key(r["n"]); aff = 0; R = r.get("R") or []; IN = {key(x[1]): ein(x[2]) for x in R if ein(x[2])}
    for kind, nm, no_, dom, act, pc, ctl, boss, bossna, at in R:
        nm = clean(nm).strip(" ,"); i = ein(no_); boss = key(boss)
        if len(key(nm)) < 3 or NIL.search(key(nm)) or i == e: continue
        t = org(i, NAMES.get(i, nm), at, ev=ev) if i else named(nm, at if at[1] or at[3] else ["", dom if dom in STATES else "", "", "" if dom in STATES else dom], ev)
        if t == b: continue
        pc = round(pc * 100 if pc <= 1 else pc, 2) if pc and pc <= 100 else None; own = kind == "own" or ctl or pc or boss and (boss == me or boss in ("FILER", "FILING ORGANIZATION", "THE ORGANIZATION"))
        if own:
            f = b
            if kind != "own" and boss and boss != me and IN.get(boss) and IN[boss] != i and not pc: f = company_bid("US-EIN", IN[boss])   # the return names another of its organisations as the direct owner
            if (f, t) in pairs: continue
            pairs.add((f, t)); link(W, {"from": f, "to": t, "type": "controls", "share_pct": 100.0 if kind == "own" else pc, "control": ["treated as part of its owner for tax"] if kind == "own" else ["stated share"] if pc else ["controlled organisation, share not stated"], "status": live, "as_of": y, "basis": "source_states", "conf": 0.95 if i else 0.7, "method": "official_id" if i else "country+name", "ev": ev}); st["owned or controlled"] += 1; st["with the share"] += bool(kind == "own" or pc)
        elif aff < 40 and (min(b, t), max(b, t)) not in pairs: aff += 1; pairs.add((min(b, t), max(b, t))); link(W, {"from": b, "to": t, "type": "affiliated_with", "role": "Named as a related organisation on its tax return", "status": live, "as_of": y, "basis": "source_states", "conf": 0.9 if i else 0.6, "method": "official_id" if i else "country+name", "ev": ev}); st["affiliates"] += 1
    for nm, what, v, at in r.get("C") or []:
        nm = clean(nm).strip(" ,")
        if at[1] not in STATES or not (firm(nm) or is_org(nm)) or len(key(nm).split()) < 2 or NIL.search(key(nm)): st["contractor left out: a person, or no state"] += 1; continue
        t = company_bid("US-LOCAL-RECORD", f"{key(nm)}|{at[1]}")
        if t not in had: had.add(t); W.put("entities", t, no({"bid": t, "kind": "company", "name": nm, "country": "US", "region": at[1], "city": nice(at[0]) or None, "postcode": at[2] or None, "first_seen": y, "ev": ev})); st["contractors named"] += 1
        link(W, {"from": b, "to": t, "type": "buys_from", "class": "best_paid_contractor", "status": live, "service": clean(what)[:80] or None, "value": v, "currency": "USD", "to_date": y, "basis": "source_states", "conf": 0.9, "method": "state+full_legal_name", "ev": ev}); st["contracts"] += 1
    S = {}
    for nm, no_, v, why, at in G:   # one line for each organisation helped, however many grants
        nm = clean(nm).strip(" ,"); i = ein(no_) or fits(nm, at); k = i or key(nm)
        if len(key(nm)) < 4 or NIL.search(key(nm)) or i == e: continue
        if not i and not (firm(nm) or is_org(nm) or BODY.search(key(nm))): st["may be a private person who was helped: left out"] += 1; continue
        s = S.setdefault(k, [0, 0, i, nm, why, at]); s[0] += v; s[1] += 1
    GIVE[e] = (b, y, live, sorted(S.values(), key=lambda s: -s[0])[:1000])
    for s in GIVE[e][3]: TAKE[s[2] or s[3]] += 1
n = collections.Counter()
for e, (b, y, live, L) in sorted(GIVE.items(), key=lambda x: -sum(s[0] for s in x[1][3])):
    ev = {"src": "us-irs-990", "as_of": y, "seen": DAY, "url": URL}
    for v, c, i, nm, why, at in L:
        k = i or key(nm)
        if n[k] >= 1000: st["beyond a thousand givers"] += 1; continue
        n[k] += 1; t = org(i, NAMES.get(i, nm), at, ev=ev) if i else named(nm, at, ev)
        if t == b: continue
        link(W, {"from": b, "to": t, "type": "funds", "class": "grant", "status": live, "value": v, "currency": "USD", "awards": c, "purpose": clean(why)[:80] or None, "to_date": y, "basis": "source_states", "conf": 0.95 if i else 0.6, "method": "official_id" if i else "country+name", "ev": ev}); st["givers and those they gave to"] += 1; st["given, millions of dollars"] += v / 1e6; st["with the number of who received"] += bool(i)
st["given, millions of dollars"] = round(st["given, millions of dollars"]); print(dict(st), flush=True)
if not TEST and st["people in office"] < 4_000_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
if not TEST: store.put("src/reg/irs990/covered.gz", gzip.compress("\n".join(sorted(NAMES)).encode()))   # usx-v1 leaves the older copy of these organisations' officers out
