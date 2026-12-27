"""bclobby-v1: who heads the companies, trade bodies, universities and unions that lobby the government of British Columbia, and which company stands above them: the register of the Office of the Registrar of Lobbyists, one zip of CSV files,
renewed monthly: https://www.lobbyistsregistrar.bc.ca/the-registry/open-data/ . An organisation that lobbies through its own staff must be registered by its most senior paid officer (Suncor Energy: the President & CEO, each one since 2020).
Licence: Open Data Licence for the Office of the Registrar of Lobbyists for British Columbia: free use "including for commercial purposes", source to be named; it "does not grant you any right to use Personal Information" (question for the lawyer:
is the name and title of a chief executive, given as the filer, personal information or business contact information?).
Kept: organisation, town, website; the senior officer with title, the latest and earlier ones; parent companies and affiliates the latest registration names. Not kept: addresses, telephone, the lobbyists, gifts, contacts, coalition members.
Prints counts only.   Usage: build_bclobby.py [zip] [test]"""
import collections, csv, io, os, re, sys, time, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import dated
import foreign, leibid, leinames; from legalname import legal; from whoiswhat import firm as firmlike; from titles_en import role as title
st = collections.Counter(); URL = "https://www.lobbyistsregistrar.bc.ca/app/secure/orl/lrs/do/mssDtstRprt?file=ORL_Registration_Data.zip"; PAGE = "https://www.lobbyistsregistrar.bc.ca/the-registry/open-data/"
Z = zipfile.ZipFile(io.BytesIO(open(ARGS[0], "rb").read() if ARGS else curl(URL, 900))); val = lambda s: "" if clean(s) in ("null", "NULL") else clean(s)
def rows(n, need):
    R = csv.DictReader(io.TextIOWrapper(Z.open(n), "utf-8-sig", errors="replace", newline=""))
    if set(need) - set(R.fieldnames or []): raise SystemExit(f"{n}: columns have changed, nothing written: {R.fieldnames}")
    return R
ORGS, MEN, LAST = {}, {}, {}
for r in rows("Registration_Primary_Export.csv", ("REG_ID", "REG_TYPE", "CLIENT_ORG_NUM", "CLIENT_ORG_NAME", "FILER_LAST_NAME", "FILER_FIRST_NAME", "FILER_POSITION_TITLE", "REG_POSTED_DATE", "REG_END_DATE")):
    st["registrations"] += 1; o, d = val(r["CLIENT_ORG_NUM"]), val(r["REG_POSTED_DATE"])[:10]
    if r["REG_TYPE"] != "Org" or not o or not d: continue
    if d >= ORGS.get(o, {"d": ""})["d"]: ORGS[o] = {"d": d, "id": r["REG_ID"], "name": val(r["CLIENT_ORG_NAME"]), "web": val(r.get("CLIENT_ORG_WEB_ADDRESS")), "open": not val(r["REG_END_DATE"]) or val(r["REG_END_DATE"])[:10] >= DAY, "adr": val(r.get("CLIENT_ORG_ADDRESS"))}
    last, first, t = val(r["FILER_LAST_NAME"]), val(r["FILER_FIRST_NAME"]), val(r["FILER_POSITION_TITLE"])
    if not last or not first or not t: continue   # older registrations give no title
    k = (o, " ".join(norm(f"{first} {last}"))); m = MEN.setdefault(k, {"n": f"{first} {last}", "from": d, "d": "", "t": t}); m["from"] = min(m["from"], d)
    if d >= m["d"]: m["d"], m["t"] = d, t
