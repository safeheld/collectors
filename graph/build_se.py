"""Sweden into the graph from Bolagsverket's open bulk file: every registered organisation (number, name, form,
registration and deregistration dates, city, postcode). Sole traders (form E, keyed by personal number) are left out."""
import csv, io, os, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "se"})[-1]
blob = b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{day}/se/bolagsverket_bulkfil.zip.part")))
W = Writer("se-v1", ["entities", "ids", "links"]); st = collections.Counter(); seen = set()
z = zipfile.ZipFile(io.BytesIO(blob))
for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="ignore"), delimiter=";"):
    form = (r.get("organisationsform") or "").split("$")[0].replace("-ORGFO", "")
    if form == "E": st["sole_traders_skipped"] += 1; continue
    num = (r.get("organisationsidentitet") or "").split("$")[0].strip()
    if not (num.isdigit() and len(num) == 10) or num in seen: continue
    seen.add(num)
    name = (r.get("organisationsnamn") or "").split("|")[0].split("$")[0] or None
    adr = (r.get("postadress") or "").split("$") + [""] * 5
    b = company_bid("SE-ORGNR", num)
    W.put("entities", b, {"bid": b, "kind": "company", "name": name, "ids": [f"SE-ORGNR:{num}"], "country": "SE", "legal_form": form,
                          "founded": r.get("registreringsdatum") or None, "status": "deregistered" if r.get("avregistreringsdatum") else "active",
                          "dissolved": r.get("avregistreringsdatum") or None, "city": adr[2] or None, "postcode": adr[3] or None, "ev": {"src": "se-bolagsverket", "seen": day}})
    W.put("ids", b, {"id": f"SE-ORGNR:{num}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["active"] += not r.get("avregistreringsdatum")
W.close(dict(st))
