"""us2-v1: state registers of the United States that publish their whole file openly and are not in us-v1. Iowa: Secretary of State, active business entities, data.iowa.gov, Creative Commons Attribution 4.0.
Registered agents are not kept (most are people). Counts only are printed."""
import csv, io, os, sys, zipfile, collections, re, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
F = sys.argv[1] if len(sys.argv) > 1 else "/tmp/iowa.zip"
if not os.path.exists(F):
    with urllib.request.urlopen(urllib.request.Request("https://idh-be.iowa.gov/api/v1/datasets/554/rows.csv", headers={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}), timeout=600) as r, open(F, "wb") as o: o.write(r.read())
W = Writer("us2-v1", ["entities", "ids", "links"]); st = collections.Counter(); day = time.strftime("%Y-%m-%d"); USST = {"USA", "US", "UNITED STATES", ""}
z = zipfile.ZipFile(F); url = "https://data.iowa.gov/catalog/dataset/554"
for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8-sig")):
    rid, nm = (r["corp_number"] or "").strip(), re.sub(r"\s+", " ", r["legal_name"] or "").strip()
    if not rid or not nm: st["no name"] += 1; continue
    typ = re.sub(r"^\d+ - ", "", r["corporation_type"] or "").strip().capitalize(); b = company_bid("US-IA", rid); foreign = "Foreign" in typ or "foreign" in typ
    W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"US-IA:{rid}"], "country": "US", "region": "IA", "legal_form": typ.replace("Revised ", "").capitalize() or None, "status": "Active", "founded": (r["effective_date"] or "")[:10] or None,
                          **({"city": r["ho_city"].strip().title(), "postcode": (r["ho_zip"] or "").strip()[:10] or None, "state": (r["ho_state"] or "").strip() or None} if (r["ho_city"] or "").strip() and (r["ho_country"] or "").strip().upper() in USST else {}),
                          **({"branch_note": "Registered in Iowa, formed elsewhere"} if foreign else {}), "ev": {"src": "us-ia-sos", "seen": day, "url": url}})
    W.put("ids", b, {"id": f"US-IA:{rid}", "bid": b, "method": "official_id"}); st["companies_IA"] += 1; st["formed_elsewhere"] += foreign
if st["companies_IA"] < 300000: raise SystemExit(f"only {st['companies_IA']} companies read: nothing written")
W.close(dict(st)); print(dict(st))
