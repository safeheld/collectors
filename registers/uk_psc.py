"""UK people with significant control: free bulk snapshot (JSON lines inside zip parts).
Keeps company number, controller kind, name, nature of control (ownership bands), dates, and for corporate
controllers their registration number and country. People's dates of birth are kept as month and year only, as published."""
import json, re, sys, os, time, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from chunks import Chunker
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
base = "https://download.companieshouse.gov.uk/"
page = urllib.request.urlopen(urllib.request.Request(base + "en_pscdata.html", headers=UA), timeout=60).read().decode()
parts = sorted(set(re.findall(r'(psc-snapshot-\d{4}-\d{2}-\d{2}_\d+of\d+\.zip)', page)))
if not parts: parts = sorted(set(re.findall(r'(persons-with-significant-control-snapshot-\d{4}-\d{2}-\d{2}\.zip)', page)))
print("parts", len(parts), flush=True)
stamp = re.search(r"\d{4}-\d{2}-\d{2}", parts[0]).group(0)
c = Chunker(f"src/uk-psc/{stamp}")
for p in parts:
    urllib.request.urlretrieve(base + p, "/tmp/psc.zip")
    z = zipfile.ZipFile("/tmp/psc.zip")
    for n in z.namelist():
        with z.open(n) as fh:
            for line in fh:
                try: j = json.loads(line)
                except Exception: continue
                d = j.get("data") or {}
                if "company_number" not in j: continue
                ident = d.get("identification") or {}
                dob = d.get("date_of_birth") or {}
                c.add({"num": j["company_number"], "kind": d.get("kind"), "name": d.get("name"),
                       "control": d.get("natures_of_control"), "from": d.get("notified_on"), "to": d.get("ceased_on"),
                       "nat": d.get("nationality"), "res": d.get("country_of_residence"),
                       "dob": f"{dob.get('year','')}-{dob.get('month','')}" if dob else None,
                       "reg_no": ident.get("registration_number"), "reg_country": ident.get("country_registered") or ident.get("place_registered"),
                       "legal_form": ident.get("legal_form"), **({"statement": d["statement"]} if d.get("statement") else {})})   # a company with no one to name says so, or says why it cannot name them
    os.remove("/tmp/psc.zip"); print("done", p, flush=True)
c.close({"source": base + "en_pscdata.html", "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
