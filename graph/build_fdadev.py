"""us-fda-devices-v1: who makes medical devices for whom. Every maker of medical devices sold in the United States must register its site with the
Food and Drug Administration and name its US importers; every importer must name the foreign makers it buys from. The FDA publishes both lists in
full (Establishment Registration and Device Listing files, US government work, public domain, refreshed weekly).
Links: importer buys_from maker, with who declared it (the maker, the importer or both). Each registered site carries its permanent FDA site
number (FEI) and its registration number; each is tied to the firm that owns or operates it. Importers that are not registered themselves
(brokers, consignees) carry a D-U-N-S number when the maker gave one, and are kept only when the name shows an organisation.
Emails, telephone numbers and street addresses in the files are not read. Prints counts only.
Run: python3 build_fdadev.py [folder holding the five zip files]; without a folder the files are fetched first."""
import csv, io, os, re, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supply_shape import *
BASE = "https://www.accessdata.fda.gov/premarket/ftparea/"; PAGE = "https://www.fda.gov/medical-devices/device-registration-and-listing/establishment-registration-and-medical-device-listing-files-download"
FILES = ["Registration", "Owner_Operator", "Reg_Imp_ID_by_Manu", "Manu_ID_by_Imp", "Non_Reg_Imp_ID_by_Manu"]
DIR = ARGS[0] if ARGS else "/tmp/fda"
os.makedirs(DIR, exist_ok=True)
for f in FILES:
    if not os.path.exists(f"{DIR}/{f}.zip"): fetch(BASE + f + ".zip", out=f"{DIR}/{f}.zip")
def rows(f):
    z = zipfile.ZipFile(f"{DIR}/{f}.zip"); t = io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1", newline="")
    rd = csv.reader(t, delimiter="|", quoting=csv.QUOTE_NONE); head = next(rd)
    for r in rd:
        if len(r) >= len(head) - 1: yield dict(zip(head, r))
W = writer("us-fda-devices-v1"); st = collections.Counter(); ev = {"src": "us-fda-device-registration", "url": PAGE, "seen": DAY}
SITE = {}   # FDA's internal key of a registration -> permanent ID
for r in rows("Registration"):
    fei, reg, nm = re.sub(r"\D", "", r["FEI_NUMBER"]), re.sub(r"\D", "", r["REGISTRATION_NUMBER"]), clean(r["NAME"])
    if not nm or not (fei or reg): st["site_without_number"] += 1; continue
    b = company_bid("US-FDA-FEI", fei) if fei else company_bid("US-FDA-REG", reg); SITE[r["REG_KEY"]] = b; ids = [x for x in (f"US-FDA-FEI:{fei}" if fei else None, f"US-FDA-REG:{reg}" if reg else None) if x]
    cc = r["ISO_COUNTRY_CODE"].strip().upper()
    W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm, "ids": ids, "country": cc if re.fullmatch(r"[A-Z]{2}", cc) else None, "city": clean(r["CITY"]).title() or None, "region": r["STATE_ID"].strip() or None,
                                              "site_note": "Registered medical device site" + (", initial importer" if r["INITIAL_IMPORTER_FLAG"] == "Y" else ""), "registered_until": r["REG_EXPIRY_DATE_YEAR"].strip() or None, "ev": ev}.items() if v})
    for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
    st["sites"] += 1; st["sites_outside_us"] += cc != "US"
OWN = set()
for r in rows("Owner_Operator"):
    s = SITE.get(r["REG_KEY"]); n = re.sub(r"\D", "", r["OWNER_OPERATOR_NUMBER"]); nm = clean(r["FIRM_NAME"])
    if not s or not n or not nm: continue
    o = company_bid("US-FDA-OO", n)
    if o not in OWN: OWN.add(o); W.put("entities", o, {"bid": o, "kind": "company", "name": nm, "ids": [f"US-FDA-OO:{n}"], "ev": ev}); W.put("ids", o, {"id": f"US-FDA-OO:{n}", "bid": o, "method": "official_id"}); st["owner_operators"] += 1
    W.put("links", o, {"from": o, "to": s, "type": "branch_parent_of", "class": "owner_or_operator_of_site", "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["owner_site_links"] += 1
PAIR = collections.defaultdict(set)   # (importer, maker) -> who declared it
for r in rows("Reg_Imp_ID_by_Manu"):
    i, m = SITE.get(r["IMPORTER_REG_KEY"]), SITE.get(r["ESTABLISHMENT_REG_KEY"])
    if i and m and i != m: PAIR[(i, m)].add("maker")
    else: st["pair_with_unknown_site"] += 1
for r in rows("Manu_ID_by_Imp"):
    i, m = SITE.get(r["REG_KEY"]), SITE.get(r["MANUFACTURER_REG_KEY"])
    if i and m and i != m: PAIR[(i, m)].add("importer")
    else: st["pair_with_unknown_site"] += 1
for (i, m), who in PAIR.items():
    l = {"from": i, "to": m, "type": "buys_from", "class": "medical_device_import", "status": "active", "declared_by": "both" if len(who) == 2 else next(iter(who)), "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}
    W.put("links", i, l); st["importer_maker_links"] += 1; st["declared_by_both"] += len(who) == 2
seen = set(); NR = set()
for r in rows("Non_Reg_Imp_ID_by_Manu"):
    m = SITE.get(r["ESTABLISHMENT_REG_KEY"]); nm = clean(r["BUSINESS_NAME"]); duns = re.sub(r"\D", "", r["DUNS_NUM"]); c = clean(r["COUNTRY_NAME"]).title()
    if not m or not nm: continue
    if not is_org(nm) and not re.fullmatch(r"\d{9}", duns): st["unregistered_importer_may_be_a_person_left_out"] += 1; continue
    x = company_bid("DUNS", duns) if re.fullmatch(r"\d{9}", duns) else company_bid("FOREIGN-NAME", f"{c}|{' '.join(norm(nm))}")
    if x not in NR:
        NR.add(x); W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "company", "name": nm, "ids": [f"DUNS:{duns}"] if re.fullmatch(r"\d{9}", duns) else None, "country_name": c or None, "city": clean(r["CITY"]).title() or None, "identity": "unresolved", "ev": ev}.items() if v}); st["unregistered_importers"] += 1
        if re.fullmatch(r"\d{9}", duns): W.put("ids", x, {"id": f"DUNS:{duns}", "bid": x, "method": "official_id"})
    if (x, m) in seen: continue
    seen.add((x, m)); W.put("links", x, {"from": x, "to": m, "type": "buys_from", "class": "medical_device_import", "role": clean(r["IMPORTER_TYPE"]) or None, "status": "active", "declared_by": "maker", "basis": "source_states", "conf": 0.9, "method": "duns" if x.startswith("co_") and re.fullmatch(r"\d{9}", duns) else "name_as_published", "ev": ev}); st["unregistered_importer_links"] += 1
if st["sites"] < 20000 or st["importer_maker_links"] < 30000: raise SystemExit(f"only {st['sites']} sites and {st['importer_maker_links']} links read: nothing written")
W.close(dict(st)); print(dict(st))
