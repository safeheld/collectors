"""us-recalls: United States product safety. (1) Consumer Product Safety Commission: every recall since 1973 from its open recall interface, with the manufacturers, importers and distributors it names.
(2) Food and Drug Administration, openFDA "enforcement reports": every food, drug and medical-device recall since 2004 (2012 for devices in this file set) with the recalling firm, its city, state and
country, the class (Class I = a reasonable chance of serious harm or death) and the reason. Both are US government works; openFDA states CC0. Retailers named in a recall are not kept: selling a recalled
product is not conduct of the shop. A recall is a safety event, not a penalty: each row says so. Run: python3 -I read_us_recalls.py   (LIMIT=3000 for a sample; PARTS=cpsc,food,drug,device)."""
import io, json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
O = Out("us-recalls", 60000); PARTS = (os.environ.get("PARTS") or "cpsc,food,drug,device").split(","); CC = {"United States": "US", "Canada": "CA", "China": "CN", "Mexico": "MX", "India": "IN", "Germany": "DE", "United Kingdom": "GB", "Japan": "JP", "France": "FR", "Italy": "IT", "Korea (the Republic of)": "KR", "Ireland": "IE", "Switzerland": "CH", "Israel": "IL", "Australia": "AU", "Netherlands": "NL", "Taiwan": "TW", "Spain": "ES", "Sweden": "SE", "Denmark": "DK"}
if "cpsc" in PARTS:
    for r in json.load(open(fetch("https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart=1970-01-01", "cpsc.json"), encoding="utf-8")):
        if O.full(): break
        haz = clean("; ".join(h.get("Name") or "" for h in r.get("Hazards") or []))[:160]; made = [c.get("Country") for c in r.get("ManufacturerCountries") or [] if c.get("Country")]
        for role, key in (("manufacturer", "Manufacturers"), ("importer", "Importers"), ("distributor", "Distributors")):
            for f in r.get(key) or []:
                nm = clean(f.get("Name")); m = re.match(r"(.{2,90}?),? of ([A-Z][\w .'-]+(?:, [\w .]+)?)\.?$", nm); place = m.group(2) if m else None; nm = m.group(1) if m else nm
                if len(nm) > 110: O.st["left out: free text instead of a name"] += 1; continue
                O.put(day(r.get("RecallDate")), "US Consumer Product Safety Commission", nm, "recall", "product safety", None, r.get("URL"), f"Product recall ({role}): {clean(r.get('Title'))[:110]}. Hazard: {haz}", "USD", "US" if role != "manufacturer" or (made and made[0] in ("United States", "U.S.", "USA", "U.S.A.")) else None, None,
                      kind="company", ref=r.get("RecallNumber"), role=role, place=place, made_in=made[0] if made else None)
def results(path):   # the results array of an openFDA file, one object at a time, without loading the whole file
    z = zipfile.ZipFile(path); f = io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8"); dec = json.JSONDecoder(); buf = ""; started = False
    while True:
        chunk = f.read(1 << 20); buf += chunk
        if not started:
            i = buf.find('"results"')
            if i < 0:
                if not chunk: return
                continue
            buf = buf[buf.index("[", i) + 1:]; started = True
        while True:
            buf = buf.lstrip(" \r\n\t,")
            if not buf or buf[0] == "]": break
            try: obj, end = dec.raw_decode(buf)
            except ValueError: break
            yield obj; buf = buf[end:]
        if not chunk: return
for part in ("food", "drug", "device"):
    if part not in PARTS: continue
    p = fetch(f"https://download.open.fda.gov/{part}/enforcement/{part}-enforcement-0001-of-0001.json.zip", f"fda_{part}.zip")
    for r in results(p):
        if O.full(): break
        cls = clean(r.get("classification")); c = clean(r.get("country"))
        O.put(day(r.get("recall_initiation_date")), "US Food and Drug Administration", r.get("recalling_firm"), "recall", f"{part} safety", None, "https://www.accessdata.fda.gov/scripts/ires/index.cfm", f"{part.capitalize()} recall, {cls or 'class not stated'} ({clean(r.get('voluntary_mandated')) or 'basis not stated'}): {clean(r.get('reason_for_recall'))[:170]}", "USD", CC.get(c, c or None), None,
              kind="company", ref=r.get("recall_number"), region=clean(r.get("state")), city=clean(r.get("city")).title(), severity=cls, status=clean(r.get("status")))
    if part == "device" and not (len(sys.argv) > 1): os.remove(p)   # 92 MB: not kept
O.close()
