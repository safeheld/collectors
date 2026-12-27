"""ustax-v1: the person behind American tax and accounting firms: every tax preparer registered with the Internal Revenue Service and the business name he works under (PTIN listing, released under the Freedom of Information Act, a work of the US government, renewed yearly or more often):
https://www.irs.gov/tax-professionals/ptin-information-and-the-freedom-of-information-act . The list does not say who owns a firm. Two things only are taken from it, and each link says which: the firm carries the preparer's own surname ("Brenner CPA, P.A."), or one preparer alone in the whole country is registered under that name in that state.
Firms with many preparers (H&R Block, Deloitte) are left out, as is anybody whose business name is only his own name. Kept: firm, town, state, ZIP code, website, preparer's name and profession. Not kept: street, telephone. Prints counts only.   Usage: build_ustax.py [test] [named]   ("named" keeps only firms that carry the preparer's surname)"""
import collections, csv, io, os, re, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); PAGE = "https://www.irs.gov/tax-professionals/ptin-information-and-the-freedom-of-information-act"; p = os.path.join(tempfile.mkdtemp(), "ptin.zip"); curl("https://www.irs.gov/pub/foia/foia-extract-consolidated.zip", 900, p); z = zipfile.ZipFile(p); m = next(i for i in z.infolist() if i.filename.lower().endswith(".csv")); as_of = "%d-%02d-%02d" % m.date_time[:3]
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
FORM = re.compile(r"\b(LLC|L L C|LLP|L L P|LLLP|LP|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|PLLC|P L L C|P C|PC|P A|PA|APC|COMPANY|CO|ASSOCIATES|PARTNERS|GROUP)$|\b(LLC|INC|CORP|LTD|PLLC)\b"); NONE = re.compile(r"^(N A|NA|NONE|SELF|SELF EMPLOYED|SAME|INDIVIDUAL|SOLE PROPRIETOR|RETIRED|NOT APPLICABLE|N|NO|TAX PREPARER|CPA)$")
PROF = {"ATTY": "attorney", "CPA": "certified public accountant", "EA": "enrolled agent"}; F = {}
for r in csv.DictReader(io.TextIOWrapper(z.open(m), "utf-8", "replace", newline="")):
    st["preparers"] += 1; nm = clean(r["DBA"]).strip(" ,."); s = clean(r["BUS_ST_CODE"]).upper(); w = norm(nm); own = norm(f"{r['First_NAME']} {r['MIDDLE_NAME']} {r['LAST_NAME']}")
    if len(nm) < 4 or s not in STATES or NONE.match(" ".join(w)) or not w: st["no business name, or no state"] += 1; continue
    if not set(w) - set(own) - {"CPA", "EA", "ATTORNEY", "ESQ", "JR", "SR", "MBA", "AT", "LAW", "TAX", "PREPARER"}: st["works in his own name"] += 1; continue
    F.setdefault((" ".join(w), s), []).append((nm, clean(f"{r['First_NAME']} {r['MIDDLE_NAME']} {r['LAST_NAME']} {r['SUFFIX']}"), norm(r["LAST_NAME"]), clean(r["BUS_ADDR_CITY"]).title(), re.sub(r"\D", "", r["BUS_ADDR_ZIP"])[:5], clean(r["PROFESSION"]).upper(), clean(r["WEBSITE"]).lower()))
W = writer("ustax-v1"); ev = {"src": "us-irs-preparers", "as_of": as_of, "seen": DAY, "url": PAGE}
for (w, s), L in F.items():
    words = set(w.split()); named = [x for x in L if x[2] and len(x[2][-1]) > 2 and x[2][-1] in words]; take = [(x, "Tax professional whose name the firm carries", 0.7) for x in named[:4]] or ([(L[0], "The firm's only registered tax preparer in the state", 0.5)] if len(L) == 1 else [])
    if "all" not in ARGS and not named: continue   # only firms that carry the person's own surname; "all" takes the weaker half too
    if not take: st["firms with several preparers, none in its name"] += 1; continue
    nm, _, _, town, zc, _, web = take[0][0]; formed = bool(FORM.search(w)) or firm(nm); b = company_bid("US-LOCAL-RECORD", f"{w}|{s}") if formed else company_bid("US-PTIN-FIRM", f"{w}|{s}"); web = re.sub(r"^https?://|/.*$", "", web); web = web if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", web) else None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": "US", "region": s, "city": town, "postcode": zc if len(zc) == 5 else None, "website": web, "activity": "Prepares tax returns (registered with the Internal Revenue Service)", "ev": ev})); st["firms"] += 1; st["firms with a company form"] += formed; st["firms, " + ("carry the person's name" if named else "one preparer alone")] += 1
    for x, role, cf in take: i = person_bid(f"US-PTIN:{w}|{s}|{' '.join(sorted(norm(x[1])))}"); W.put("entities", i, {"bid": i, "kind": "person", "name": x[1].title() if x[1].isupper() or x[1].islower() else x[1], "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "officer_of", "role": role + (f" ({PROF[x[5]]})" if x[5] in PROF else ""), "as_of": as_of, "status": "active", "basis": "source_states", "conf": cf, "method": "unresolved_local", "ev": ev})
if not TEST and st["firms"] < 90_000: raise SystemExit("too few firms read: nothing written")
W.close(dict(st))
