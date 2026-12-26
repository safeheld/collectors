"""lt-v1: every legal entity on Lithuania's register (Registru centras, JAR): official number and name. The register publishes it as open data under CC BY (data.gov.lt); its own site turns this machine away, so, with the owner's approval of 26 December 2026,
this reads the openly licensed copy at huggingface.co/datasets/companies-directory/lithuania-companies-official (CC BY 4.0). No directors, no owners, no address; the status is a code the copy does not explain, so none is given. Prints counts only.
Usage: build_lt.py [test]"""
import collections, csv, gzip, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
R = "https://huggingface.co/datasets/companies-directory/lithuania-companies-official/"; st = collections.Counter(); T = "/tmp/lt.csv.gz"
about = curl(R + "raw/main/README.md").decode(); as_of = re.search(r"\*\*Snapshot\*\* \| (\d{4}-\d\d-\d\d)", about).group(1); want = int(re.search(r"\*\*Records\*\* \| ([\d,]+)", about).group(1).replace(",", ""))
if "CC-BY (data.gov.lt)" not in about: raise SystemExit("the licence line has changed: nothing written")
curl(R + "resolve/main/lt-companies-official.csv.gz", 1800, T); W = writer("lt-v1"); seen = set(); n = 0
FORM = [(r"\bUAB\b|UŽDAROJI AKCINĖ", "Private limited company"), (r"\bAB\b|^AKCINĖ BENDROVĖ", "Public limited company"), (r"\bMB\b|MAŽOJI BENDRIJA", "Small partnership"), (r"\bVŠĮ\b|VIEŠOJI ĮSTAIGA", "Public institution"), (r"\bIĮ\b|INDIVIDUALI ĮMONĖ", "Individual enterprise"), (r"ASOCIACIJA", "Association"), (r"\bKŪB\b|KOOPERATIN|KOOPERATYV", "Cooperative")]
for r in csv.DictReader(gzip.open(T, "rt", encoding="utf-8", errors="replace")):
    n += 1; i, nm = re.sub(r"\D", "", r["reg_number_raw"]), unicodedata.normalize("NFC", clean(r["legal_name_norm"])).strip(' "')
    if not re.fullmatch(r"\d{7,9}", i) or i in seen: st["no number, or twice"] += 1; continue
    seen.add(i)
    if len(nm) < 3 or nm in ("INDIVIDUALI ĮMONĖ", "ASOCIACIJA", "BENDRIJA"): st["no name of its own"] += 1; continue
    b = company_bid("LT-REG", i); form = next((f for p, f in FORM if re.search(p, nm)), None)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"LT-REG:{i}"], "country": "LT", "legal_form": form, "ev": {"src": "lt-registru-centras", "as_of": as_of, "seen": DAY, "url": "https://data.gov.lt/"}})); W.put("ids", b, {"id": f"LT-REG:{i}", "bid": b, "method": "official_id"}); st["companies"] += 1; st[form or "form not in the name"] += 1
if n != want: raise SystemExit(f"{n} rows, {want} stated: nothing written")
W.close({**dict(st), "as_of": as_of})
