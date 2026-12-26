"""in-v1: India, Ministry of Corporate Affairs, Company Master Data, the file per state that the government publishes openly on data.gov.in (companies registered up to
March 2015; Government Open Data License - India, which allows business use with the source named). The registered office address is not kept (it is often a home).
The status is the one on file in March 2015 and every record says so. Counts only are printed. Run: python3 graph/build_in.py [folder with the csv files]; without a folder the files are fetched first, one at a time."""
import csv, glob, gzip, os, re, sys, time, collections, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
SRC = "https://data.gov.in/catalog/company-master-data"; SEEN = "2015-03-31"
ST = {"ACTIVE": "Active", "ACTV": "Active", "STRIKE OFF": "Struck off", "STRIKEOFF": "Struck off", "STOF": "Struck off", "UNDER PROCESS OF STRIKING OFF": "Being struck off", "UPSO": "Being struck off", "AMALGAMATED": "Merged into another company", "AMAL": "Merged into another company",
      "DISSOLVED": "Dissolved", "DISD": "Dissolved", "UNDER LIQUIDATION": "In liquidation", "ULQD": "In liquidation", "LIQUIDATED": "Liquidated", "LIQD": "Liquidated", "DORMANT": "Dormant", "DRMT": "Dormant", "CONVERTED TO LLP": "Converted to a partnership", "CLLP": "Converted to a partnership",
      "CONVERTED TO LLP AND DISSOLVED": "Converted to a partnership", "CLLD": "Converted to a partnership", "NOT AVAILABLE FOR EFILING": "Not available for filing", "NAEF": "Not available for filing"}
STATES = "Andaman_Nicobar Andhra_Pradesh Arunachal_Pradesh Assam Bihar Chandigarh Chhattisgarh Dadra_Nagar_Haveli Daman_Diu Delhi Goa Gujarat Haryana Himachal Jammu Jharkhand Karnataka Kerala Lakshadweep Madhya_Pradesh Maharashtra Manipur Meghalaya Mizoram Nagaland Odisha Puducherry Punjab Rajasthan Tamil_Nadu Telangana Tripura Uttar_Pradesh Uttarakhand West_Bengal".split()
DIR = sys.argv[1] if len(sys.argv) > 1 else "/tmp/in"
if not os.path.isdir(DIR):
    os.makedirs(DIR)
    for s in STATES:
        for k in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://data.gov.in/sites/default/files/dataurl15092015/company_master_data_upto_Mar_2015_{s}.csv", headers={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com", "Accept-Encoding": "gzip"}), timeout=1200) as r: d = r.read(); d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
                open(f"{DIR}/{s}.csv", "wb").write(d); break
            except Exception as e: print(s, type(e).__name__, flush=True); time.sleep(20)
        time.sleep(2)
W = Writer("in-v1", ["entities", "ids", "links"]); st = collections.Counter(); seen = set()
def day(x):
    m = re.match(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", x.strip()); return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(1)) <= 31 and 1800 < int(m.group(3)) < 2016 else None
def money(x):
    x = re.sub(r"[^\d.]", "", x or ""); v = float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else 0; return int(v) if v > 0 else None
for f in sorted(glob.glob(os.path.join(DIR, "*.csv"))):
    raw = open(f, "rb").read()
    if raw[:200].lstrip().lower().startswith(b"<!doctype"): st["no file"] += 1; continue
    try: t = raw.decode("utf-8-sig")
    except UnicodeDecodeError: t = raw.decode("cp1252", "replace")
    rd = csv.reader(t.splitlines()); head = [h.strip().strip('"').upper() for h in next(rd)]; ix = {h: i for i, h in enumerate(head)}; n0 = st["companies"]
    g = lambda r, k: (r[ix[k]].strip() if k in ix and ix[k] < len(r) else "")
    for r in rd:
        cin, nm = re.sub(r"\s", "", g(r, "CORPORATE_IDENTIFICATION_NUMBER")).upper(), re.sub(r"\s+", " ", g(r, "COMPANY_NAME")).strip()
        if not re.fullmatch(r"[LUF][A-Z0-9]{20}|F\d{5}", cin): st["number not in the official form"] += 1; continue
        if not re.search(r"[A-Za-z]{2}", nm): st["no name"] += 1; continue
        if cin in seen: st["twice"] += 1; continue
        seen.add(cin); s = g(r, "COMPANY_STATUS").upper(); state = g(r, "REGISTERED_STATE").title(); cls = g(r, "COMPANY_CLASS"); b = company_bid("IN-CIN", cin); foreign = cin[0] == "F"
        e = {"bid": b, "kind": "company", "name": nm, "ids": [f"IN-CIN:{cin}"], "country": "IN", "region": state if state and state != "Na" else None, "legal_form": (cls + " company" if cls and cls != "NA" and "ompany" not in cls else cls if cls != "NA" else None) or None,
             "status": ST.get(s, ("Dormant" if s.startswith("DORMANT") else s.capitalize()) if s and s != "NA" else None), "status_as_of": SEEN, "founded": day(g(r, "DATE_OF_REGISTRATION")), "ev": {"src": "in-mca", "seen": SEEN, "url": SRC}}
        if cin[0] == "L": e["listed_note"] = "Listed on a stock exchange (first letter of its official number)"
        if foreign: e["branch_note"] = "Foreign company registered in India"
        a = g(r, "PRINCIPAL_BUSINESS_ACTIVITY")
        if a and a != "NA": e["activity"] = a[:120]
        p = money(g(r, "PAIDUP_CAPITAL"))
        if p: e["capital"], e["capital_currency"] = p, "INR"
        W.put("entities", b, {k: v for k, v in e.items() if v is not None}); W.put("ids", b, {"id": f"IN-CIN:{cin}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["status " + str(e["status"])] += 1; st["listed"] += cin[0] == "L"; st["foreign"] += foreign
    print(os.path.basename(f), st["companies"] - n0, flush=True)
if st["companies"] < 900000: raise SystemExit(f"only {st['companies']} companies read: nothing written")
W.close(dict(st)); print(dict(st))
