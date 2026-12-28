"""txsales-v1: Texas, the owner behind the trade name: every person who holds an active sales tax permit in his own name and the shops and businesses he runs under it, and the partners' names of partnerships. Texas Comptroller of Public Accounts, Active Sales Tax Permit Holders, public domain, renewed weekly: https://data.texas.gov/d/jrea-zgmq .
Companies on the same list are in us-v1 (franchise tax list) and are left alone here. Kept: trade name, kind of business, town, ZIP code, first sales day, owner's name. Never kept: any street, or the taxpayer number of a private person. Prints counts only.   Usage: build_txsales.py [test]"""
import collections, hashlib, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from usperson import person
import csv, io, urllib.parse
st = collections.Counter(); W = writer("txsales-v1"); URL = "https://data.texas.gov/d/jrea-zgmq"; ev = {"src": "us-tx-cpa-sales", "seen": DAY, "url": URL}; seen = set(); off = 0; PAGE = 100_000
while True:
    rows = list(csv.DictReader(io.StringIO(curl("https://data.texas.gov/resource/jrea-zgmq.csv?" + urllib.parse.urlencode({"$select": "taxpayer_number,outlet_number,taxpayer_name,outlet_name,outlet_city,outlet_zip_code,outlet_state,outlet_first_sales_date,outlet_naics_code", "$where": "taxpayer_organization_type='IS'", "$limit": PAGE, "$offset": off, "$order": ":id"}), 900).decode("utf-8-sig", "replace")))); off += len(rows)
    for r in rows:
        st["shops"] += 1; raw = clean(r["taxpayer_name"]); nm = clean(r["outlet_name"]); who = person(raw)
        if not who or len(nm) < 3: st["no usable name"] += 1; continue
        own = set(norm(nm)) <= set(norm(raw)); k = hashlib.sha1(f"TX-SALES|{r['taxpayer_number']}|{r['outlet_number']}".encode()).hexdigest()[:20]; b = company_bid("US-TX-SALES", k)   # the taxpayer number itself is not kept
        if b in seen: continue
        seen.add(b); zc = re.sub(r"\D", "", r["outlet_zip_code"])[:5]; st["businesses"] += 1; st["under the owner's own name"] += own
        W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True, "name": nm, "country": "US", "region": r["outlet_state"] or "TX", "city": clean(r["outlet_city"]).title() or None, "postcode": zc if len(zc) == 5 else None, "founded": iso(r["outlet_first_sales_date"]), "legal_form": "One-person business", "status": "active", "ev": ev}))
        x = person_bid(f"US-TX-SALES:{hashlib.sha1(('TXP|' + r['taxpayer_number']).encode()).hexdigest()[:20]}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "country": "US", "method": "unresolved_local"})
        link(W, {"from": x, "to": b, "type": "controls", "role": "Owner (sole owner, holder of the sales tax permit)", "status": "active", "basis": "source_states", "conf": 0.97, "method": "unresolved_local", "ev": ev})
    if len(rows) < PAGE or TEST: break
if not TEST and st["businesses"] < 150_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
