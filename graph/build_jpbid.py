"""jpbid-v1: who represents Japanese firms cleared to bid for city contracts, and firms on other municipal lists that print the firm with its representative.
Chiba City (every list in force), Sapporo City (April 2018) and the BODIK catalogue of about 300 public bodies, only sets marked CC BY there; Chiba and Sapporo publish under CC BY 4.0.
The lists carry no corporate number: a firm is placed on the national register (jp-v1) only where its full name with its legal form and its town, or its prefecture, or in the whole country, belongs to exactly one live company; the rest is left out and counted.
Kept: firm, representative, publisher, day of the list. Not kept: telephone, street. Firms without a legal form (one person's business) are left out. A representative signs for the firm; that does not say he owns it. Prints counts only.
Usage: build_jpbid.py [test]"""
import collections, csv, gzip, io, json, os, re, sys, time, unicodedata, urllib.parse as up, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import openpyxl, xlrd
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings("ignore"); st = collections.Counter()
OLD = str.maketrans("髙﨑濵濱邊邉齋齊澤國廣櫻眞證德惠榮龍嶋冨", "高崎浜浜辺辺斎斉沢国広桜真証徳恵栄竜島富"); N = lambda x: unicodedata.normalize("NFKC", str(x or ""))
sq = lambda x: re.sub(r"[\s・･.,，．。’'’\-‐－ー]", "", N(x)).translate(OLD).upper(); town = lambda x: re.sub(r"^.+?郡", "", sq(x))
SHORT = [("(株)", "株式会社"), ("(有)", "有限会社"), ("(同)", "合同会社"), ("(名)", "合名会社"), ("(資)", "合資会社"), ("(一社)", "一般社団法人"), ("(一財)", "一般財団法人"), ("(公社)", "公益社団法人"), ("(公財)", "公益財団法人"), ("(医)", "医療法人"), ("(福)", "社会福祉法人"), ("(特非)", "特定非営利活動法人"), ("(農)", "農事組合法人")]
def full(n):
    n = clean(N(n))
    for a, b in SHORT: n = n.replace(a, b)
    return n
CORP = re.compile(r"会社|法人|組合"); PER = re.compile(r"[\u3040-\u30ff\u3400-\u9fff々〆ヶ ]{2,14}|[A-Za-zァ-ヶー][A-Za-zァ-ヶー .,'・=\-]{3,40}")
PREF = re.compile(r"^(北海道|東京都|京都府|大阪府|.{2,3}県)"); TOWN = re.compile(r"^((?:.{1,4}郡)?.{1,6}?[市区町村](?:.{1,4}区)?)")
REP = re.compile("代表者(氏)?名|代表者役職・氏名|^代表者$"); NAME = re.compile("商号|業者名|事業者名|法人名|申請者.*名称|設置者|^名称$|会社名"); ADR = re.compile("所在地(?!区分)|住所")
POST = re.compile(r"^(代表取締役(社長|会長)?|取締役(社長)?|理事長|代表理事|代表社員|代表執行役|執行役員?|支配人|社長|会長|代表)+[ :]*")
C = "https://www.city.chiba.jp/zaiseikyoku/shisan/keiyaku/"; S = "https://ckan.pf-sapporo.jp/dataset/003add54-3c7f-444c-8d40-d17a4599386d/resource/"
WORDS = ["入札参加資格者名簿", "有資格業者名簿", "業者名簿", "産業廃棄物処理業者名簿", "屋外広告業", "介護保険事業所一覧", "障害福祉サービス事業所一覧", "指定管理者", "介護サービス事業所一覧"]
def sheets(b):
    if b[:2] == b"PK":
        for w in openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True): yield list(w.iter_rows(values_only=True))
    elif b[:4] == b"\xd0\xcf\x11\xe0":
        for w in xlrd.open_workbook(file_contents=b).sheets(): yield [w.row_values(i) for i in range(w.nrows)]
    elif b:
        for e in ("utf-8-sig", "cp932"):
            try: t = b.decode(e); break
            except UnicodeDecodeError: t = b.decode("cp932", "replace")
        yield list(csv.reader(io.StringIO(t)))
F = {}
def take(url, who, day, home=None):
    r = subprocess.run(["curl", "-sSL", "--fail", "-m", "120", "--max-filesize", "12000000", "-A", UA, url], capture_output=True)
    if r.returncode: st["files not reachable"] += 1; return
    st["files read"] += 1
    try: tables = list(sheets(r.stdout))
    except Exception: st["files not readable"] += 1; return
    for R in tables:
        for i, h in enumerate(R[:12]):
            h = [sq(c) for c in h]; p = [j for j, c in enumerate(h) if REP.search(c) and "役職名" not in c]; a = [j for j, c in enumerate(h) if NAME.search(c) and not REP.search(c)]; d = [j for j, c in enumerate(h) if ADR.search(c) and "支店" not in c]
            if p and a: break
        else: continue
        for x in R[i + 1:]:
            if len(x) <= max(p[0], a[0]): continue
            nm, w = full(x[a[0]]), POST.sub("", clean(N(x[p[0]]))); st["lines read"] += 1
            if not CORP.search(nm): st["left out: no legal form in the name"] += 1; continue
            if not PER.fullmatch(w) or CORP.search(w) or len(re.sub(r"\s", "", w)) < 3: st["left out: no person named"] += 1; continue
            adr = re.sub(r"\s", "", N(x[d[0]])) if d and len(x) > d[0] else ""; m = PREF.match(adr); pf = m[1] if m else None; t = TOWN.match(adr[len(pf or ""):]) if adr else None
            k = (sq(nm), pf or "", t[1] if t else "")
            if k not in F or F[k][2] < day: F[k] = (nm, w, day, who, url)
    time.sleep(10 if "sapporo" in url else 1)
