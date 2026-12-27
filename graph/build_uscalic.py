"""uscalic-v1: the principal behind California's licensed building contractors, from the building permits of the State's two largest permit offices: City of Los Angeles, Department of Building and Safety (1.6 million permits since 2013, contractor, licence number and principal; Creative Commons Attribution 4.0:
https://data.lacity.org/d/hbkd-qubn , and certificates of occupancy, public domain: https://data.lacity.org/d/3f9m-afei) and City and County of San Francisco, permit contacts (PDDL: https://data.sf.gov/d/3pee-9qhc). The licence number is the State board's own (CSLB), so these records meet the board's personnel list when a person has saved it.
Kept: contractor, licence number, town, principal, first and last permit. Owner-builders (private persons without a licence) are left out, as are street and telephone. Prints counts only.   Usage: build_uscalic.py [test]"""
import collections, csv, io, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); L = {}; FORM = re.compile(r"\b(LLC|L L C|LLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|COMPANY|CO)$|\b(LLC|INC|CORP|LTD)\b")
def grouped(dom, ds, q): return csv.DictReader(io.StringIO(curl(f"https://{dom}/resource/{ds}.csv?" + urllib.parse.urlencode(q), 900).decode("utf-8-sig", "replace")))
def take(src, no_, nm, town, s, fn, ln, a, b):
    st[src + " lines"] += 1; no_ = re.sub(r"\D", "", no_ or "").lstrip("0"); nm = clean(nm).strip(" ,.*"); ln = re.sub(r"\s*\*.*$", "", clean(ln)); fn = clean(fn); who = clean(f"{fn} {ln}").strip(" ,.")
    if not 4 <= len(no_) <= 8 or len(nm) < 3 or re.match(r"(?i)owner|unlic|none|n/a", nm): st["owner-builders, or no licence number"] += 1; return
    x = L.setdefault(no_, {"n": nm, "t": clean(town).title(), "s": clean(s).upper()[:2] or "CA", "a": a, "b": b, "src": src, "p": {}, "d": ""})
    if (b or "") >= x["d"]: x.update(n=nm, t=clean(town).title() or x["t"], d=b or "", src=src)
    x["a"] = min(filter(None, (x["a"], a)), default=None); x["b"] = max(filter(None, (x["b"], b)), default=None); w = norm(who)
    if len(fn) < 2 or len(ln) < 2 or not 2 <= len(w) <= 6 or re.search(r"\d", who) or is_org(who): st["no usable principal"] += 1; return
    o = x["p"].setdefault(" ".join(sorted(norm(f"{fn.split()[0]} {ln}"))), [who, a, b, src]); o[1] = min(filter(None, (o[1], a)), default=None); o[2] = max(filter(None, (o[2], b)), default=None)
for ds in ("hbkd-qubn", "3f9m-afei"):
    for r in grouped("data.lacity.org", ds, {"$select": "contractors_business_name,contractor_city,license,principal_first_name,principal_last_name,max(issue_date) as b,min(issue_date) as a", "$where": "principal_last_name is not null", "$group": "contractors_business_name,contractor_city,license,principal_first_name,principal_last_name", "$limit": 900000}):
        take("us-la-permits", r["license"], r["contractors_business_name"], r["contractor_city"], "CA", r["principal_first_name"], r["principal_last_name"], iso(r["a"]), iso(r["b"]))
for r in grouped("data.sf.gov", "3pee-9qhc", {"$select": "firm_name,firm_city,firm_state,license1,first_name,last_name,max(from_date) as b,min(from_date) as a", "$where": "role='contractor' and last_name is not null", "$group": "firm_name,firm_city,firm_state,license1,first_name,last_name", "$limit": 900000}):
    take("us-sf-permits", r["license1"], r["firm_name"], r["firm_city"], r["firm_state"], r["first_name"], r["last_name"], iso(r["a"]), iso(r["b"]))
W = writer("uscalic-v1"); URL = {"us-la-permits": "https://data.lacity.org/d/hbkd-qubn", "us-sf-permits": "https://data.sf.gov/d/3pee-9qhc"}; OLD = f"{int(DAY[:4]) - 8}"; made = set()
for no_, x in L.items():
    P = {k: v for k, v in x["p"].items() if v[0]}; w = " ".join(norm(x["n"])); formed = bool(FORM.search(w)) or firm(x["n"])
    if not P: st["contractors without a usable principal"] += 1; continue
    if not formed and any(not set(norm(x["n"])) - set(k.split()) for k in P): st["trades in his own name"] += 1; continue
    s = x["s"] if re.fullmatch(r"[A-Z]{2}", x["s"]) else "CA"; b = company_bid("US-LOCAL-RECORD", f"{w}|{s}") if formed else company_bid("US-CA-CSLB", no_); ev = lambda src, d: no({"src": src, "as_of": d, "seen": DAY, "url": URL[src]}); old = not x["b"] or x["b"] < OLD
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": None if formed or len(P) > 1 else True, "name": x["n"], "ids": [f"US-CA-CSLB:{no_}"], "country": "US", "region": s, "city": x["t"], "activity": "Building contractor licensed in California", "historic": old or None, "first_seen": x["a"], "ev": ev(x["src"], x["b"])})); W.put("ids", b, {"id": f"US-CA-CSLB:{no_}", "bid": b, "method": "official_id"}); st["contractors"] += 1; st["contractors with a company form"] += formed; st["contractors, last permit within eight years"] += not old
    for k, (who, a, d, src) in sorted(P.items(), key=lambda t: t[1][2] or "", reverse=True)[:6]: i = person_bid(f"US-CA-CSLB:{no_}|{k}"); W.put("entities", i, {"bid": i, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "officer_of", "role": "Principal of the licensed contractor, as named on building permits", "from_date": a, "as_of": d, "status": "historic" if not d or d < OLD else "active", "basis": "source_states", "conf": 0.7, "method": "unresolved_local", "ev": ev(src, d)}); st["principals"] += 1
if not TEST and st["contractors"] < 25_000: raise SystemExit("too few contractors read: nothing written")
W.close(dict(st))
