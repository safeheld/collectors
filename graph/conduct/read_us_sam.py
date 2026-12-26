"""us-excluded: United States, General Services Administration, SAM.gov "Exclusions Public Extract V2": every party currently barred from federal contracts and assistance, by any federal agency
(debarments, suspensions, voluntary exclusions, health-programme exclusions). One CSV in a zip, refreshed daily, opened without an account. US government work (public domain).
Rows entered by the Treasury sanctions office (OFAC) are left out: sanctions are already held. Firms keep city, state and country; a person keeps name, state and country only (no street, no ZIP).
The Unique Entity ID and CAGE code are kept as US-UEI / US-CAGE: both are business identifiers. Run: python3 -I read_us_sam.py   (LIMIT=2000 for a sample)."""
import csv, io, json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
LIST = "https://sam.gov/api/prod/fileextractservices/v1/api/listfiles?random=1&domain=Exclusions/Public%20V2&privacy=Public"
newest = json.loads(get(LIST))["_embedded"]["customS3ObjectSummaryList"][0]["key"]
z = zipfile.ZipFile(fetch("https://sam.gov/api/prod/fileextractservices/v1/api/download/" + newest.replace(" ", "%20") + "?privacy=Public", "sam_exclusions.zip"))
O = Out("us-excluded", 100000); AG = {"HHS": "Department of Health and Human Services", "OPM": "Office of Personnel Management", "DOJ": "Department of Justice", "HUD": "Department of Housing and Urban Development", "EPA": "Environmental Protection Agency", "ICE": "Immigration and Customs Enforcement"}
ISO3 = {"USA": "US", "CAN": "CA", "GBR": "GB", "MEX": "MX", "CHN": "CN", "DEU": "DE", "FRA": "FR", "IND": "IN", "ARE": "AE", "AFG": "AF", "IRQ": "IQ", "PAK": "PK", "KOR": "KR", "JPN": "JP", "ITA": "IT", "ESP": "ES", "NLD": "NL", "CHE": "CH", "TUR": "TR", "RUS": "RU", "KWT": "KW", "PHL": "PH", "COL": "CO", "BRA": "BR", "AUS": "AU", "ISR": "IL", "NGA": "NG", "SGP": "SG", "HKG": "HK"}
for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace")):
    if O.full(): break
    if r["Excluding Agency"].strip() == "OFAC": O.st["left out: sanctions office rows"] += 1; continue
    cls = r["Classification"].strip(); person = cls == "Individual"; nm = clean(" ".join(r[k] for k in ("First", "Middle", "Last", "Suffix"))) if person else clean(r["Name"])
    if cls == "Vessel": O.st["left out: vessels"] += 1; continue
    ag = r["Excluding Agency"].strip(); f, t = day(r["Active Date"]), day(r["Termination Date"])   # 2019-09-30; "Indefinite" gives no end date
    typ = clean(r["Exclusion Type"]); how = "suspended" if "roceedings Pending" in typ else "debarred"; uei, cage = r["Unique Entity ID"].strip(), r["CAGE"].strip()
    O.put(f, "US " + AG.get(ag, ag or "federal agency"), nm, how, "health programmes" if ag in ("HHS", "OPM") else "federal contracts", None, "https://sam.gov/search/?index=ex&page=1&sfm%5BsimpleSearch%5D%5BkeywordRadio%5D=ALL&sfm%5Bstatus%5D%5Bis_active%5D=true",
          f"Excluded from US federal contracts and assistance ({typ or 'exclusion'}; {clean(r['Exclusion Program'])}){', until ' + t if t else ', no end date'}", "USD", ISO3.get(r["Country"].strip(), r["Country"].strip() or None), t,
          kind="person" if person else "company", id="US-UEI:" + uei if uei and not person else None, cage=cage if cage and not person else None, ref=r["SAM Number"].strip(), region=r["State / Province"].strip(), city=None if person else clean(r["City"]).title())
O.close()
