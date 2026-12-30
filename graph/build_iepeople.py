"""iepeople-v1: people named on Irish companies' public licences: the nominee of a company that holds a liquor licence and the relevant officer of a gaming licence (Revenue Commissioners, CC BY 4.0), and the directors, partners, secretary
and managers of licensed estate agents, auctioneers and letting agents (Property Services Regulatory Authority, free re-use with the source named, https://www.psr.ie/re-use-of-public-sector-information/ ).
The lists carry no company number: a company is placed on Ireland's register (ww-v1) only where its name belongs to exactly one live company (name with its legal form first, then the name alone); the rest is left out and counted.
Kept: company, person, role, kind of licence, day. Not kept: addresses, employees, licences held by a person. A nominee or relevant officer answers for the licence; that does not say he owns the company. Prints counts only.
Usage: build_iepeople.py [test]"""
import collections, csv, gzip, html, io, json, os, re, sys, time, urllib.parse as up
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import xlrd
st = collections.Counter(); R = "https://www.revenue.ie/en/corporate/documents/statistics/excise/"; PS = "https://www.psr.ie/psra-registers/register-of-licensed-property-services-providers/"
FORM = {"LTD": "LIMITED", "TEO": "LIMITED", "TEORANTA": "LIMITED", "CUIDEACHTA": "COMPANY"}; TAIL = re.compile(r"( (LIMITED|DAC|PLC|UC|CLG|UNLIMITED COMPANY|DESIGNATED ACTIVITY COMPANY|COMPANY LIMITED BY GUARANTEE|PUBLIC LIMITED COMPANY|UNLIMITED|LLP))+$")
def key(n):
    w = [FORM.get(x, x) for x in re.sub(r"[^A-Z0-9 ]", " ", re.sub(r"['’.]", "", clean(n).upper()).replace("&", " AND ")).split()]; return re.sub(r"^THE ", "", " ".join(w))
base = lambda k: TAIL.sub("", k); CO = re.compile(r"\b(LTD|LIMITED|DAC|PLC|UNLIMITED|CLG|CUIDEACHTA|COMPANY|TEORANTA|UC|TEO)\b\.?", re.I); TITLE = re.compile(r"^(mr|mrs|ms|miss|dr|prof|sir|fr)\b\.?\s+", re.I)
def human(n):
    n = TITLE.sub("", clean(n)); n = person_name(n) if "," in n else n.title() if n.isupper() or n.islower() else n
    return n if len(n.split()) >= 2 and len(n) < 60 and not re.search(r"\d", n) and not is_org(n) else None
T = []   # company name, person, role, licence, reference, day, source, address of the page
s = xlrd.open_workbook(file_contents=curl(R + "liquor-licences.xls")).sheet_by_index(0); hd = [clean(c) for c in s.row_values(1)]; I = {k: hd.index(k) for k in ("Licence Ref", "Description", "Licensee Name", "Nominee Name")}
m = re.search(r"@\s*(\d{1,2}) (\w+) (\d{4})", clean(s.row_values(0)[0])); LD = time.strftime("%Y-%m-%d", time.strptime(" ".join(m.groups()), "%d %B %Y")) if m else DAY
for i in range(2, s.nrows):
    r = s.row_values(i); c, p = clean(r[I["Licensee Name"]]), human(r[I["Nominee Name"]]); st["liquor licences read"] += 1
    if not CO.search(c): st["liquor: held by a person or other body, left out"] += 1; continue
    if not p: st["liquor: company without a named nominee"] += 1; continue
    T.append((c, p, "Nominee on the company's liquor licence", "Liquor licence", LD, "ie-revenue-excise", R + "liquor-licences.xls"))
for r in csv.DictReader(io.StringIO(curl(R + "register-of-gaming-licences.csv").decode("utf-8-sig", "replace"))):
    st["gaming licences read"] += 1
    if CO.search(r["Licensee Name"]):
        for p in filter(None, map(human, r["Relevant Officer"].split(","))): T.append((clean(r["Licensee Name"]), p, "Relevant officer on the company's gaming licence", "Gaming licence", DAY, "ie-revenue-excise", R + "register-of-gaming-licences.csv"))
