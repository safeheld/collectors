"""us-health-excluded: United States, Department of Health and Human Services, Office of Inspector General, List of Excluded Individuals and Entities (LEIE): people and businesses barred from
Medicare, Medicaid and every federal health programme (fraud convictions, patient abuse, licence loss). One CSV, refreshed monthly, US government work (public domain).
Businesses keep city, state and the National Provider Identifier (a business number). People keep name and state only: the date of birth, street and UPIN columns are never read.
Run: python3 -I read_us_leie.py   (LIMIT=2000 for a sample)."""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
WHY = {"1128a1": "conviction for a programme-related crime", "1128a2": "conviction for patient abuse or neglect", "1128a3": "felony conviction for health care fraud", "1128a4": "felony conviction for controlled substances", "1128b4": "licence revoked, suspended or surrendered",
       "1128b14": "default on a health education loan", "1128b1": "misdemeanour conviction for health care fraud", "1128b2": "conviction for obstructing an investigation", "1128b5": "excluded or suspended by a federal or state health programme", "1128b7": "fraud, kickbacks and other prohibited activities", "1128b8": "entity controlled by a sanctioned person", "1128b15": "person controlling a sanctioned entity"}
O = Out("us-health-excluded", 60000)
for r in csv.DictReader(open(fetch("https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv", "leie.csv"), encoding="latin-1")):
    if O.full(): break
    biz = clean(r["BUSNAME"]); nm = biz or clean(f"{r['FIRSTNAME']} {r['MIDNAME']} {r['LASTNAME']}"); code = r["EXCLTYPE"].strip(); npi = r["NPI"].strip()
    O.put(day(r["EXCLDATE"]), "US Department of Health and Human Services, Inspector General", nm, "debarred", "health programmes", None, "https://exclusions.oig.hhs.gov/",
          f"Excluded from US federal health programmes: {WHY.get(code, 'section ' + code)} ({clean(r['GENERAL']).lower()}{', ' + clean(r['SPECIALTY']).lower() if clean(r['SPECIALTY']) else ''})", "USD", "US", None,
          kind="company" if biz else "person", id="US-NPI:" + npi if biz and npi.strip("0") else None, region=r["STATE"].strip(), city=clean(r["CITY"]).title() if biz else None, basis=code)
O.close()
