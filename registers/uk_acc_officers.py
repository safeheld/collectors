"""Who runs British companies, from the accounts they file: every electronic filing names its directors, secretary or LLP members and who signed (Companies House free accounts data product, Open Government Licence; each daily file is on the page
for seven days and a month's file for the first week of the next month, so this runs every day). Kept for each filing: company number, balance sheet date, day of the file, and for each officer the name and the role. No address, no figures.
Output: src/ch-officers/accounts/<zip name>.jl.gz. Prints counts only.   Usage: uk_acc_officers.py [zip name] | uk_acc_officers.py test <a zip on this machine>"""
import collections, gzip, html, json, os, re, sys, urllib.request, zipfile
from multiprocessing import get_context
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]; import store
from uk_accounts import zips, BASE, UA
CTX = re.compile(r'<(?:\w+:)?context\b[^>]*\bid=["\']([^"\']+)["\'][^>]*>(.*?)</(?:\w+:)?context>', re.S); MEM = re.compile(r'dimension=["\'][\w-]+:EntityOfficersDimension["\'][^>]*>\s*[\w-]+:(\w+)\s*<')
TAG = re.compile(r'<ix:nonNumeric\b([^>]*\bname=["\'][\w-]+:(NameEntityOfficer|DirectorSigningFinancialStatements)["\'][^>]*?)(?<!/)>(.*?)</ix:nonNumeric>', re.S)
ROLE = (("CompanySecretaryDirector", "Director and company secretary"), ("CompanySecretary", "Company secretary"), ("PartnerLLP", "LLP member"), ("ChiefExecutive", "Chief executive"), ("Chairman", "Chair"), ("Trustee", "Trustee"), ("Director", "Director"), ("Executive", "Director"), ("NonExecutive", "Director"))
TIDY = re.compile(r"^(Mr|Mrs|Ms|Miss|Dr|Prof|Professor|Sir|Dame|Lord|Lady|Rev|Mx)\.?\s+|\s*[,(]?\s*\b(Director|Company Secretary|Secretary|Chairman|Chair|Trustee|Designated Member|Member|OBE|MBE|CBE|BSc|FCA|ACA|FCCA)\b\.?\)?$", re.I)
def one(s):
    ctx = {i: m.group(1) for i, b in CTX.findall(s) for m in [MEM.search(b)] if m}; O, sign = {}, set()
    for a, n, t in TAG.findall(s):
        k = re.search(r'contextRef=["\']([^"\']+)', a); m = ctx.get(k.group(1)) if k else None
        if n == "DirectorSigningFinancialStatements": sign.add(m); continue
        v = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())
        for _ in range(3): v = TIDY.sub("", v).strip(" ,.;:-")
        if not 3 <= len(v) <= 80 or re.search(r"\d|@|http", v) or len(re.findall(r"[^\W\d_]{2,}", v)) < 1 or len(v.split()) < 2: continue
        if m is None: continue
        O.setdefault(" ".join(sorted(re.findall(r"[^\W\d_]+", v.upper()))), [v, next((r for p, r in ROLE if m.startswith(p)), "Officer"), m])
    return [[v, r] + ([1] if m in sign else []) for v, r, m in O.values()][:40]
PATH = None
def chunk(names):
    z = zipfile.ZipFile(PATH); out = []
    for n in names:
        m = re.match(r"Prod\d+_\d+_([A-Z0-9]{8})_(\d{8})\w*\.(?:html|xml|xhtml)$", n.rsplit("/", 1)[-1])
        if not m: continue
        try: L = one(z.read(n).decode("utf-8", "ignore"))
        except Exception: L = []
        d = m.group(2); out.append(json.dumps({"n": m.group(1), "d": f"{d[:4]}-{d[4:6]}-{d[6:]}", "o": L}, ensure_ascii=False, separators=(",", ":")) if L else None)
    return out
def run(z, local=None):
    global PATH
    PATH = local or "/tmp/acco.zip"
    if not local:
        with urllib.request.urlopen(urllib.request.Request(BASE + z, headers=UA), timeout=900) as r, open(PATH, "wb") as f:
            while b := r.read(1 << 22): f.write(b)
    names = zipfile.ZipFile(PATH).namelist(); st = collections.Counter(files=len(names)); out = []
    with get_context("fork").Pool(4) as pool:
        for res in pool.imap_unordered(chunk, [names[i:i + 400] for i in range(0, len(names), 400)]):
            for x in res:
                st["filings"] += 1
                if x: out.append(x); r = json.loads(x)["o"]; st["filings that name somebody"] += 1; st["names"] += len(r); st["signed by a named officer"] += any(len(q) > 2 for q in r); st.update("role " + q[1] for q in r)
    print("officers in accounts", z, dict(st), flush=True)
    if local: return
    if st["filings"] > 500 and st["filings that name somebody"] < st["filings"] * 0.6: raise SystemExit("the filings have changed: too few name anybody, nothing written")
    store.put(f"src/ch-officers/accounts/{z.rsplit('/', 1)[-1][:-4]}.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); os.unlink(PATH)
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["test"]: run(os.path.basename(a[1]), a[1])
    elif a: run(a[0])
    else:
        have = {k.rsplit("/", 1)[-1][:-6] for k, _ in store.ls("src/ch-officers/accounts/")}; Z = [z for p in ("en_accountsdata.html", "en_monthlyaccountsdata.html") for z in zips(p)]; print("files on the page", len(Z), "read before", len(have), flush=True); bad = 0
        for z in Z:
            if z.rsplit("/", 1)[-1][:-4] in have: continue
            try: run(z)
            except Exception as e: bad += 1; print("failed", z, type(e).__name__, flush=True)
        if bad: raise SystemExit(f"{bad} files not read")
