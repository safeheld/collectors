"""UK company accounts from Companies House's free accounts data product (iXBRL): the main balance-sheet and profit figures, this
year and last, headcount, dormant status and stated going-concern doubt, for every company that filed electronically.
Usage: uk_accounts.py list | <zip name> | daily. Output: src/fin/uk/<zip name>.jl.gz. Prints counts only."""
import collections, datetime, gzip, html, json, os, re, sys, urllib.request, zipfile
from multiprocessing import get_context
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
BASE = "https://download.companieshouse.gov.uk/"; UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def page(p): return urllib.request.urlopen(urllib.request.Request(BASE + p, headers=UA), timeout=120).read().decode("utf-8", "ignore")
def zips(p): return list(dict.fromkeys(re.findall(r"""["'>/ ]((?:archive/)?Accounts_[A-Za-z]+_Data-[A-Za-z0-9-]+\.zip)""", page(p))))
TAGS = {"net_assets": ("NetAssetsLiabilities", "NetAssetsLiabilitiesIncludingPensionAssetLiability", "Equity", "ShareholderFunds", "EquityAttributableToOwnersParent"),
        "current_assets": ("CurrentAssets",), "cash": ("CashBankOnHand", "CashBankInHand", "CashCashEquivalents"), "debtors": ("Debtors",), "stock": ("TotalInventories", "StocksInventory"),
        "fixed_assets": ("FixedAssets", "NoncurrentAssets"), "net_current_assets": ("NetCurrentAssetsLiabilities",), "total_assets_less_current_liabilities": ("TotalAssetsLessCurrentLiabilities",),
        "turnover": ("TurnoverRevenue", "TurnoverGrossOperatingRevenue", "Revenue"), "profit_before_tax": ("ProfitLossOnOrdinaryActivitiesBeforeTax", "ProfitLossBeforeTax"),
        "profit_after_tax": ("ProfitLoss", "ProfitLossForPeriod"), "employees": ("AverageNumberEmployeesDuringPeriod",)}
