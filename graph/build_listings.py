"""Every company whose shares are admitted to trading in the EU or the UK, from the regulators' own reference data (ESMA and FCA FIRDS):
issuer by LEI, share ISINs and the markets that admitted them at the issuer's request or that are regulated markets. Prints counts only."""
import collections, csv, datetime, gzip, io, json, os, re, subprocess, sys, time, urllib.parse, zipfile
from xml.etree.ElementTree import iterparse
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d"); UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; st = collections.Counter()
def curl(u, out=None, must=True):
    for t in range(6):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "600", "-A", UA, *(["-o", out] if out else []), u], capture_output=True)
        if r.returncode == 0: return out or r.stdout
        time.sleep(8 * (t + 1))
    if must: raise SystemExit("not reachable: " + u[:140])
since = (datetime.date.today() - datetime.timedelta(days=20)).isoformat(); q = urllib.parse.quote
eu = json.loads(curl(f"https://registers.esma.europa.eu/solr/esma_registers_firds_files/select?q=*&fq={q(f'publication_date:[{since}T00:00:00Z TO *]')}&wt=json&indent=true&start=0&rows=500"))["response"]["docs"]
eu = [(d["file_name"], d["download_link"], "EU") for d in eu if d["file_name"].startswith("FULINS_E")]
uk = json.loads(curl("https://api.data.fca.org.uk/fca_data_firds_files?q=" + q(f"((file_type:FULINS) AND (publication_date:[{since} TO {DAY}]))") + "&from=0&size=200&sort=publication_date:desc"))["hits"]["hits"]
uk = [(d["_source"]["file_name"], d["_source"]["download_link"], "UK") for d in uk if d["_source"]["file_name"].startswith("FULINS_E")]
F = []
for L in (eu, uk):
    if not L: raise SystemExit("no share files listed")
    last = max(re.search(r"_(\d{8})_", n).group(1) for n, _, _ in L); F += [x for x in L if f"_{last}_" in x[0]]
print("files", [n for n, _, _ in F], flush=True)
MIC = {}
for r in csv.DictReader(io.StringIO(curl("https://www.iso20022.org/sites/default/files/ISO10383_MIC/ISO10383_MIC.csv").decode("latin-1"))):
    r = {k.strip().upper(): (v or "").strip() for k, v in r.items() if k}; MIC[r["MIC"]] = (r.get("MARKET NAME-INSTITUTION DESCRIPTION") or r["MIC"], r.get("ISO COUNTRY CODE (ISO 3166)"), r.get("MARKET CATEGORY CODE"), r.get("OPERATING MIC"))
print("markets", len(MIC), collections.Counter(v[2] for v in MIC.values()).most_common(6), flush=True)
ISS = collections.defaultdict(lambda: {"isins": {}, "mk": {}}); tag = lambda e: e.tag.rsplit("}", 1)[-1]
for n, u, reg in F:
    z = zipfile.ZipFile(curl(u, f"/tmp/{n}.zip")); 
    for m in z.namelist():
        cur = {}; path = []
        for ev, e in iterparse(z.open(m), events=("start", "end")):
            t = tag(e)
            if ev == "start": path.append(t); continue
            path.pop(); up = path[-1] if path else ""
            if t == "Id": cur["isin" if up == "FinInstrmGnlAttrbts" else "mic"] = e.text
            elif t in ("FullNm", "ClssfctnTp", "Issr", "IssrReq", "FrstTradDt", "TermntnDt"): cur[t] = e.text
            elif t == "RefData":
                st["rows_" + reg] += 1; c = cur.get("ClssfctnTp") or ""; mk = MIC.get(cur.get("mic") or "", (cur.get("mic"), None, None, None))
                if c[:2] in ("ES", "EP", "ED") and cur.get("Issr") and (not cur.get("TermntnDt") or cur["TermntnDt"][:10] >= DAY) and (cur.get("IssrReq") == "true" or mk[2] == "RMKT"):
                    x = ISS[cur["Issr"]]; x["isins"][cur["isin"]] = c[:2]; k = (mk[3] or cur["mic"]); d = (cur.get("FrstTradDt") or "")[:10]; o = x["mk"].get(k)
                    if not o or cur.get("IssrReq") == "true" and not o[1] or d and d < (o[2] or "9999"): x["mk"][k] = (MIC.get(k, mk)[0], cur.get("IssrReq") == "true" or bool(o and o[1]), min(d or "9999", (o or ("", "", "9999"))[2] or "9999"))
                cur = {}; e.clear()
    print(n, dict(st), len(ISS), flush=True)
if len(ISS) < 5000: raise SystemExit("too few issuers")
W = Writer("listings-v1", ["links"]); nice = lambda s: " ".join(w if len(w) <= 3 or not w.isupper() else w.title() for w in s.split())
BID = {}   # British and French LEI holders are filed under their national number
for i in range(NS):
    d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"LEI:' in line: r = json.loads(line); BID[r["id"][4:]] = r["bid"]
st["national_number"] = sum(1 for lei in ISS if BID.get(lei, company_bid("LEI", lei)) != company_bid("LEI", lei)); W.allow_shrink = True
for lei, x in ISS.items():
    asked = {k: v for k, v in x["mk"].items() if v[1]}; mk = asked or x["mk"]; b = BID.get(lei) or company_bid("LEI", lei); st["issuers"] += 1; st["asked_for_admission"] += bool(asked)
    W.put("links", b, {"from": b, "to": b, "type": "listed_on", "exchanges": [nice(v[0]) for v in sorted(mk.values(), key=lambda v: v[2])][:6], "isins": sorted(x["isins"], key=lambda i: x["isins"][i] != "ES")[:6], "from_date": min((v[2] for v in mk.values() if v[2] != "9999"), default=None), "at_issuer_request": bool(asked), "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "firds", "seen": DAY, "url": "https://registers.esma.europa.eu/publication/searchRegister?core=esma_registers_firds"}})
print("listings", dict(st), flush=True); W.close(dict(st))
