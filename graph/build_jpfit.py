"""jpfit-v1: Japan, companies whose solar, wind, hydro, geothermal or biomass plants the State has certified (all but solar under 20 kW), with the representative the certificate names, the plants and their power.
Agency for Natural Resources and Energy (Ministry of Economy, Trade and Industry), one workbook a prefecture, renewed every month: https://www.fit-portal.go.jp/PublicInfo . Published by law (Act on Renewable Energy Electricity, article 9(6)).
Reuse, https://www.fit-portal.go.jp/Terms : anybody may copy, send and adapt the content, "商用利用も可能です" (business use is also possible), source named; the page says the terms are compatible with CC BY 4.0. robots.txt allows all.
Many plant companies are run by another company: that company is kept too, as the representative company. Kept: company, representative, prefecture and town of its seat, number of plants, kilowatts, prefectures, largest plant, days. Not kept: telephone, street, plot numbers. Plants owned by private persons are left out.
The certificate prints no corporate number: a company is placed on the national register (jp-v1) only where its full name and town, or full name and prefecture, belong to exactly one live company; the rest stands by name and town. Prints counts only.   Usage: build_jpfit.py [test] [how many prefectures]"""
import collections, datetime, gzip, html, io, json, os, re, sys, time, unicodedata, openpyxl
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
P = "https://www.fit-portal.go.jp"; st = collections.Counter(); MOST = next((int(a) for a in ARGS if a.isdigit()), None); ev = {"src": "jp-anre-fit", "seen": DAY, "url": P + "/PublicInfo"}
OLD = str.maketrans("髙﨑濵濱邊邉齋齊澤國廣櫻眞證德惠榮龍嶋冨", "高崎浜浜辺辺斎斉沢国広桜真証徳恵栄竜島富")
sq = lambda x: re.sub(r"[\s・･.,，．。’'’\-‐－ー]", "", unicodedata.normalize("NFKC", str(x or ""))).translate(OLD).upper()
SHORT = [("(株)", "株式会社"), ("(有)", "有限会社"), ("(同)", "合同会社"), ("(合)", "合同会社"), ("(一社)", "一般社団法人"), ("(医)", "医療法人"), ("(福)", "社会福祉法人"), ("(農)", "農事組合法人")]
VS = re.compile("[\ufe00-\ufe0f\U000e0100-\U000e01ef]")   # marks that only choose the drawing of a character
def full(n):
    n = clean(unicodedata.normalize("NFKC", VS.sub("", str(n or ""))))
    for a, b in SHORT: n = n.replace(a, b)
    return n
