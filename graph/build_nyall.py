"""nyall-v1: the companies New York has closed, which the list of active corporations leaves out: some three million dissolved, merged or annulled companies with the day they were formed, the day and the way they ended, every name they had,
who took them over, and the partners named by limited partnerships. New York Department of State, Corporations and Other Entities, All Filings (data.ny.gov: ekwr-p59j names, 63wc-4exh filings, dnbf-xifz mergers, bvn2-rs8p partners;
n9v6-gdp6 is the list of active ones, held in us-v1 and left alone here). Prints counts only.   Usage: build_nyall.py [test]"""
import collections, csv, io, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
from resolve_us import ST
st = collections.Counter(); most = 300_000 if TEST else None; D = "data.ny.gov"; FULL = {v: k.title() for k, v in ST.items() if k != "WASHINGTON D C"}
def table(ds, cols, where=None, page=50000):
    off = 0
    while True:
        q = {"$select": ",".join(cols), "$limit": page, "$offset": off, "$order": ":id", **({"$where": where} if where else {})}
        rows = list(csv.reader(io.StringIO(curl(f"https://{D}/resource/{ds}.csv?" + urllib.parse.urlencode(q), 600).decode("utf-8-sig", "replace"))))[1:]; yield from rows; off += len(rows)
        if len(rows) < page or most and off >= most: return
live = {int(r[0]) for r in table("n9v6-gdp6", ["dos_id"]) if r[0].isdigit()}; st["active companies, held elsewhere"] = len(live); print(dict(st), flush=True)
if not TEST and len(live) < 4_200_000: raise SystemExit(f"the active list is short ({len(live)}): nothing written, open companies would be called closed")
N = {}   # number -> [(day, name, current)]
for i, d, s, n in table("ekwr-p59j", ["corpid_num", "date_filed", "name_status", "corp_name"]):
    st["names"] += 1
    if i.isdigit() and int(i) not in live and clean(n): N.setdefault(int(i), []).append((d[:10], clean(n)))
print(dict(st), "closed companies with a name", len(N), flush=True)
END = {"DISSOLUTION BY PROCLAMATION": "Dissolved by the state for unpaid tax or missing filings", "CERTIFICATE OF DISSOLUTION": "Dissolved", "CERTIFICATE OF DISSOLUTION-CANCELLATION": "Dissolved", "ARTICLES OF DISSOLUTION": "Dissolved", "CERTIFICATE OF MERGER": "Merged into another company", "SURRENDER OF AUTHORITY": "Withdrew from New York",
       "ANNULMENT OF AUTHORITY": "Right to do business in New York annulled", "CERTIFICATE OF TERMINATION": "Withdrew from New York", "CERTIFICATE OF CONSOLIDATION": "Merged into another company", "CERTIFICATE OF CANCELLATION": "Cancelled", "REVOCATION OF REGISTRATION": "Registration revoked", "JUDGMENT OF DISSOLUTION": "Dissolved by a court"}
F = {}; M = collections.defaultdict(set)   # number -> [first day, last closing day, how, form, jurisdiction]; filing -> companies in a merger
SKIP = ("BIENNIAL STATEMENT", "CERTIFICATE OF PUBLICATION", "AFFIDAVIT OF PUBLICATION", "ASSUMED NAME CORP INITIAL FILING", "ASSUMED NAME LLC INITIAL FILING", "CERTIFICATE OF ASSUMED NAME", "CERTIFICATE OF CHANGE", "CERTIFICATE OF CHANGE BY ENTITY", "CERTIFICATE OF CHANGE (BY AGENT)", "CERTIFICATE OF CHANGE BY AGENT")
for i, film, d, e, t, doc, j in table("63wc-4exh", ["corpid_num", "film_num", "date_filed", "dis_eff_date", "entitytype", "documenttype", "juris"], "documenttype not in (" + ",".join(f"'{x}'" for x in SKIP) + ")"):
    st["filings"] += 1
    if not i.isdigit(): continue
    i = int(i); d = d[:10]
    if doc in ("CERTIFICATE OF MERGER", "CERTIFICATE OF CONSOLIDATION"): M[film].add(i)
    if i not in N: continue
    o = F.get(i)
    if o is None: o = F[i] = [None, None, None, None, None]
    if d and d > "1700": o[0] = min(o[0] or d, d)
    if doc in END and d >= (o[1] or ""): x = iso(e) if e else None; o[1], o[2] = max(d, x) if x and x <= DAY else d, END[doc]
    o[3] = t or o[3]; o[4] = j or o[4]
print(dict(st), "with filings", len(F), flush=True)
W = writer("nyall-v1"); ev = {"src": "us-ny-dos", "seen": DAY, "url": "https://data.ny.gov/d/63wc-4exh"}; key = lambda n: " ".join(norm(n)); NAME = {}
for i, L in N.items():
    L.sort(); nm = L[-1][1]; was = [x for x in dict.fromkeys(n for _, n in reversed(L[:-1])) if key(x) != key(nm)]; f = F.get(i) or [L[0][0] or None, None, None, None, None]; b = company_bid("US-NY", str(i)); foreign_ = f[3] and "FOREIGN" in f[3]; NAME[i] = nm
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "former_names": was[:6] or None, "ids": [f"US-NY:{i}"], "country": "US", "region": "NY", "formed_in": FULL.get(f[4]) if foreign_ else "New York", "legal_form": f[3].capitalize() if f[3] else None, "status": "Inactive" + (f": {f[2][0].lower() + f[2][1:]}" if f[2] else ""),
        "founded": f[0] if not foreign_ else None, "ended": f[1], "ev": ev})); W.put("ids", b, {"id": f"US-NY:{i}", "bid": b, "method": "official_id"}); st["closed companies"] += 1; st["with the day they ended"] += bool(f[1])
for i, film, d, n, e in table("dnbf-xifz", ["corpid_num", "film_num", "date_filed", "corp_name", "eff_date"]):   # the company that did not survive, and the one that did
    st["mergers"] += 1
    if not i.isdigit(): continue
    gone = [x for x in M.get(film, ()) if x != int(i) and key(NAME.get(x, "")) == key(n)]
    if len(gone) != 1: st["mergers whose lost company is not in the register"] += 1; continue
    link(W, {"from": company_bid("US-NY", str(gone[0])), "to": company_bid("US-NY", i), "type": "succeeded_by", "role": "Merged into", "from_date": (e or d)[:10] or None, "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["mergers joined"] += 1
for i, d, who in table("bvn2-rs8p", ["corpid_num", "date_filed", "partner_name"]):
    who = clean(who).strip(' ,."'); w = norm(who)
    if not i.isdigit() or len(w) < 2: continue
    b = company_bid("US-NY", str(int(i))); org = is_org(who)
    if org: x = foreign.bid("US", None, who)[0]; W.put("entities", x, {"bid": x, "kind": "company", "name": who, "country": "US", "identity": "unresolved", "ev": ev})
    else: x = person_bid(f"US-NY-LOCAL:{int(i)}|{' '.join(sorted(w))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() else who, "method": "unresolved_local"})
    if x != b: link(W, {"from": x, "to": b, "type": "controls", "role": "Partner in the limited partnership (share not stated)", "from_date": d[:10] or None, "status": "active", "basis": "source_states", "conf": 0.8, "method": "country+name" if org else "unresolved_local", "ev": ev}); st["partners named"] += 1
if not TEST and st["closed companies"] < 1_500_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
