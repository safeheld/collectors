"""fr-full-v1: every business France's statistics office knows that the graph does not hold yet: one-person businesses and companies that have closed (INSEE, Sirene, stock of legal units,
Licence Ouverte 2.0, new file every month). Kept: name, SIREN number, status, legal form, start date, line of business. Not kept: address, date of birth, sex, pseudonym.
Anyone who has asked INSEE not to be shown (statutDiffusion P) is left out altogether. Prints counts only."""
import collections, csv, gzip, io, json, os, sys, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
csv.field_size_limit(10**7); F = "/tmp/sirene.zip"; URL = "https://www.data.gouv.fr/fr/datasets/r/825f4199-cadd-486c-ac46-a65a8ea1a047"
if not os.path.exists(F):
    with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}), timeout=900) as r, open(F, "wb") as o:
        while (b := r.read(1 << 22)): o.write(b)
have = bytearray(125_000_000)   # one bit for each possible nine-digit number: the companies already held
n0 = 0
for i in range(NS):
    for line in gzip.decompress(store.get(f"src/graph/fr-v1/ids/{i:03d}.jl.gz")).decode().split("\n"):
        j = line.find('FR-SIREN:'); s = line[j + 9:j + 18]
        if j > 0 and s.isdigit(): k = int(s); have[k >> 3] |= 1 << (k & 7); n0 += 1
print("already held", n0, flush=True); assert n0 > 9_000_000
W = Writer("fr-full-v1", ["entities", "ids"]); st = collections.Counter(); z = zipfile.ZipFile(F); day = "%04d-%02d-%02d" % max(x.date_time for x in z.infolist())[:3]
FORM = {"10": "One-person business", "21": "Undivided estate", "22": "De facto company", "23": "Partnership", "52": "General partnership (SNC)", "53": "Limited partnership (SCS)", "54": "Private limited company (SARL)", "55": "Public limited company (SA)", "56": "Public limited company (SA)", "57": "Simplified company (SAS)", "65": "Civil company", "92": "Association", "93": "Foundation"}
RD = csv.DictReader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))), encoding="utf-8", newline=""))
NEED = ["siren", "statutDiffusionUniteLegale", "categorieJuridiqueUniteLegale", "denominationUsuelle1UniteLegale", "prenomUsuelUniteLegale", "prenom1UniteLegale", "nomUsageUniteLegale", "nomUniteLegale", "denominationUniteLegale", "sigleUniteLegale", "dateCreationUniteLegale", "etatAdministratifUniteLegale", "activitePrincipaleUniteLegale", "dateDebut"]
gone = [c for c in NEED if c not in RD.fieldnames]
if gone: raise SystemExit(f"the file's columns have changed, nothing written: {gone}")
for r in RD:
    s = r["siren"].strip(); st["in the file"] += 1
    if len(s) != 9 or not s.isdigit(): continue
    if r["statutDiffusionUniteLegale"] != "O": st["asked not to be shown"] += 1; continue
    k = int(s)
    if have[k >> 3] >> (k & 7) & 1: st["held already"] += 1; continue
    cj = r["categorieJuridiqueUniteLegale"]; one = cj.startswith("1"); nd = lambda x: (x or "").strip() if (x or "").strip() not in ("", "[ND]") else ""
    usual = next((nd(r.get(c)) for c in ("denominationUsuelle1UniteLegale", "denominationUsuelle2UniteLegale", "denominationUsuelle3UniteLegale") if nd(r.get(c))), None)
    nm = " ".join(x for x in (nd(r["prenomUsuelUniteLegale"]) or nd(r["prenom1UniteLegale"]), nd(r["nomUsageUniteLegale"]) or nd(r["nomUniteLegale"])) if x) if one else nd(r["denominationUniteLegale"]) or usual or nd(r["sigleUniteLegale"])
    if not nm or len(nm) < 2: st["no name"] += 1; continue
    b = company_bid("FR-SIREN", s); d = r["dateCreationUniteLegale"]; e = {"bid": b, "kind": "company", "name": nm, "ids": [f"FR-SIREN:{s}"], "country": "FR", "status": "active" if r["etatAdministratifUniteLegale"] == "A" else "closed", "legal_form": FORM.get(cj[:2]) or cj or None, "founded": d if d and d > "1900-01-01" else None,
        "activity": r["activitePrincipaleUniteLegale"] or None, "trading_name": usual if usual and usual != nm else None, "ev": {"src": "fr-insee-sirene", "seen": day}}
    if one: e["one_person"] = True; st["one-person"] += 1
    else: st["companies and other bodies"] += 1
    if e["status"] == "closed": e["ended"] = r["dateDebut"] if r.get("dateDebut") and r["dateDebut"] > "1950" else None; st["closed"] += 1
    W.put("entities", b, {k: v for k, v in e.items() if v is not None}); W.put("ids", b, {"id": f"FR-SIREN:{s}", "bid": b, "method": "official_id"}); st["added"] += 1
    if st["in the file"] % 5_000_000 == 0: print(dict(st), flush=True)
if st["added"] < 10_000_000: raise SystemExit(f"only {st['added']} added: nothing written")
os.remove(F); W.close(dict(st)); print(dict(st))
