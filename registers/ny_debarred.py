"""Companies New York State will not give public contracts to: the Labor Department's debarment list (prevailing wage) and the Office of General Services' list of contractors found not responsible.
Companies only: the people named on both lists are left out. Saves src/watchlists/ny_debarred.json. Prints counts only."""
import html, io, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
import pdfplumber
UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"}; LAB = "https://dol.ny.gov/debarred-list"; OGS = "https://ogs.ny.gov/debarred-and-non-responsible-entities"
def get(u):
    for t in range(4):
        try: r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.read(), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): raise SystemExit(f"refused {e.code}: nothing saved")
            time.sleep(20 * (t + 1))
        except Exception: time.sleep(20 * (t + 1))
    raise SystemExit("no answer: nothing saved")
FIRM = re.compile(r"\b(INC|INCORPORATED|LLC|L\.L\.C|LLP|LTD|LIMITED|CORP|CORPORATION|CO|COMPANY|COMPANIES|D\.?P\.?C|P\.?C|GROUP|CONSTRUCTION|CONTRACTING|CONTR|CONTRACTORS?|SERVICES?|ENTERPRISES?|REMODEL\w*|TRUCKING|ELECTRIC\w*|PLUMBING|PAINTING|ROOFING|LANDSCAP\w*|MECHANICAL|DRYWALL|INTERIORS?|BUILDERS?|MASONRY|EXCAVAT\w*|INSULATION|SYSTEMS|SOLUTIONS?|STEEL|MAINTENANCE|DEVELOPMENT|ASSOCIATES|PARTNERS)\b", re.I)
one = lambda x: re.sub(r"\s+", " ", (x or "").replace("\n", " ")).strip(); iso = lambda d: "%s-%s-%s" % (d[6:], d[:2], d[3:5]); today = time.strftime("%Y-%m-%d"); st = {"rows": 0, "people left out": 0}; R = []
raw, at = get(LAB); assert raw[:4] == b"%PDF", "not a file"
for pg in pdfplumber.open(io.BytesIO(raw)).pages:
    for t in pg.extract_tables():
        for r in t:
            r = [one(x) for x in r]
            if len(r) != 8 or not re.match(r"\d\d/\d\d/\d{4}$", r[6]): continue
            st["rows"] += 1; N = [x for x in (r[3], r[4]) if x and FIRM.search(x)]
            if not FIRM.search(r[3]): st["people left out"] += 1
            if not N or iso(r[7]) < today: continue
            z = re.search(r"\b([A-Z]{2}) (\d{5})\b", r[5]); R.append({"n": N, "end4": r[2][-4:] if re.search(r"\d{4}$", r[2]) else None, "st": z and z[1], "zip": z and z[2], "from": iso(r[6]), "to": iso(r[7]), "by": {"DOL": "New York State Department of Labor", "NYC": "New York City Comptroller", "AG": "New York State Attorney General"}.get(r[1], "a New York prosecutor"), "l": "d"})
time.sleep(3); s, _ = get(OGS); s = s.decode("utf-8", "replace"); O = 0
for tr in re.findall(r"(?s)<tr\b.*?</tr>", s):
    c = [html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(br|/p|/div)[^>]*>", "\n", x))) for x in re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", tr)]
    if len(c) != 5: continue
    L = [one(x) for x in c[0].split("\n") if one(x)]; e = re.search(r"\d\d-\d{7}", c[1]); m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", one(c[4]))
    if not L or not m: continue
    N = [x for x in L[:2] if FIRM.search(x) and not re.match(r"\d", x)]; O += 1
    if not N: st["people left out"] += 1; continue
    z = re.search(r"\b([A-Z]{2})[, ]+(\d{5})", one(c[0])); z = z or re.search(r"(NY).*?(\d{5})", one(c[0])); R.append({"n": N, "ein": e and e[0].replace("-", ""), "end4": e and e[0][-4:], "st": z and z[1], "zip": z and z[2], "from": time.strftime("%Y-%m-%d", time.strptime(m[1], "%B %d, %Y")), "by": one(c[2]), "l": "r"})
print({**st, "companies debarred": sum(x["l"] == "d" for x in R), "not responsible, rows": O, "not responsible, companies": sum(x["l"] == "r" for x in R)}, flush=True)
assert 60 <= sum(x["l"] == "d" for x in R) <= 400 and 8 <= O <= 200, "an odd number: nothing saved"
if "show" in sys.argv: print(json.dumps(R, ensure_ascii=False, indent=0)[:6000])
else: store.put("src/watchlists/ny_debarred.json", json.dumps({"as_of": today, "lists": {"d": {"name": "New York State Department of Labor, debarment list", "url": LAB, "file": at}, "r": {"name": "New York State Office of General Services, contractors found not responsible", "url": OGS}}, "rows": R}, ensure_ascii=False).encode()); print("saved")
