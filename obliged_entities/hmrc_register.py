"""HMRC Supervised Business Register (UK Money Laundering Regulations 2017, reg 54).
Finds the current file from GOV.UK, converts every sheet to records, uploads to Buckingham storage."""
import json, gzip, sys, time, urllib.request
import pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0]); import store
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
meta = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://www.gov.uk/api/content/guidance/money-laundering-regulations-supervised-business-register", headers=UA), timeout=60))
urls = []
def walk(x):
    if isinstance(x, dict):
        for v in x.values(): walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
    elif isinstance(x, str) and "assets.publishing.service.gov.uk" in x and x.lower().split("?")[0].endswith((".ods", ".xlsx", ".csv")):
        urls.append(x)
walk(meta)
if not urls:
    import re
    html = urllib.request.urlopen(urllib.request.Request("https://www.gov.uk/guidance/money-laundering-regulations-supervised-business-register", headers=UA), timeout=60).read().decode()
    urls = re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\']+\.(?:ods|xlsx|csv)', html)
url = urls[0]
raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
open("/tmp/reg", "wb").write(raw)
eng = "odf" if url.lower().endswith(".ods") else None
sheets = pd.read_excel("/tmp/reg", sheet_name=None, engine=eng, dtype=str) if not url.endswith(".csv") else {"register": pd.read_csv("/tmp/reg", dtype=str)}
recs = []
for name, df in sheets.items():
    # find header row: first row containing 'registration' text
    hdr = None
    for i in range(min(30, len(df))):
        row = " ".join(str(v) for v in df.iloc[i].tolist()).lower()
        if "registration" in row or "business name" in row:
            hdr = i; break
    if hdr is not None:
        df.columns = [str(c).strip() for c in df.iloc[hdr].tolist()]; df = df.iloc[hdr + 1:]
    df = df.dropna(how="all")
    for r in df.to_dict("records"):
        rec = {k: (v.strip() if isinstance(v, str) else v) for k, v in r.items() if isinstance(v, str) and v.strip()}
        if rec: rec["_sheet"] = name; recs.append(rec)
body = gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False) for x in recs) + "\n").encode())
stamp = time.strftime("%Y%m")
store.put(f"oe/uk-hmrc-{stamp}.jl.gz", body)
store.put(f"oe/uk-hmrc-{stamp}.meta.json", json.dumps({"source": url, "sheets": list(sheets), "records": len(recs), "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
print(f"HMRC register: {len(recs)} records from {len(sheets)} sheet(s)")
