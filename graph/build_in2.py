"""in2-v1: every company registered in India, as the register stood in October 2026 (we hold the government's own file of March 2015 as in-v1). Source: Ministry of Corporate Affairs, Registrar of Companies-wise
Company Master Data, published on data.gov.in under the Government Open Data License - India, which allows business use and passing on with the source named. data.gov.in closes its pages to programs, so this reads the
open copy at huggingface.co/datasets/companies-directory/india-companies-official (compiled under CC BY 4.0, renewed every quarter), which carries the official 21-character number (CIN), the name, the status, the state and the town.
Checked on 26 December 2026 against the government's own Goa file: 7,279 of its 7,352 companies are there, 7,115 under the same name. No directors, no owners, no partnerships (LLP). The year of formation is read from the number itself.
Same identity as in-v1 (IN-CIN), so the two builds meet; this one is the newer. Prints counts only.   Usage: build_in2.py [test] [in-companies-official.csv.gz]"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import gzip
R = "https://huggingface.co/datasets/companies-directory/india-companies-official/"; st = collections.Counter(); by = collections.Counter(); TMP = "/tmp/in2.csv.gz"
about = curl(R + "raw/main/README.md").decode(); as_of = re.search(r"\*\*Snapshot\*\* \| (\d{4}-\d\d-\d\d)", about).group(1); want = int(re.search(r"\*\*Records\*\* \| ([\d,]+)", about).group(1).replace(",", ""))
if "Government Open Data License" not in about: raise SystemExit("the licence line has changed: nothing written")
F = ARGS[0] if ARGS else TMP
if not ARGS: curl(R + "resolve/main/in-companies-official.csv.gz", 3600, TMP)
SAY = {"strike off": "Struck off", "under process of striking off": "Being struck off", "strike off-awaitingpublication": "Being struck off", "amalgamated": "Merged into another company", "converted to llp": "Converted to a partnership", "converted to llp and dissolved": "Converted to a partnership",
       "dissolved (liquidated)": "Liquidated", "under liquidation": "In liquidation", "under cirp": "In insolvency proceedings", "inactive for e-filing": "Inactive: filings overdue", "dormant under section 455": "Dormant", "not available for efiling": "Not available for filing",
       "dissolved under section 59(8)": "Dissolved", "dissolved under section 54": "Dissolved"}
FORM = {"PLC": "Public company", "PTC": "Private company", "OPC": "One person company", "NPL": "Not-for-profit company", "FTC": "Private company, subsidiary of a foreign company", "FLC": "Public company, subsidiary of a foreign company", "GOI": "Company owned by the Government of India",
        "SGC": "Company owned by a state government", "ULL": "Public company with unlimited liability", "ULT": "Private company with unlimited liability", "GAP": "Public company limited by guarantee", "GAT": "Private company limited by guarantee"}
W = writer("in2-v1"); seen = set(); n = 0
for r in csv.DictReader(gzip.open(F, "rt", encoding="utf-8", errors="replace")):
    n += 1; cin, nm = clean(r["reg_number_raw"]).upper(), clean(r["legal_name_norm"])
    if not re.fullmatch(r"[LUF]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}", cin): st["number not in the official form"] += 1; continue
    if not re.search(r"[A-Za-z]{2}", nm): st["no name"] += 1; continue
    if cin in seen: st["twice"] += 1; continue
    seen.add(cin); b = company_bid("IN-CIN", cin); y = int(cin[8:12]); s = clean(r["status"]); s = SAY.get(s.lower(), s or None); t = clean(r["addr_city"]); reg = clean(r["addr_region"])
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"IN-CIN:{cin}"], "country": "IN", "region": reg.title() if reg.isupper() else reg, "city": t.title() if len(t) > 2 else None, "legal_form": FORM.get(cin[12:15]), "status": s, "status_as_of": as_of,
        "founded": str(y) if 1840 <= y <= int(as_of[:4]) else None, "listed_note": "Listed on a stock exchange (first letter of its official number)" if cin[0] == "L" else None, "foreign_owned_note": "Its official number marks it as the subsidiary of a foreign company" if cin[12:15] in ("FTC", "FLC") else None,
        "ev": {"src": "in-mca-2026", "as_of": as_of, "seen": DAY, "url": "https://www.data.gov.in/resource/registrars-companies-roc-wise-company-master-data"}}))
    W.put("ids", b, {"id": f"IN-CIN:{cin}", "bid": b, "method": "official_id"}); st["companies"] += 1; by[s] += 1; st["foreign owned, by its number"] += cin[12:15] in ("FTC", "FLC"); st["listed, by its number"] += cin[0] == "L"; st["formed since April 2015"] += y > 2015
print("rows", n, "stated", want, by.most_common(12), flush=True)
if n != want: raise SystemExit("the file does not hold the number of rows its page states: nothing written")
if not TEST and st["companies"] < 3_000_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": as_of})
