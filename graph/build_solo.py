"""One-person businesses that five open registers list beside their companies. Each register is a build of its own: ua-one-v1, cz-one-v1, sk-one-v1, ro-one-v1, dk-one-v1.
 ua Ministry of Justice of Ukraine, Unified State Register, individual entrepreneurs (data.gov.ua, CC BY, renewed weekly)      cz Czech Statistical Office, register of economic subjects (CC BY 4.0, monthly)
 sk Statistical Office of the Slovak Republic, register of legal persons (RPO, as sk-v1)                                      ro National Trade Register Office, Romania (data.gov.ro, as ro-v1)
 dk Central Business Register, Denmark (as dk-v1)
Kept: everybody trading today, and whoever stopped within five years: that is how far back a check under money laundering law looks. Name, business number, status, first and last day, town or region, trade.
Never kept: street, telephone, e-mail, personal numbers, or why a business ended. Prints counts only.   Usage: build_solo.py ua|cz|sk|ro|dk [test]"""
import collections, csv, datetime, gzip, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import one
C = re.sub(r"\d", "", ARGS[0]); ROOT = f"{C}-one-v1"; st = collections.Counter(); BACK = (datetime.date.today() - datetime.timedelta(days=5 * 365 + 1)).isoformat(); OK = re.compile(r"(19|20)\d\d-\d\d-\d\d$")
W = Trial(ROOT, ["entities", "ids"]) if TEST else core.Writer(ROOT, ["entities", "ids"]); seen = set()
def put(cc, scheme, n, name, src, url, start=None, end=None, over=False, seen_on=None, **kw):
    st["read"] += 1; name = clean(name).strip(" ,;\"'"); start = start if OK.match(start or "") else None; end = end if OK.match(end or "") else None
    if over and (end or "") < BACK: st["stopped more than five years ago, or no day given: left out"] += 1; return
    if len(name) < 4 or not n: st["no usable name or number"] += 1; return
    b = company_bid(scheme, n)
    if b in seen: st["twice"] += 1; return
    seen.add(b); e = one.guard(no({"bid": b, "kind": "company", "one_person": True, "name": name, "ids": [f"{scheme}:{n}"], "country": cc, "status": "Ended" if over else "Active", "founded": start, "ended": end if over else None, "ev": {"src": src, "seen": seen_on or DAY, "url": url}, **kw}), st)
    if not e: st["left out by the privacy guard"] += 1; return
    W.put("entities", b, e); W.put("ids", b, {"id": f"{scheme}:{n}", "bid": b, "method": "official_id"}); st["kept"] += 1; st["stopped within five years" if over else "trading"] += 1