st["organisations that lobby through their own staff"] = len(ORGS); BYREG = {o["id"]: k for k, o in ORGS.items()}
if not TEST and len(ORGS) < 700: raise SystemExit(f"too few: {dict(st)}: nothing written")
UP, SIDE = collections.defaultdict(set), collections.defaultdict(set)
for r in rows("Registration_Beneficiaries_Export.csv", ("REG_ID", "BENEFICIARY_TYPE", "BENEFICIARY_NAME")):
    k = BYREG.get(r["REG_ID"]); n = val(r["BENEFICIARY_NAME"])
    if k and len(n) > 3 and r["BENEFICIARY_TYPE"] in ("Parent", "Affiliate"): (UP if r["BENEFICIARY_TYPE"] == "Parent" else SIDE)[k].add(n)
HOLD = ("CA", "US", "GB", "FR", "NL", "DE", "JP", "LU", "IE", "CH", "AU", "KR", "NO", "SE", "MY", "CN")
N = leinames.load({("CA", o["name"]) for o in ORGS.values()} | {("US", o["name"]) for o in ORGS.values()} | {(c, n) for v in (*UP.values(), *SIDE.values()) for n in v for c in HOLD}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("bclobby-v1"); seen = set()
def firm(name, ev, home=("CA", "US"), more=None):
    F = [h for c in home if (h := N.find(c, name))]; h = F[0] if F and (home != HOLD or len({x[0] for x in F}) == 1) else None   # a parent's country is not given: its name must belong to one company in all the countries looked at
    if h: st["joined to an LEI"] += 1; return of(h[0]), "country+legal_name_unique", h[2]
    b = foreign.bid("CA" if more is not None else None, None, name)[0]
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": "CA" if more is not None else None, "identity": "unresolved", "ev": ev, **(more or {})}))
    return b, "country+name" if more is not None else "name_only", .6
BID = {}; recent = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 425 * 86400))
for k, o in sorted(ORGS.items()):
    ev = {"src": "ca-bc-lobby", "seen": DAY, "as_of": o["d"], "url": PAGE}; web = re.sub(r"^https?://|/$", "", o["web"].lower()); BID[k] = b = firm(o["name"], ev, more=no({"website": web if "." in web else None, "note": "Registered to lobby the government of British Columbia"}))[0]
    for n, t, r in [(n, "parent_of", "Parent company, as registered with the lobbying authority") for n in UP[k]] + [(n, "connected_to", "Affiliated company, as registered with the lobbying authority") for n in SIDE[k]]:
        if not (firmlike(n) or legal("CA", n)[1]): st["parents or affiliates whose name is not a firm's, left out"] += 1; continue
        x, how, sure = firm(n, ev, HOLD)
        if x != b: st["parent companies" if t == "parent_of" else "affiliates"] += 1; link(W, {"from": x, "to": b, "type": t, "role": r, "as_of": o["d"], "status": "active" if o["d"] >= recent else dated.WORD, "basis": "source_states", "conf": min(sure, .85), "method": how, "ev": ev})
named = set(); newest = {}
for (k, _), m in MEN.items(): newest[k] = max(newest.get(k, ""), m["d"])
for (k, key), m in sorted(MEN.items()):
    o = ORGS[k]; b = BID[k]; ev = {"src": "ca-bc-lobby", "seen": DAY, "as_of": m["d"], "url": PAGE}; x = person_bid(f"CA-BC-LOBBY-LOCAL:{k}|{key}"); now = m["d"] == newest[k]; status = "active" if now and (o["open"] or m["d"] >= recent) else dated.WORD if now else "historic"
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": m["n"], "method": "unresolved_local", "ev": ev}); st["people"] += 1
    named.add(k); st["heads now" if status == "active" else "last known heads" if now else "earlier heads"] += 1; st[title(m["t"], "Most senior officer") + ", now"] += status == "active"
    link(W, {"from": x, "to": b, "type": "officer_of", "role": title(m["t"], "Most senior officer"), "role_local": m["t"], "from_date": None, "first_reported": m["from"], "as_of": m["d"], "status": status, "basis": "source_states", "conf": .95, "method": "unresolved_local", "ev": ev})
st["organisations with a named head"] = len(named); W.close(dict(st))
