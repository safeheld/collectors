"""usbank-v1: who stands at the top of every US bank. The Federal Deposit Insurance Corporation (US government work, public domain) publishes each insured bank with the holding company at the top of its group
as the Federal Reserve records it (its number there, name and town), or says that the bank belongs to its depositors. https://api.fdic.gov/banks/institutions , renewed every working day.
Banks open today only. The bank is joined to its licence record by its certificate number. Prints counts only.   Usage: build_usbank.py [test]"""
import collections, json, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from concurrent.futures import ThreadPoolExecutor
import gzip
F = "NAME,CERT,CITY,STALP,ZIP,ESTYMD,WEBADDR,ASSET,MUTUAL,NAMEHCR,RSSDHCR,CITYHCR,STALPHCR,FED_RSSD,BKCLASS"; R, off, st = [], 0, collections.Counter()
while True:
    d = json.loads(curl("https://api.fdic.gov/banks/institutions?" + urllib.parse.urlencode({"filters": "ACTIVE:1", "fields": F, "limit": 1000, "offset": off, "format": "json", "sort_by": "CERT"}))); L = [x["data"] for x in d["data"]]; R += L; off += len(L)
    if not L or off >= d["meta"]["total"]: break
if len(R) < 3500 or len(R) != d["meta"]["total"]: raise SystemExit(f"{len(R)} banks read of {d['meta']['total']}: nothing written")
def lic(i):   # the licence record of each bank, by certificate number
    d = store.get(f"src/graph/licences-v1/links/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"FDIC cert ' in l: l = json.loads(l); out.append((l["reference"].split()[-1], l["from"]))
    return out
LIC = {}
if not TEST:
    for a in ThreadPoolExecutor(12).map(lic, range(NS)): LIC.update(a)
    if len(LIC) < 3000: raise SystemExit(f"only {len(LIC)} licence records found: nothing written")
W = writer("usbank-v1"); ev = {"src": "us-fdic", "seen": DAY, "url": "https://banks.data.fdic.gov/bankfind-suite/bankfind"}; seen = set(); CLASS = {"N": "National bank", "NM": "State bank", "SM": "State bank, Federal Reserve member", "SB": "Savings bank", "SA": "Savings association", "SL": "Savings association", "OI": "US branch of a foreign bank"}
def put(b, i, name, **k):
    if b in seen: return b
    seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": [i], "country": "US", **k, "ev": ev})); W.put("ids", b, {"id": i, "bid": b, "method": "official_id"}); return b
cap = lambda x: clean(x).title()
for r in R:
    c = str(r["CERT"]); st["banks open today"] += 1; b = put(company_bid("US-FDIC", c), f"US-FDIC:{c}", clean(r.get("NAME")), region=clean(r.get("STALP")), city=cap(r.get("CITY")), postcode=clean(r.get("ZIP"))[:5], founded=iso(r.get("ESTYMD")), website=clean(r.get("WEBADDR")), activity=CLASS.get(clean(r.get("BKCLASS"))) or "Bank", status="active",
        **({"ownership": "Owned by its depositors: it has no shareholders"} if str(r.get("MUTUAL")) == "1" else {})); st["owned by their depositors"] += str(r.get("MUTUAL")) == "1"
    if LIC.get(c): l = {"from": LIC[c], "to": b, "type": "same_as", "basis": "source_states", "state": "certain", "conf": 1.0, "method": "official_id_crossref", "ev": ev}; link(W, l); st["joined to the licence record"] += 1
    h, hn = re.sub(r"\D", "", str(r.get("RSSDHCR") or "")).lstrip("0"), clean(r.get("NAMEHCR"))
    if not h or not hn: st["no holding company stated"] += 1; continue
    p = put(company_bid("US-RSSD", h), f"US-RSSD:{h}", hn, region=clean(r.get("STALPHCR")) or None, city=cap(r.get("CITYHCR")) or None, activity="Bank holding company", **({} if clean(r.get("STALPHCR")) else {"country": None}))   # a holding company with no US state is a foreign bank: its country is not stated here
    link(W, {"from": p, "to": b, "type": "ultimate_parent_of", "role": "Holding company at the top of the bank's group, as the Federal Reserve records it", "status": "active", "as_of": DAY, "basis": "source_states", "conf": 1.0, "method": "register_record", "ev": ev}); st["banks with the holding company named"] += 1
st["holding companies"] = sum(1 for x in seen) - st["banks open today"]
W.close(dict(st))
