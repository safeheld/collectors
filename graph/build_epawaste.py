"""us-epa-waste-v1: which company takes each US site's hazardous waste. Every shipment of hazardous waste in the United States travels on a
manifest that names the site that produced it and the treatment or disposal site that received it, each with its permanent EPA site number.
The Environmental Protection Agency publishes every manifest 90 days after receipt (RCRAInfo public export, e-Manifest table EM_MANIFEST,
15.4 million manifests from 2018 on; US government work, public domain, refreshed weekly).
Links: producing site buys_from receiving site, one per pair: number of shipments, total kilograms, first and last shipment date.
A producer without an EPA site number (the smallest producers, written "VSQG") is left out. Street addresses are not read. Prints counts only.
Run: python3 build_epawaste.py [part numbers 0 to 15 ...]; without a number every part is read (784 MB over the network, nothing kept on disk)."""
import csv, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supply_shape import *
PAGE = "https://rcrapublic.epa.gov/rcra-public-export/"; LIST = "https://rcrapublic.epa.gov/rcra-hwip/api/export/tables"
run = json.loads(fetch("https://rcrapublic.epa.gov/rcra-public-export/rest/api/v1/public/export/current/CSV", t=120))
key = next(f["s3Key"] for t in run["tables"] if t["tableName"] == "EM_MANIFEST" for f in t["files"]); URL = "https://s3.amazonaws.com/rcrainfo-ftp/" + key
M = remote_zip_members(URL); want = {int(a) for a in ARGS if a.isdigit()}; M = [m for i, m in enumerate(M) if not want or i in want]
EPA = re.compile(r"[A-Z]{2}[A-Z0-9]{10}$"); SITE, PAIR, st = {}, {}, collections.Counter()
day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"20[12]\d(0[1-9]|1[0-2])([0-2]\d|3[01])", d or "") else None
for m in M:
    it = (l.decode("utf-8", "replace") for l in remote_zip_lines(URL, m)); rd = csv.reader(it); head = next(rd); ix = {h: i for i, h in enumerate(head)}; n0 = st["manifests"]
    g = lambda r, k: r[ix[k]].strip() if ix[k] < len(r) else ""
    for r in rd:
        if len(r) < 30: continue
        st["manifests"] += 1; a, b = g(r, "GENERATOR ID").upper(), g(r, "DES FACILITY ID").upper()
        if not EPA.match(a): st["producer_without_site_number_left_out"] += 1; continue
        if not EPA.match(b) or a == b: st["no_receiving_site_or_same_site"] += 1; continue
        if a not in SITE: SITE[a] = (clean(g(r, "GENERATOR NAME")), g(r, "GENERATOR LOCATION STATE"), clean(g(r, "GENERATOR LOCATION CITY")).title())
        if b not in SITE: SITE[b] = (clean(g(r, "DES FACILITY NAME")), g(r, "DES FAC LOCATION STATE"), clean(g(r, "DES FAC LOCATION CITY")).title())
        d = day(g(r, "SHIPPED DATE")); add(PAIR, (a, b), num(g(r, "TOTAL QUANTITY KG")), 1, d, d)
    print(m[0], "manifests", st["manifests"] - n0, "pairs so far", len(PAIR), flush=True)
if not TEST and st["manifests"] < 12_000_000: raise SystemExit(f"only {st['manifests']} manifests read: nothing written")
W = writer("us-epa-waste-v1"); ev = {"src": "us-epa-e-manifest", "url": PAGE, "seen": DAY}; done = set()
def site(i):
    b = company_bid("US-EPA-RCRA", i)
    if b not in done:
        nm, state, city = SITE[i]; done.add(b)
        W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm or i, "ids": [f"US-EPA-RCRA:{i}"], "country": "US" if not i.startswith("FC") else None, "region": state or None, "city": city or None, "site_note": "Hazardous waste site (EPA site number)", "ev": ev}.items() if v})
        W.put("ids", b, {"id": f"US-EPA-RCRA:{i}", "bid": b, "method": "official_id"}); st["sites"] += 1
    return b
for (a, b), v in PAIR.items():
    x, y = site(a), site(b)
    l = {"from": x, "to": y, "type": "buys_from", "class": "hazardous_waste_shipment", "status": "active", "shipments": v[1], "kg": round(v[0]), "first_seen": v[2], "last_seen": v[3], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}; W.put("links", x, l); shard(x) == shard(y) or W.put("links", y, l); st["producer_receiver_links"] += 1
W.close({"parts": [m[0] for m in M], **dict(st)}); print(dict(st))