t = curl(PS).decode("utf-8", "replace"); nonce = re.search(r'name="wdtNonceFrontendServerSide_3" value="(\w+)"', t)[1]; col = [clean(re.sub(r"<[^>]+>", " ", c)) for c in re.findall(r"<th[^>]*>(.*?)</th>", re.search(r"<thead.*?</thead>", t, re.S)[0], re.S)]; L = {}; at = 0
while True:
    q = {"draw": 1, "start": at, "length": 100, "search[value]": "", "search[regex]": "false", "order[0][column]": col.index("Licence No"), "order[0][dir]": "asc", "wdtNonce": nonce}
    for i in range(len(col)): q.update({f"columns[{i}][data]": i, f"columns[{i}][name]": "", f"columns[{i}][searchable]": "true", f"columns[{i}][orderable]": "true", f"columns[{i}][search][value]": "", f"columns[{i}][search][regex]": "false"})
    time.sleep(10); d = json.loads(subprocess.run(["curl", "-sS", "--fail", "-m", "90", "-A", UA, "-e", PS, "--data", up.urlencode(q), "https://www.psr.ie/wp-admin/admin-ajax.php?action=get_wdtable&table_id=3"], capture_output=True, check=True).stdout)
    for r in d["data"]:
        r = list(r.values()) if isinstance(r, dict) else r; g = lambda k: clean(re.sub(r"<[^>]+>", " ", html.unescape(str(r[col.index(k)] or "")))); L[g("Licence No")] = (g("Licensee Details"), g("Class of Provider"))
    at += 100
    if at >= int(d["recordsTotal"]) or not d["data"]: break
st["estate agents: lines read"] = len(L)
if len(L) < 5000: raise SystemExit("the estate agents' table came short: nothing written")
WHO = {"Director": "Director", "Partner": "Partner", "Secretary": "Company secretary", "Manager": "Manager", "Principal": "Principal"}
for k, (n, c) in L.items():
    top = L.get(k.split("-")[0]); role = next((v for w, v in WHO.items() if w.lower() in c.lower()), None)
    if "-" not in k or not top or not role: continue
    st["estate agents: directors, partners, secretaries, managers"] += 1; p = human(n)
    if top[1] != "Company" and not CO.search(top[0]): st["estate agents: business is not a company, left out"] += 1; continue
    if p: T.append((top[0], p, f"{role} (named on the firm's estate agency licence)", "Property services licence", DAY, "ie-psra", PS))
K = {key(x[0]) for x in T}; B = {base(k) for k in K}; FULL, BASE = collections.defaultdict(set), collections.defaultdict(set); states = collections.Counter()
for i in range(NS):
    d = store.get(f"src/graph/ww-v1/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"IE-CRO:' not in l: continue
        e = json.loads(l); states[str(e.get("status"))] += 1
        if e.get("dissolved") or re.search(r"dissol|strike|struck|closed|ceased|inactive|liquidat", str(e.get("status")), re.I): continue
        k = key(e.get("name"))
        if base(k) in B: BASE[base(k)].add(e["bid"]); k in K and FULL[k].add(e["bid"])
print("Irish register:", states.most_common(12)); W = writer("iepeople-v1"); seen, done, firms = set(), set(), set()
for c, p, role, lic, day, src, url in T:
    k = key(c); s, how = FULL.get(k) or set(), "country+legal_name"
    if len(s) != 1 and not s: s, how = BASE.get(base(k)) or set(), "country+name"
    if len(s) != 1: st[f"not placed ({lic})"] += 1; continue
    b = next(iter(s)); x = person_bid(f"IE-LOCAL:{b}|{' '.join(sorted(norm(p)))}")
    if (x, b, role) in done: continue
    done.add((x, b, role)); firms.add(b); st[f"placed ({lic})"] += 1; ev = {"src": src, "seen": day, "url": url, "record": lic}
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": p, "country": "IE", "method": "unresolved_local"})
    link(W, {"from": x, "to": b, "type": "officer_of", "role": role, "status": "active", "as_of": day, "basis": "source_states", "conf": 0.9 if how == "country+legal_name" else 0.84, "method": how, "ev": ev})
st["people named"], st["companies with a named person"] = len(seen), len(firms)
if not TEST and len(firms) < 1500: raise SystemExit("too few companies placed: nothing written")
W.close(dict(st))