def ua():
    P = "03cc1239-3988-4451-aa0d-aadb77448714"; d = json.loads(curl(f"https://data.gov.ua/api/3/action/package_show?id={P}", 120))["result"]
    if "creative commons" not in str(d.get("license_title")).lower(): raise SystemExit("the licence line has changed: nothing written")
    r = next(r for r in d["resources"] if (r.get("name") or "").upper() == "FOP.ZIP"); day = str(r.get("last_modified"))[:10]; curl(r["url"], 3000, "/tmp/fop.zip"); print("file of", day, os.path.getsize("/tmp/fop.zip"), flush=True)
    LOW = dict(zip("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя", "a b v h g d e ie zh z y i i i k l m n o p r s t u f kh ts ch sh shch _ iu ia".replace("_", "").split(" ")))   # the state's own table of 2010
    T = str.maketrans({**{k.upper(): v.capitalize() for k, v in LOW.items()}, **LOW, "'": "", "’": "", "ʼ": "", "`": ""}); FIRST = {"Є": "Ye", "Ї": "Yi", "Й": "Y", "Ю": "Yu", "Я": "Ya"}
    lat = lambda s: " ".join((FIRST.get(w[0], "") + w[1:].translate(T) if w[0] in FIRST else w.translate(T)) for w in s.replace("Зг", "Zgh").replace("зг", "zgh").split())
    dmy = lambda s: (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m else None)(re.search(r"(\d\d)\.(\d\d)\.((?:19|20)\d\d)", s or "")); F = re.compile(r"<(RECORD|NAME|STAN|FARMER|REGISTRATION|TERMINATED_INFO)>([^<]*)</")
    f = io.TextIOWrapper(zipfile.ZipFile("/tmp/fop.zip").open("FOP.xml"), "cp1251", errors="replace"); rest = ""
    while True:
        t = f.read(1 << 24); s = rest + t; R = s.split("</SUBJECT>"); rest = R.pop()
        for x in R:
            q = dict(F.findall(x)); n = clean(q.get("NAME")).title(); stan = q.get("STAN") or ""; over = "припинено" in stan or bool(q.get("TERMINATED_INFO")) and "зареєстровано" not in stan; days = re.findall(r"\d\d\.\d\d\.(?:19|20)\d\d", q.get("REGISTRATION") or "")
            if re.search(r"[A-Za-z0-9]", n) or " " not in n: st["read"] += 1; st["no usable name or number"] += 1; continue
            put("UA", "UA-FOP", q.get("RECORD"), lat(n), "ua-edr-fop", f"https://data.gov.ua/dataset/{P}", dmy(days[0]) if days else None, dmy(q.get("TERMINATED_INFO")), over, day, name_local=n, legal_form="Family farm" if q.get("FARMER") else "Individual entrepreneur")
        if not t: break
def cz():
    if not (TEST and os.path.exists("/tmp/res.csv")): curl("https://opendata.csu.gov.cz/soubory/od/od_org03/res_data.csv", 3000, "/tmp/res.csv")
    solo = {"100", "101", "102", "103", "104", "105", "106", "107", "108", "109", "424", "425"}
    for r in csv.DictReader(open("/tmp/res.csv", encoding="utf-8")):
        if r["FORMA"] in solo: put("CZ", "CZ-ICO", r["ICO"].strip().zfill(8), r["FIRMA"], "cz-csu-res", "https://csu.gov.cz/registr-ekonomickych-subjektu", r["DDATVZN"], r["DDATZAN"], bool(r["DDATZAN"]), legal_form="Farmer" if r["FORMA"] in ("103", "104") else "Individual entrepreneur", city=clean(r["OBEC_TEXT"]) or None, activity_code=(r.get("NACE2025") or r["NACE"]).strip() or None)
def sk():
    import ijson; B = "https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo"   # the statistics office's own public store
    K = re.findall(r"<Key>(batch-init/init_(\d{4}-\d\d-\d\d)_\d+\.json\.gz)</Key>", curl(B + "?prefix=batch-init/init_", 300).decode()); day = max(d for _, d in K); files = sorted(k for k, d in K if d == day); print("register of", day, len(files), "files", flush=True)
    cur = lambda l: [x for x in (l or []) if not x.get("validTo")]; last = lambda l: (lambda c: c[-1] if c else {})(cur(l) or (l or []))
    for f in files:
        curl(f"{B}/{f}", 1800, "/tmp/sk.gz")
        for r in ijson.items(gzip.open("/tmp/sk.gz"), "results.item"):
            form = last(r.get("legalForms")).get("value") or {}
            if form.get("code") not in ("001", "101", "102", "103", "104", "105", "106", "107", "108"): continue
            put("SK", "SK-ICO", str(last(r.get("identifiers")).get("value") or "").strip().zfill(8).replace("00000000", ""), last(r.get("fullNames")).get("value"), "sk-rpo", "https://rpo.statistics.sk", r.get("establishment"), r.get("termination"), bool(r.get("termination")), day, legal_form="Individual entrepreneur", city=(last(r.get("addresses")).get("municipality") or {}).get("value"))
        print(f, dict(st), flush=True)
