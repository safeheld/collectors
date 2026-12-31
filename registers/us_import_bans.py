"""US customs orders that hold or refuse goods made with forced labour (Withhold Release Orders and Findings, US Customs and Border Protection, public domain).
Reads the page that names the current file, then the file. Saves src/watchlists/import_bans.json: makers by every name given, and whole places (a region, a mine field, a country's crop). Prints counts only."""
import csv, io, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"}; H = "https://www.cbp.gov"; PG = H + "/document/stats/withhold-release-orders-findings"
def get(u):
    for t in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): raise SystemExit(f"refused {e.code}: nothing saved")
            time.sleep(20 * (t + 1))
        except Exception: time.sleep(20 * (t + 1))
    raise SystemExit("no answer: nothing saved")
F = sorted(set(re.findall(r'href="(/sites/default/files/20\d\d-\d\d/withhold-release-orders-findings[^"]*\.csv)"', get(PG).decode("utf-8", "replace")))); assert F, "no file named on the page"
time.sleep(3); raw = get(H + F[-1])
try: T = raw.decode("utf-8-sig")
except UnicodeDecodeError: T = raw.decode("cp1252", "replace")
C = {"MX", "CN", "JP", "NP", "IN", "TM", "ZW", "CD", "MW", "FV", "SO", "DO", "KR", "MU", "RS", "JO", "ID", "MY"}; PLACE = [(r"turkmenistan cotton", "TM", ["52", "60", "61", "62", "63"], "cotton"), (r"marange", "ZW", ["7102"], "diamond"), (r"artisanal small mines", "CD", ["7108", "7112", "7113"], "gold"), (r"tobacco produced in malawi", "MW", ["24"], "tobacco|cigar"), (r"^xinjiang uyghur autonomous region", "CN", ["52", "61", "62", "63", "0702", "2002", "210320"], "cotton|tomato")]
def names(e):
    e = re.sub(r"\s+", " ", e.replace("\ufffd", " ").replace("\xa0", " ")); out = []
    for p in re.split(r"\s*;\s*|,?\s*a/k/a\s+|\s+and its (?:two )?subsidiar(?:y|ies)[^;,]*|\s+and their subsidiaries|\s+and subsidiaries|\s+and its subordinates", e, flags=re.I):
        for x in re.split(r"(?<=Ltd\.)(?:,| and) |(?<=Limited),? and |(?<=Limited), (?=Select)|(?<=C\.V\.) and |(?<=Carpet), |(?<=Pvt\.), (?=Singhe)|(?<=Farm), (?=Zhejiang)", p):
            x = re.sub(r"^(from China,|and|Fishing Vessels? ?(owned by|:)?|of)\s*", "", x.strip(" ,.")); x = re.sub(r"\s*\((?:or|of)[^)]*\)|\s*\(New Life\)|\s*\(Szechuan\)|\s*\([A-Z]{3,5}\)", "", x).strip(" ,"); x = re.sub(r" in Kubu Raya, West Kalimantan$|, Ciudad Victoria, Tamaulipas, Mexico$", "", x)
            if len(x) >= 5 and x not in ("Kathmandu", "State Penitentiary"): out.append(x)
    return list(dict.fromkeys(out))
R = []
for r in csv.DictReader(io.StringIO(T)):
    r = {k: (v or "").strip() for k, v in r.items() if k}; st, e = r["Status"], r["Entity"]
    if not re.match(r"(Active|Partially|Inactive-Pending)", st): continue
    D = r["Effective Date"]; D = D[:10] if re.match(r"\d{4}-\d\d-\d\d", D) else "%s-%02d-%02d" % (lambda m, d, y: (y, int(m), int(d)))(*D.split("/")); pl = next(((h, w) for rx, c, h, w in PLACE if re.search(rx, e, re.I) and c == r["Country Code"]), None); rem = r["Remarks"]; gone = rem.split("following:", 1)[1] if "removed" in rem and "following:" in rem else ""
    N = [] if pl else [x for x in names(e) if not (gone and x.lower()[:22] in gone.lower())]
    if not pl and not N: continue
    R.append({"n": N, "c": None if r["Country Code"] == "FV" else r["Country Code"], **({"vessel": 1} if r["Country Code"] == "FV" else {}), "goods": re.sub(r"\s+", " ", r["Merchandise"].replace("\ufffd", " "))[:240], "t": "finding" if r["WRO/Finding"] == "Finding" else "order", "from": D, **({"place": e.replace("\ufffd", " ")[:140], "hs": pl[0], "words": pl[1]} if pl else {}), **({"paused": 1} if st.startswith("Inactive") else {}), **({"partly": 1} if st.startswith("Partially") else {}), **({"press": r["Press Release"]} if r["Press Release"].startswith("https://www.cbp.gov/") else {})})
print("orders in force", len(R), "makers' names", sum(len(x["n"]) for x in R), "places", sum("place" in x for x in R), "vessel orders", sum("vessel" in x for x in R), flush=True)
assert 55 <= len(R) <= 140, "an odd number: nothing saved"
if "show" in sys.argv: print(json.dumps(R, ensure_ascii=False, indent=0))
else: store.put("src/watchlists/import_bans.json", json.dumps({"as_of": time.strftime("%Y-%m-%d"), "file": H + F[-1], "url": PG, "rows": R}, ensure_ascii=False).encode()); print("saved")