page = curl(C + "h2627meibo.html").decode("utf-8", "replace"); L = sorted(set(re.findall(r'href="([^"]+_meibo_\d{6}\.xlsx)"', page))); st["Chiba files"] = len(L)
if not L: raise SystemExit("Chiba's page changed: nothing written")
for h in L:
    m = re.search(r"_(\d\d)(\d\d)(\d\d)\.xlsx", h); take(up.urljoin(C, h), "Chiba City", f"{2018 + int(m[1])}-{m[2]}-{m[3]}")   # 08 = year 8 of Reiwa, 2026
for f in ("3fbc4111-7395-4527-8cd5-8d124d6bee26/download/seizou20180401.csv", "77cd943b-f701-4739-9927-5898a1df46ea/download/oroshikouri20180401.csv", "f9fc115f-58fa-404a-a828-f91cd28bc458/download/ippanservice20180401.csv", "cf49ca56-b43c-4554-8f14-ca66ad9ba0b6/download/kensetsuservice20180401.csv", "e9799ac8-5a22-4a80-b597-cf59c1e0a8dd/download/kouji20180401.csv"): take(S + f, "Sapporo City", "2018-04-01")
seen = set()
for w in WORDS:
    for d in json.loads(curl('https://data.bodik.jp/api/3/action/package_search?rows=200&q=' + up.quote('title:"%s"' % w)))["result"]["results"]:
        if not re.match(r"cc-by(-[\d.]+)?$", str(d.get("license_id")).lower()): st["sets under another licence: left out"] += 1; continue
        for f in d["resources"]:
            x = f["url"]
            if x in seen or "data.bodik.jp" not in x or (f.get("format") or "").upper() not in ("CSV", "XLSX", "XLS"): continue
            seen.add(x); take(x, clean((d.get("organization") or {}).get("title")) or "a public body", (f.get("last_modified") or f.get("created") or d.get("metadata_modified") or "2018-01-01")[:10])
want = {k[0] for k in F}; st["firm names"] = len(want)
def scan(i):
    d = store.get(f"src/graph/jp-v1/entities/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if l and (e := json.loads(l)).get("status") == "active" and (q := sq(e.get("name"))) in want: out.append((q, e.get("region") or "", town(e.get("city")), e["bid"]))
    return out
AT, PR, ALL = (collections.defaultdict(set) for _ in range(3))
with ProcessPoolExecutor(4, mp_context=__import__("multiprocessing").get_context("fork")) as ex:
    for R in ex.map(scan, range(NS)):
        for q, p, c, b in R: AT[(q, p, c)].add(b); PR[(q, p)].add(b); ALL[q].add(b)
best = {}
for (q, pf, tw), v in F.items():
    for s, how in ((AT.get((q, pf, town(tw))) if pf and tw else None, "country+legal_name+town"), (PR.get((q, pf)) if pf else None, "country+legal_name+prefecture"), (ALL.get(q) if not pf else None, "country+legal_name")):
        if s and len(s) == 1: break
    else: st["not placed: no such live company, or several"] += 1; continue
    b = next(iter(s)); st["placed by " + how.split("+")[-1]] += 1
    if b not in best or best[b][0][2] < v[2]: best[b] = (v, how)
W = writer("jpbid-v1")
for b, ((nm, who, day, by, url), how) in best.items():
    x = person_bid(f"JP-LOCAL:{b}|{re.sub(chr(92) + 's+', '', who).translate(OLD)}"); ev = {"src": "jp-city-bidders", "seen": day, "url": url, "record": by}
    W.put("entities", x, {"bid": x, "kind": "person", "name": who, "country": "JP", "method": "unresolved_local"})
    link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative (named on a city's list of firms)", "status": "active" if day >= "2025" else None, "as_of": day, "basis": "source_states", "conf": 0.9 if how != "country+legal_name" else 0.86, "method": how, "ev": ev})
st["companies with their representative named"] = len(best); print("newest", max(v[2] for v in F.values()), "years", dict(collections.Counter(v[0][2][:4] for v in best.values())))
if not TEST and len(best) < 5000: raise SystemExit("too few companies placed: nothing written")
W.close(dict(st))