WANT = {t: (k, n) for k, ts in TAGS.items() for n, t in enumerate(ts)}; WANT["Creditors"] = ("creditors", 0)
FACT = re.compile(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", re.S); ATT = re.compile(r'\b(contextRef|name|unitRef|sign|scale|format)\s*=\s*"([^"]*)"')
CTX = re.compile(r'<(?:\w+:)?context\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</(?:\w+:)?context>', re.S); DATE = re.compile(r"<(?:\w+:)?(instant|endDate)>\s*(\d{4}-\d\d-\d\d)")
DOUBT = re.compile(r"material uncertainty (?:exists|related to going concern|that may cast|which may cast|in relation to going concern)|(?:indicates?|represents?|constitutes?|existence of) (?:the existence of )?a material uncertainty", re.I)
HEDGE = re.compile(r"\b(no|not|whether|if|any|without|where|unless|nor)\b", re.I)
def one(s, num, end):
    ctx = {}
    for i, b in CTX.findall(s):
        d = DATE.search(b)
        if d: ctx[i] = (d.group(2), "xplicitMember" in b or "ypedMember" in b, b)
    try: D = datetime.date(int(end[:4]), int(end[4:6]), int(end[6:]))
    except ValueError: return None
    cur, prev, unit = {}, {}, None
    for a, v in FACT.findall(s):
        a = dict(ATT.findall(a)); t = a.get("name", "").rpartition(":")[2]
        if t not in WANT or a.get("contextRef") not in ctx: continue
        k, rank = WANT[t]; e, dim, body = ctx[a["contextRef"]]
        if t == "Creditors":
            if "WithinOneYear" in body: k = "creditors_within_one_year"
            elif "AfterOneYear" in body: k = "creditors_after_one_year"
            else: continue
        elif dim: continue
        v = re.sub(r"<[^>]+>|[\s,\u00a0]", "", html.unescape(v)).strip("()£$€")
        if v in ("", "-", "–", "—", "nil", "Nil", "NIL"): x = 0.0
        else:
            try: x = float(v)
            except ValueError: continue
        x *= 10 ** int(a.get("scale") or 0) if (a.get("scale") or "0").lstrip("-").isdigit() else 1
        if a.get("sign") == "-": x = -x
        gap = (D - datetime.date.fromisoformat(e)).days
        dst = cur if abs(gap) <= 3 else prev if 300 <= gap <= 560 else None
        if dst is None: continue
        if k != "employees" and a.get("unitRef"): unit = unit or a["unitRef"]
        if k not in dst or rank < dst[k][0]: dst[k] = (rank, x)
    if not cur: return None
    r = {"n": num, "d": D.isoformat(), "cur": {k: round(v[1], 2) for k, v in cur.items()}, "prev": {k: round(v[1], 2) for k, v in prev.items()}}
    if unit and "GBP" not in unit.upper(): m = re.search(r'id="' + re.escape(unit) + r'".*?iso4217:([A-Z]{3})', s, re.S); r["ccy"] = m.group(1) if m else unit[:8]
    if re.search(r'EntityDormantTruefalse"[^>]*>\s*true', s, re.I): r["dormant"] = True
    if "aterial uncertaint" in s:
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))
        if any(not HEDGE.search(t[max(0, m.start() - 110):m.start()]) for m in DOUBT.finditer(t)): r["going_concern_doubt"] = True
    return r
PATH = None
def chunk(names):
    z = zipfile.ZipFile(PATH); out = []
    for n in names:
        m = re.match(r"Prod\d+_\d+_([A-Z0-9]{8})_(\d{8})\.(?:html|xml|xhtml)$", n.rsplit("/", 1)[-1])
        if not m: continue
        try: r = one(z.read(n).decode("utf-8", "ignore"), m.group(1), m.group(2))
        except Exception: r = None
        out.append(json.dumps(r, separators=(",", ":")) if r else None)
    return out
def run(z):
    global PATH
    PATH = "/tmp/acc.zip"
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + z, headers=UA), timeout=900) as r, open(PATH, "wb") as f:
                while True:
                    b = r.read(1 << 22)
                    if not b: break
                    f.write(b)
            names = zipfile.ZipFile(PATH).namelist(); break
        except Exception as e: print("retry", type(e).__name__, flush=True)
    else: raise SystemExit("download failed " + z)
    st = collections.Counter(files=len(names)); out = []
    with get_context("fork").Pool(4) as pool:
        for res in pool.imap_unordered(chunk, [names[i:i + 400] for i in range(0, len(names), 400)]):
            for x in res:
                st["accounts"] += 1
                if x: out.append(x); st["with_figures"] += 1; st["doubt"] += '"going_concern_doubt"' in x; st["with_turnover"] += '"turnover"' in x; st["dormant"] += '"dormant"' in x; st["negative_net_assets"] += '"net_assets":-' in x.split('"prev"')[0]
    store.put(f"src/fin/uk/{z.rsplit('/', 1)[-1][:-4]}.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); print("accounts", z, dict(st), flush=True); os.unlink(PATH)
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "list"
    if a == "list":
        z = zips("en_monthlyaccountsdata.html"); print("monthly files", len(z), re.findall(r"[^\"'<> ]*onthly[^\"'<> ]*", page("en_monthlyaccountsdata.html"))[:12], file=sys.stderr)
        print(json.dumps(z[:12]))
    elif a == "daily":
        have = {k.rsplit("/", 1)[-1][:-6] for k, _ in store.ls("src/fin/uk/")}
        for z in zips("en_accountsdata.html") + zips("en_monthlyaccountsdata.html"):   # the month's file stays up for seven days only, so the nightly run looks for it
            if z.rsplit("/", 1)[-1][:-4] not in have: run(z)
    else: run(a)