def dk():
    n = [(q, i) for q in range(5) for i in range(json.loads(store.get(f"src/reg/dk-cvr/{q}.meta.json") or b'{"files": 0}')["files"])]; day = store.stored(f"src/reg/dk-cvr/{n[0][0]}-{n[0][1]:03d}.jl.gz")
    for q, i in n:
        for x in gzip.decompress(store.get(f"src/reg/dk-cvr/{q}-{i:03d}.jl.gz")).decode().split("\n"):
            if not x: continue
            x = json.loads(x)
            if x["f"] not in ("Enkeltmandsvirksomhed", "Personligt ejet Mindre Virksomhed"): continue
            put("DK", "DK-CVR", x["cvr"], x.get("n"), "dk-cvr", "https://datacvr.virk.dk", x.get("d"), x["e"] if isinstance(x["e"], str) else None, bool(x["e"]), day, legal_form="Sole trader", city=next((clean(v.get("c")) for v in [x.get("a")] if isinstance(v, dict)), None) or None)
def ro():
    import random   # the site answers only some of GitHub's machines: several start together (ro ro2 ro3 ...), the first that gets an answer does the work
    time.sleep(random.random() * 40); claim = f"src/claims/ro-one-{os.environ.get('GITHUB_RUN_ID', 'x')}.json"
    if subprocess.run(["curl", "-sSL", "--fail", "-m", "45", "-A", UA, "-o", "/dev/null", "https://data.gov.ro/api/3/action/site_read"]).returncode: print("no route from this machine", flush=True); sys.exit(0)
    if not TEST and store.get(claim): print("another machine has it", flush=True); sys.exit(0)
    if not TEST: store.put(claim, b"{}")
    def get(u, to=None): return curl(u, 1800, to)
    ds = json.loads(get("https://data.gov.ro/api/3/action/package_search?rows=20&sort=metadata_modified%20desc&q=firme"))["result"]["results"]; ds = next(p for p in ds if any((r.get("name") or "").upper().startswith("OD_FIRME") for r in p["resources"])); R = {(r.get("name") or "").upper().split(".")[0]: r["url"] for r in ds["resources"]}
    def rows(f):
        r = csv.reader(open(f, encoding="utf-8-sig", errors="ignore", newline=""), delimiter="^", quoting=csv.QUOTE_NONE); h = [x.strip().upper() for x in next(r)]
        for x in r:
            if len(x) >= len(h) - 2: yield dict(zip(h, x))
    get(R["OD_STARE_FIRMA"], "/tmp/s.csv"); get(R["OD_FIRME"], "/tmp/f.csv"); code = collections.defaultdict(set)
    for r in rows("/tmp/s.csv"): code[r["COD_INMATRICULARE"].strip()].add(r["COD"].strip())
    ymd = lambda x: "-".join(reversed(x.split("/"))) if re.match(r"\d\d/\d\d/\d{4}$", x or "") else None; KIND = {"II": "Individual enterprise", "IF": "Family enterprise"}
    for r in rows("/tmp/f.csv"):
        reg, form = r["COD_INMATRICULARE"].strip(), (r["FORMA_JURIDICA"] or "").strip().upper()
        if form not in ("PF", "PFA", "II", "IF", "AF", "PFI", "PFL") and reg[:1] != "F": continue
        c = code.get(reg, set())
        if "1048" not in c: st["read"] += 1; st["not trading, and the file gives no last day: left out"] += 1; continue
        put("RO", "RO-ONRC", reg, r["DENUMIRE"], "ro-onrc", "https://data.gov.ro", ymd(r["DATA_INMATRICULARE"]), None, False, None, legal_form=KIND.get(form, "Authorised individual (PFA)"), city=(r.get("ADR_LOCALITATE") or "").strip() or None, region=(r.get("ADR_JUDET") or "").strip() or None)
{"ua": ua, "cz": cz, "sk": sk, "ro": ro, "dk": dk}[C]()
print(C, dict(st), flush=True)
if not TEST and st["kept"] < {"ua": 1_500_000, "cz": 1_500_000, "sk": 300_000, "ro": 200_000, "dk": 150_000}[C]: raise SystemExit("too few: nothing written")
W.close(dict(st))
