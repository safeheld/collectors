"""epaorgs-v1: who owns and operates every site the US Environmental Protection Agency regulates, and the parent company that a site reports (Facility Registry Service, national combined file, public domain, renewed every month:
https://www.epa.gov/frs ). Companies with a company form in the name and a town are kept, each once for its name, state and ZIP code. A parent is linked only where the same site names exactly one company as its operator (or, failing that,
its owner). Not kept: street, telephone, e-mail, people. Prints counts only.   Usage: build_epaorgs.py [test]"""
import collections, csv, itertools, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from supply_shape import *; from readkit import *
U = "https://ordsext.epa.gov/FLA/www3/state_files/national_combined.zip"; st = collections.Counter(); M = remote_zip_members(U); m = next(x for x in M if "ORGANIZATION" in x[0].upper())
CO = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|PC|COMPANY|CO|USA|NA|N A)$"); US = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR VI GU AS MP".split())
ev = {"src": "us-epa-frs", "seen": DAY, "url": "https://www.epa.gov/frs"}; F, SITE = {}, collections.defaultdict(lambda: (set(), set(), set())); text = (l.decode("utf-8", "replace") for l in remote_zip_lines(U, m))
YEAR = re.compile(r"-(\d\d)$")
def year(d):
    q = YEAR.search(clean(d)); y = int(q[1]) if q else None; return None if y is None else 2000 + y if y <= int(DAY[2:4]) else 1900 + y
for r in csv.DictReader(itertools.islice(text, 200_000) if TEST else text):
    st["lines"] += 1; nm = clean(r["ORG_NAME"]).strip(' ,"'); kind = clean(r["AFFILIATION_TYPE"]).upper(); w = " ".join(norm(nm)); s = clean(r["STATE_CODE"]).upper(); z = re.sub(r"\D", "", r["POSTAL_CODE"] or "")[:5]; site = clean(r["REGISTRY_ID"])
    if len(w.split()) < 2 or not CO.search(w): st["no company form in the name"] += 1; continue
    par = "PARENT" in kind; own = kind.startswith("OWNER"); ope = "OPERATOR" in kind
    if not (par or own or ope): st["another part played"] += 1; continue
    if par: SITE[site][0].add((w, nm)); continue
    if clean(r["END_DATE"]): st["no longer in that part"] += 1; continue
    if s not in US or len(z) != 5: st["no state or ZIP code"] += 1; continue
    k = (w, s, z); y = year(r["START_DATE"]); x = F.get(k); SITE[site][1 if ope else 2].add(k)
    if x is None: F[k] = [nm, clean(r["CITY_NAME"]).title(), y, y, ope, own, 1]
    else: x[2] = min(filter(None, (x[2], y)), default=None); x[3] = max(filter(None, (x[3], y)), default=None); x[4] |= ope; x[5] |= own; x[6] += 1
W = writer("epaorgs-v1"); bid = lambda k: company_bid("US-EPA-ORG", "|".join(k)); seen = set(); import foreign
for k, (nm, town, a, b, ope, own, n) in F.items():
    x = bid(k); W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "country": "US", "region": k[1], "city": town, "postcode": k[2], "historic": True, "status": "Named by the Environmental Protection Agency" + (f", last recorded {b}" if b else ""), "activity": ("Owns and operates" if ope and own else "Operates" if ope else "Owns") + f" {n:,} regulated site{'s' * (n > 1)}", "first_seen": str(a) if a else None, "ev": ev}))
st["companies"] = len(F); PL = {}
for site, (par, op, ow) in SITE.items():
    child = op or ow
    if len(par) != 1 or len(child) != 1: st["sites with several parents or operators"] += bool(par); continue
    (pw, pn), c = next(iter(par)), next(iter(child))
    if pw == c[0]: st["its own parent"] += 1; continue
    PL[(pw, pn, c)] = PL.get((pw, pn, c), 0) + 1
for (pw, pn, c), n in PL.items():
    p = foreign.bid("US", None, pn)[0]
    if p not in seen: seen.add(p); W.put("entities", p, {"bid": p, "kind": "company", "name": pn, "country": "US", "identity": "unresolved", "ev": ev})
    link(W, {"from": p, "to": bid(c), "type": "parent_of", "role": "Parent company reported for its regulated site" + ("s" if n > 1 else ""), "status": "active", "as_of": DAY, "basis": "source_states", "conf": 0.85, "method": "country+name", "ev": ev}); st["parents named"] += 1
if not TEST and len(F) < 100_000: raise SystemExit("too few companies: nothing written")
W.close(dict(st))