CORP = re.compile(r"会社|法人|組合|協会|財団|公社|公団|機構|銀行|信用金庫|連合会|学校|大学|(市|区|町|村|県|都|府|道)$|水道局|企業局|事業団|LLC|LLP|Ltd|Inc|Co\.|LIMITED", re.I); PER = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff々〆ヶ ]{2,14}|[A-Za-zァ-ヶー][A-Za-zァ-ヶー .,'・=\-]{2,40}")
PREF = re.compile(r"^(北海道|東京都|京都府|大阪府|.{2,3}県)"); TOWN = re.compile(r"^((?:.{1,4}郡)?.{1,6}?[市区町村](?:.{1,4}区)?)")
BOSSCO = re.compile(r"^(.*(?:会社|法人|組合).*?)\s*(職務執行者|代表取締役(?:社長)?|代表理事|代表社員|理事長|取締役)\s*(.*)$")
KIND = {"太陽光": "solar", "風力": "wind", "水力": "hydro", "地熱": "geothermal", "バイオマス": "biomass"}
town = lambda x: re.sub(r"^.+?郡", "", sq(x))
def day(x):
    if isinstance(x, datetime.datetime): return x.strftime("%Y-%m-%d")
    s = str(x or "").strip(); m = re.match(r"(\d{4})年(\d{1,2})月", s)
    if m: return f"{m[1]}-{int(m[2]):02d}"
    return (datetime.date(1899, 12, 30) + datetime.timedelta(int(float(s)))).isoformat() if re.fullmatch(r"\d{5}(\.0)?", s) else None
def num(x):
    try: return float(str(x).replace(",", ""))
    except ValueError: return 0.0
page = html.unescape(curl(P + "/PublicInfo").decode("utf-8", "replace")); L = list(dict.fromkeys(re.findall(r'href="([^"]*FileDownload[^"]*)"[^>]*>\s*([^<\s]+)', page))); asof = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日\s*時点", re.sub("<[^>]+>", " ", page)); ASOF = f"{asof[1]}-{int(asof[2]):02d}-{int(asof[3]):02d}" if asof else DAY
if len(L) != 47: raise SystemExit(f"{len(L)} files instead of 47: nothing written")
C = {}
for u, pref in L[:MOST]:
    time.sleep(1); ws = openpyxl.load_workbook(io.BytesIO(curl(u if u.startswith("http") else P + u)), read_only=True)["認定設備"]; head = None; n = 0
    for r in ws.iter_rows(values_only=True):
        if head is None:
            if "設備ID" in r: head = {clean(v): i for i, v in enumerate(r) if v}
            continue
        g = lambda c: r[head[c]] if head[c] < len(r) else None
        if not g("設備ID"): continue
        n += 1; nm, who, adr, kind, kw = full(g("発電事業者名")), full(g("代表者名")), clean(unicodedata.normalize("NFKC", str(g("事業者の住所") or ""))), KIND.get(clean(g("発電設備区分")), "other"), num(g("発電出力（kW）"))
        if not CORP.search(nm): st["plants of private persons: left out"] += 1; continue
        m = PREF.match(adr); pf = m[1] if m else None; t = TOWN.match(adr[len(pf):]) if pf else None; key = (sq(nm), pf or "", t[1] if t else ""); d = day(g("新規認定日")) or ""
        c = C.setdefault(key, {"n": nm, "who": ("", ""), "k": collections.Counter(), "kw": 0.0, "p": collections.Counter(), "top": (0, "", ""), "first": d or None, "last": d or None, "ids": [], "by": collections.Counter()}); c["k"][kind] += 1; c["kw"] += kw; c["p"][pref] += 1
        if d: c["first"], c["last"] = min(c["first"] or d, d), max(c["last"] or d, d)
        m2 = BOSSCO.match(full(who))   # a plant company run by another company, through a named person
        if m2 and CORP.search(m2[1]): c["by"][clean(m2[1])] += 1; who = clean(m2[3])
        who = re.sub(r"^(代表取締役(社長|会長)?|取締役(社長)?|代表社員|職務執行者|代表理事|理事長|代表者?|社長)[ 　:]*", "", who)
        if not PER.fullmatch(who) or CORP.search(who): st["representative missing or not a person's name"] += 1; os.environ.get("SHOW") and print("  ?", who[:30])
        elif d >= c["who"][0]: c["who"] = (d, who)
        if kw > c["top"][0]: c["top"] = (kw, kind, pref)
        if len(c["ids"]) < 5: c["ids"].append(str(g("設備ID")))
        st["plants of companies"] += 1
    st["plants read"] += n; st["prefectures"] += 1
    if not n: raise SystemExit(f"{pref}: no plant read, the workbook changed: nothing written")
AT, PR = collections.defaultdict(set), collections.defaultdict(set)
if not TEST or "place" in ARGS:   # the national register: exact full name with town or prefecture (as in jplic-v1)
    want = {k[0] for k in C}
    for i in range(NS):
        d = store.get(f"src/graph/jp-v1/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l and (e := json.loads(l)).get("status") == "active" and (q := sq(e.get("name"))) in want: AT[(q, e.get("region") or "", town(e.get("city")))].add(e["bid"]); PR[(q, e.get("region") or "")].add(e["bid"])
st["different company names"] = len({k[0] for k in C}); W = writer("jpfit-v1"); reg = company_bid("AUTHORITY", "JP-ANRE"); W.put("entities", reg, {"bid": reg, "kind": "company", "name": "Agency for Natural Resources and Energy, Japan", "country": "JP", "ev": ev}); EN = dict(x.split("=") for x in "北海道=Hokkaido|東京都=Tokyo|京都府=Kyoto|大阪府=Osaka".split("|"))
seen = set()
for (q, pf, tw), c in C.items():
    s = AT.get((q, pf, town(tw))) or set(); how = "country+legal_name+town"
    if len(s) != 1: s = PR.get((q, pf)) or set(); how = "country+legal_name+prefecture"
    if len(s) == 1: b = next(iter(s)); st["placed on the national register"] += 1
    else: b = company_bid("FOREIGN-NAME", f"JP|{q}|{pf}{tw}"); how = "as_named"; W.put("entities", b, no({"bid": b, "kind": "company", "name": c["n"], "country": "JP", "region": pf or None, "city": tw or None, "identity": "unresolved", "ev": ev}))
    st["companies"] += 1; own = [f"{k}: {n}" for k, n in c["k"].most_common()]
    W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Certified renewable power plan (feed-in tariff or premium)", "reference": ", ".join(c["ids"]), "status": "active", "as_of": ASOF, "from_date": c["first"], "plants": sum(c["k"].values()), "plants_by_kind": dict(c["k"]), "kilowatts": round(c["kw"]), "prefectures": [p for p, _ in c["p"].most_common(8)], "largest": no({"kilowatts": round(c["top"][0]), "kind": c["top"][1], "prefecture": c["top"][2]}), "basis": "source_states", "conf": 0.95 if how == "as_named" else 0.9, "method": how, "ev": ev}))
    for h, _ in c["by"].most_common(2):
        if sq(h) == q: continue
        o = company_bid("FOREIGN-NAME", f"JP|{sq(h)}")
        if o not in seen: seen.add(o); W.put("entities", o, {"bid": o, "kind": "company", "name": h, "country": "JP", "identity": "unresolved", "ev": ev})
        st["companies run by another company, which is named"] += h == c["by"].most_common(1)[0][0]; link(W, {"from": o, "to": b, "type": "officer_of", "role": "Representative company (runs the plant company, named on its certificate)", "as_of": ASOF, "status": "active", "basis": "source_states", "conf": 0.85, "method": "as_named", "ev": ev})
    if c["who"][1]:
        w = re.sub(r"\s+", "", c["who"][1]).translate(OLD); x = person_bid(f"JP-LOCAL:{b}|{w}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": c["who"][1], "country": "JP", "method": "unresolved_local"}); st["representatives named"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative (named on the power plant's certificate)", "as_of": ASOF, "status": "active", "basis": "source_states", "conf": 0.88, "method": "unresolved_local", "ev": ev})
if not TEST and not MOST and st["companies"] < 20_000: raise SystemExit("too few companies: nothing written")
W.close(dict(st))
