"""ilxfer-v1: Illinois, companies that bought or sold land and buildings since 2013, from the State's own file of property transfer declarations (forms PTAX-203, 203-A, 203-B), renewed weekly.
Illinois Department of Revenue, https://data.illinois.gov/d/it54-y4c6 , marked "Public Domain" on the page. 2,996,710 declarations on 28 December 2026.
The form has a separate box for a buyer or seller that is an organisation; only that box is read, so a private person's name never reaches us. Trusts kept for one family, estates, land trusts held by a bank for somebody unnamed, towns and courts' officers are left out.
A company carries the same record number as in usown-v1 (its name, State of Illinois). The form gives no company number and not the company's own State: a firm from elsewhere that bought in Illinois stands here as named in Illinois, and says so.
A sum is counted once for the declaration; many transfers name no price (gifts, moves between a group's own firms). Kept per company: bought, sold, sums, counties, first and last day, last kinds of deed. Not kept: addresses, private persons, preparers. Prints counts only.
Usage: build_ilxfer.py [test] [all, with test: read the whole file]"""
import collections, csv, io, json, os, re, sys, time, urllib.parse
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
from firmname import firm
st = collections.Counter(); C = {}; PAGE = "https://data.illinois.gov/d/it54-y4c6"; API = "https://data.illinois.gov/resource/it54-y4c6."; N = 50000
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P C|COMPANY|CO|FUND|ASSOCIATES|PARTNERS|PARTNERSHIP|REALTY|HOLDINGS|BANK|N A|FSB|ASSOCIATION)$|\b(LLC|INC|CORP|LTD|BANK)\b")
OUT = re.compile(r"\b(TRUSTEES?|TRUST NO|TRUST NUMBER|LAND TRUST|TRUST DATED|(LIVING|FAMILY|REVOCABLE|IRREVOCABLE|DECLARATION OF|REV) TRUST|TRUST AGREEMENT|ESTATE OF|(CITY|TOWN|VILLAGE|COUNTY|STATE|PEOPLE) OF|SHERIFF|JUDICIAL SALES|SECRETARY OF|HOUSING AND URBAN|VETERANS AFFAIRS|SCHOOL DISTRICT|PARK DISTRICT|HUSBAND|WIFE|DECEASED|UNKNOWN|TRUST)\b")
def ask(ext, **k): time.sleep(1); return curl(API + ext + "?" + urllib.parse.urlencode({"$" + a: v for a, v in k.items()}), 900)
TAIL = re.compile(r",?\s+(AN?|THE)\s+[A-Z .]*?(LIMITED LIABILITY|CORPORATION|LIMITED PARTNERSHIP|NOT[- ]FOR[- ]PROFIT|GENERAL PARTNERSHIP|NATIONAL BANKING|BANKING).*$|,?\s+(F/?K/?A|D/?B/?A|N/?K/?A|A/?K/?A|AS SUCCESSOR|SUCCESSOR|C/O|AS NOMINEE|AS ASSIGNEE|ON BEHALF OF)\b.*$", re.I)   # "ABC LLC, an Illinois limited liability company"
def who(nm):
    nm = clean(TAIL.sub("", clean(nm))).strip(' ,."'); w = " ".join(norm(nm))
    if len(nm) < 5 or len(nm) > 110 or len(w.split()) < 2: st["no usable name"] += 1; return None
    if OUT.search(w): st["trusts, public bodies, estates: left out"] += 1; return None
    if not FORM.search(w) and not firm(nm): st["no company form: left out"] += 1; return None
    if len(re.findall(r"\b(LLC|INC|CORP|LTD)\b", w)) > 1: st["several firms in one box: left out"] += 1; return None
    if w not in C: C[w] = {"n": nm, "b": 0, "s": 0, "bv": 0, "sv": 0, "c": collections.Counter(), "d": collections.Counter(), "a": None, "z": None}
    return C[w]
total = int(json.loads(ask("json", select="count(*) as n"))[0]["n"]); last, got, done = "", 0, set()
if total < 2_500_000: raise SystemExit("the file has shrunk: nothing written")
F = "declaration_id,status,date_recorded,line_1_county,line_5_instrument_type,line_11_full_consideration,step_4_seller_organization,step_4_buyer_organization"
while True:
    R = list(csv.DictReader(io.StringIO(ask("csv", select=":id," + F, order=":id", limit=N, **({"where": f":id > '{last}'"} if last else {})).decode("utf-8-sig", "replace"))))
    for r in R:
        got += 1
        if not (r["step_4_seller_organization"] or r["step_4_buyer_organization"]): st["between private persons"] += 1; continue
        if r["declaration_id"] in done: st["the same declaration twice"] += 1; continue
        done.add(r["declaration_id"]); d = iso(r["date_recorded"]); d = d if d and "2012" < d <= DAY else None
        try: v = float(r["line_11_full_consideration"] or 0)
        except ValueError: v = 0
        v = v if v > 100 else 0; B, S = (who(r[f"step_4_{x}_organization"]) if r[f"step_4_{x}_organization"] else None for x in ("buyer", "seller"))
        if B is not None and S is not None and B is not S: st["from one company to another"] += 1
        for o, n, q in ((B, "b", "bv"), (S, "s", "sv")):
            if o is None: continue
            o[n] += 1; o[q] += v; o["c"][clean(r["line_1_county"]).title()] += 1; o["d"][clean(r["line_5_instrument_type"])] += 1; o["a"] = min(filter(None, (o["a"], d)), default=None); o["z"] = max(filter(None, (o["z"], d)), default=None)
    if len(R) < N or TEST and "all" not in ARGS and got >= 100000: break
    last = R[-1][":id"]
st["declarations"] = got
if not TEST and got < total * .98: raise SystemExit(f"{got} of {total} declarations arrived: nothing written")
W = writer("ilxfer-v1"); ev = {"src": "us-il-property-transfers", "seen": DAY, "url": PAGE}
for w, o in C.items():
    b = company_bid("US-LOCAL-RECORD", f"{w}|IL"); st["companies"] += 1; st["buyers"] += o["b"] > 0; st["sellers"] += o["s"] > 0
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "country": "US", "identity": "unresolved", "method": "name+state", "first_seen": o["a"], "note": "Named in a property transfer in Illinois; its home State is not on the form", "ev": ev}))
    W.put("links", b, no({"from": b, "to": b, "type": "property", "role": "Buyer and seller of land and buildings in Illinois" if o["b"] and o["s"] else "Buyer of land and buildings in Illinois" if o["b"] else "Seller of land and buildings in Illinois", "bought": o["b"] or None, "bought_value": round(o["bv"]) or None, "sold": o["s"] or None, "sold_value": round(o["sv"]) or None, "currency": "USD",
        "towns": [f"{t} County ({n})" for t, n in o["c"].most_common(5) if t], "deeds": [k for k, _ in o["d"].most_common(3) if k], "from_date": o["a"], "to_date": o["z"], "status": "recorded", "basis": "source_states", "conf": .75, "method": "name+state", "ev": ev}))
if not TEST and st["companies"] < 200_000: raise SystemExit(f"only {st['companies']} companies: nothing written")
W.close(dict(st))
