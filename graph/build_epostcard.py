"""epostcard-v1: who runs America's small charities, clubs, churches and associations: the principal officer each one names in its yearly electronic notice (Form 990-N, for organisations with receipts up to 50,000 dollars; whole file, renewed weekly), and, for the others, the officer to whose attention the tax office writes
(in-care-of name on the exempt organisations master file). Internal Revenue Service, US government work, public domain: https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads . The organisation is its employer number, the same record as in usx-v1 and irs990-v1.
Kept: name, number, town, state, ZIP code, website, officer's name, year. Never kept: any street. Prints counts only.   Usage: build_epostcard.py [test]"""
import collections, csv, io, os, re, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from usperson import person
st = collections.Counter(); URL = "https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads"; p = os.path.join(tempfile.mkdtemp(), "e.zip"); curl("https://apps.irs.gov/pub/epostcard/data-download-epostcard.zip", 900, p); z = zipfile.ZipFile(p); W = writer("epostcard-v1"); OLD = int(DAY[:4]) - 3; done = set(); us = lambda s: iso(re.sub(r"-", "/", s))
def put(e, name, town, state, zc, web, who, role, day, live, src, conf):
    b = company_bid("US-EIN", e); ev = {"src": src, "seen": DAY, "url": URL}; web = re.sub(r"(?i)^https?://|/.*$", "", web or "").lower(); web = web if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}", web) else None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": [f"US-EIN:{e}"], "country": "US", "region": state, "city": town, "postcode": zc if len(zc) == 5 else None, "website": web, "historic": None if live else True, "ev": ev})); W.put("ids", b, {"id": f"US-EIN:{e}", "bid": b, "method": "official_id"})
    x = person_bid(f"US-EIN-LOCAL:{e}|{' '.join(sorted(norm(who)))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "country": "US", "method": "unresolved_local"})
    link(W, {"from": x, "to": b, "type": "officer_of", "role": role, "as_of": day, "status": "active" if live else "recorded", "basis": "source_states", "conf": conf, "method": "unresolved_local", "ev": ev}); st["NAMED"] += 1; st["NAMED, " + role] += 1
for l in io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", "replace"):
    r = [clean(x) for x in l.rstrip("\n").split("|")]
    if len(r) < 23 or not re.fullmatch(r"\d{9}", r[0]) or r[0] in done: st["lines left out"] += 1; continue
    st["small organisations"] += 1; who = person(r[8]) if r[8] else None; live = r[1].isdigit() and int(r[1]) >= OLD and r[4].upper() != "T"
    if not who: st["no usable officer"] += 1; continue
    done.add(r[0]); put(r[0], r[2], r[18].title() or None, r[20] if len(r[20]) == 2 else None, re.sub(r"\D", "", r[21])[:5], r[7], who, "Principal officer", us(r[6]) if r[6] else None, live, "us-irs-990n", 0.95)
print(dict(st), flush=True)
for k in (1, 2, 3, 4):
    for r in csv.DictReader(io.StringIO(curl(f"https://www.irs.gov/pub/irs-soi/eo{k}.csv").decode("utf-8", "replace"))):
        e = clean(r["EIN"]).zfill(9); st["on the master file"] += 1; who = person(clean(r["ICO"])) if clean(r["ICO"]) else None
        if e in done or not who: st["master file, named above" if e in done else "master file, no usable person"] += 1; continue
        done.add(e); put(e, clean(r["NAME"]), clean(r["CITY"]).title() or None, r["STATE"] or None, r["ZIP"][:5], None, who, "Officer to whom the tax office writes", None, True, "us-irs-eobmf", 0.8)
if not TEST and st["NAMED"] < 1_300_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
