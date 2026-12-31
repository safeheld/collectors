"""Ireland, Gambling Regulatory Authority: the companies licensed for gambling, from the register's own download (grai.ie/register/download), to src/lic/live/ie_grai.json.gz.
Read each day. People who hold a licence in their own name (betting shops, on-course bookmakers) are counted and left out. Prints counts only."""
import collections, csv, gzip, io, json, os, re, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
b = urllib.request.urlopen(urllib.request.Request("https://www.grai.ie/register/download", headers={"User-Agent": "Buckingham-Intelligence/1.0"}), timeout=90).read()
z = zipfile.ZipFile(io.BytesIO(b)); R = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8-sig")))); FIRM = re.compile(r"\b(limited|ltd|plc|dac|clg|o[uü]|enc|llp|inc|llc|n\.?v|b\.?v|gmbh|bookmakers|company|unlimited|uc)\b\.?", re.I)
st, L = collections.Counter(), {}
for r in R:
    n = re.sub(r"\s+", " ", r["Account Name"] or "").strip(); ref = (r["Licence Number"] or "").strip()
    if not n or not ref: continue
    if not FIRM.search(n) or "partnership" in n.lower(): st["people, left out"] += 1; continue
    x = L.setdefault(ref, {"n": n, "ref": ref, "acc": r["Account Number"], "kind": r["Licence Type"], "act": r["Activity"], "from": r["Issue Date"], "to": r["Expiry Date"], "tn": []}); st["companies' rows"] += 1
    for t in re.split(r"\s*[;,|]\s*", r["Trading Name"] or ""):
        if t and t not in x["tn"]: x["tn"].append(t)
print("rows", len(R), dict(st), "licences", len(L), dict(collections.Counter(x["act"] for x in L.values())), "trading names", sum(len(x["tn"]) for x in L.values()), flush=True)
if len(L) < 25: raise SystemExit("too few: the last copy stays")
store.put("src/lic/live/ie_grai.json.gz", gzip.compress(json.dumps({"register": "Gambling Regulatory Authority of Ireland", "country": "IE", "url": "https://www.grai.ie/register", "read": time.strftime("%Y-%m-%d"), "rows": list(L.values())}, ensure_ascii=False).encode()))
