"""jpfac-v1: every foreign factory accredited or registered to make medicines and medical devices for Japan, and the company that runs it: 20,398 factories of 15,459 companies, 3,977 of them in China. One of the few official files that ties a Chinese factory to its owner company.
Source: Pharmaceuticals and Medical Devices Agency, Japan, "List of accredited and registered foreign manufacturers", whole file, renewed about once a month (https://www.pmda.go.jp/review-services/drug-reviews/foreign-mfr/0003.html). Licence: Public Data License 1.0, Japan (https://www.pmda.go.jp/0048.html): free use, also commercial, with the source named and changes stated.
Second file, small: food stopped at Japan's ports this financial year, with maker, shipper, Japanese importer and reason (Ministry of Health, Labour and Welfare, same licence). Older years are in a format this reader does not open.
Kept: company, factory, registration number, kind, dates, town where the source sets it apart. Not kept: streets. Prints counts only.
Usage: build_jpfac.py [test] [list.xlsx] [violations.xlsx]"""
import zipfile, xml.etree.ElementTree as E
from tradekit import *
PAGE = "https://www.pmda.go.jp/review-services/drug-reviews/foreign-mfr/0003.html"; VIOL = "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/shokuhin/yunyu_kanshi/ihan/index.html"; st = collections.Counter(); by = collections.Counter(); X = [a for a in ARGS if a.endswith(".xlsx")]; q = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
def rows(p):   # one row at a time: the sheet is large when opened
    z = zipfile.ZipFile(p); S = []
    for _, e in E.iterparse(z.open("xl/sharedStrings.xml")):
        if e.tag == q + "si": S.append("".join(t.text or "" for r in e if r.tag != q + "rPh" for t in r.iter(q + "t"))); e.clear()   # rPh = reading aid printed above the characters
    for _, e in E.iterparse(z.open("xl/worksheets/sheet1.xml")):
        if e.tag == q + "row":
            o = {}
            for c in e:
                v = c.find(q + "v")
                if v is not None: o[re.sub(r"\d", "", c.get("r"))] = S[int(v.text)] if c.get("t") == "s" else v.text
            e.clear(); yield o
def first(page, rx, to):   # the file's address changes with each issue: read from the page
    m = re.search(rx, curl(page, 90).decode("utf-8", "replace"), re.S)
    if not m: raise SystemExit("the page has changed, no file found: nothing written")
    curl("https://" + page.split("/")[2] + m.group(1), 600, to); return to
F = X[0] if X else first(PAGE, r'href="(/files/\d+\.xlsx)"', "/tmp/jpfac.xlsx"); V = X[1] if len(X) > 1 else first(VIOL, r'href="(/content/\d+\.xlsx)"', "/tmp/jpviol.xlsx")
def serial(x):
    try: return time.strftime("%Y-%m-%d", time.gmtime((float(x) - 25569) * 86400)) if 20000 < float(x) < 80000 else None
    except (TypeError, ValueError): return None
# the column is headed 'name of the corporation', so every name in it is kept
JP = dict(x.split("=") for x in "アメリカ合衆国=US|中華人民共和国=CN|ドイツ=DE|大韓民国=KR|フランス=FR|英国=GB|台湾=TW|イタリア=IT|スイス=CH|インド=IN|イスラエル=IL|スウェーデン=SE|カナダ=CA|アイルランド=IE|オランダ=NL|スペイン=ES|デンマーク=DK|ベルギー=BE|オーストリア=AT|メキシコ=MX|マレーシア=MY|タイ=TH|ベトナム=VN|シンガポール=SG|オーストラリア=AU|フィンランド=FI|ポーランド=PL|チェコ=CZ|ハンガリー=HU|ポルトガル=PT|パキスタン=PK|ブラジル=BR|インドネシア=ID|フィリピン=PH|ニュージーランド=NZ|ノルウェー=NO|香港=HK|コスタリカ=CR|トルコ=TR|"
          "ドミニカ共和国=DO|スロベニア=SI|スロバキア=SK|ギリシャ=GR|リトアニア=LT|ラトビア=LV|エストニア=EE|ルーマニア=RO|ブルガリア=BG|クロアチア=HR|アルゼンチン=AR|チリ=CL|南アフリカ=ZA|スリランカ=LK|リヒテンシュタイン=LI|ルクセンブルク=LU|モナコ=MC|マルタ=MT|プエルトリコ=PR|ロシア=RU|ウクライナ=UA|ベラルーシ=BY|サウジアラビア=SA|アラブ首長国連邦=AE|エジプト=EG|チュニジア=TN|モロッコ=MA|カンボジア=KH|ミャンマー=MM|ラオス=LA|ネパール=NP|バングラデシュ=BD|ペルー=PE|コロンビア=CO|エクアドル=EC|キューバ=CU|アイスランド=IS|キプロス=CY|サンマリノ=SM|セルビア=RS|マカオ=MO|イラン=IR|モンゴル=MN|ケニア=KE|ガーナ=GH|エチオピア=ET|ナイジェリア=NG|タンザニア=TZ|コートジボワール=CI|モーリシャス=MU|ウルグアイ=UY|ブルキナファソ=BF|パナマ=PA|グアテマラ=GT|ホンジュラス=HN".split("|"))
def land(x):
    x = clean(x); m = next((v for k, v in JP.items() if x.startswith(k)), None)
    if x and not m: miss[x] += 1
    return m
miss = collections.Counter(); W = writer("jpfac-v1"); seen = set(); ev = {"src": "jp-pmda-foreign-makers", "seen": DAY, "url": PAGE}; reg = company_bid("REGULATOR", "Pharmaceuticals and Medical Devices Agency, Japan"); W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": "Pharmaceuticals and Medical Devices Agency", "country": "JP", "ev": ev})
KIND = {"医療機器外国製造業者": "medical devices", "医薬品外国製造業者": "medicines", "体外診断用医薬品外国製造業者": "diagnostic products", "医薬部外品外国製造業者": "quasi-drugs", "再生医療等製品外国製造業者": "regenerative medicine products"}; CO = {}
def native(x):   # characters missing from the Japanese set are printed as reading aids: put the Chinese ones back; narrow kana widened
    x = re.sub(r"股<hka>[^<]*</hka>", "股份", str(x or "")); x = re.sub(r"深<hka>[^<]*</hka>", "深圳", x); return tidy(unicodedata.normalize("NFKC", re.sub(r"</?hka>", "", x)))
same = lambda a, b: a == b or len("".join(norm(a))) > 3 and "".join(norm(a)) == "".join(norm(b))
for i, r in enumerate(rows(F)):
    if i < 3 or not re.fullmatch(r"\d{4,7}", r.get("A") or ""): continue
    st["factories read"] += 1; c = land(r.get("S")); co = native(r.get("C") or r.get("B")); fa = native(r.get("K") or r.get("J")); no_ = clean(r.get("G")); end = serial(r.get("O")); gone = serial(r.get("P"))
    if not c or not usable(co): st["no country or name"] += 1; continue
    live = not gone and (end or "") >= DAY; kind = KIND.get(clean(r.get("H")), "medical products"); b = place(c, co)
    if b not in seen: seen.add(b); by[c] += 1; st["companies"] += 1; st["companies in Chinese or Japanese script"] += bool(re.search(r"[\u4e00-\u9fff]", co)); W.put("entities", b, no({"bid": b, "kind": "company", "name": co, "country": c, "jp_applicant_code": r["A"], "identity": "unresolved", "method": "name+country", "conf": 0.7, "activity": "Makes " + kind + " for the Japanese market", "ev": ev}))
    f = b
    if usable(fa) and not same(fa, co):
        f = company_bid("JP-PMDA-SITE", no_) if no_ else place(c, fa)
        if f not in seen: seen.add(f); W.put("entities", f, no({"bid": f, "kind": "company", "name": fa, "country": c, "identity": "unresolved", "site_note": "Factory", "activity": "Factory making " + kind, "ev": ev}))
        link(W, {"from": b, "to": f, "type": "branch_parent_of", "class": "company_runs_factory", "status": "active" if live else "ended", "basis": "source_states", "conf": 0.95, "method": "register_record", "ev": ev}); st["company to factory links"] += 1; st["Chinese company to factory links"] += c == "CN"
    W.put("links", f, no({"from": f, "to": reg, "type": "holds_licence", "licence_type": "Foreign factory registered to make " + kind + " for Japan", "reference": no_ or None, "status": "active" if live else "ended", "from_date": serial(r.get("N")), "to_date": gone or end, "basis": "source_states", "conf": 1.0, "method": "register_record", "ev": ev})); st["registrations"] += 1; st["registrations in force"] += live; st["Chinese registrations"] += c == "CN"; st["Chinese registrations in force"] += c == "CN" and live
ev = {"src": "jp-mhlw-import-violations", "seen": DAY, "url": VIOL}; R = {}
for i, r in enumerate(rows(V)):
    if i < 2 or not r.get("A"): continue
    st["border rejection rows"] += 1; c = land(r.get("E")); m, h = tidy((r.get("C") or r.get("D") or "").split("\n")[0]), clean(r.get("H"))
    if not c or not usable(m) or len(h) < 3 or not re.search(r"会社|法人|組合|商店|\b(CO|LTD|INC|KK|LLC)\b|[A-Z]{3}", h): st["maker or importer not named as a firm"] += 1; continue
    a, b = place(c, m), company_bid("FOREIGN-NAME", "JP|" + re.sub(r"\s", "", h)); d = serial(r.get("L")); g = R.setdefault((a, b), [0, d, d, [], [], m, c, h]); g[0] += 1; g[2] = max(g[2] or "", d or "") or None; g[3].append(clean(r["A"])[:60]); g[4].append(clean(r.get("F"))[:80])
for (a, b), g in R.items():
    if a not in seen: seen.add(a); W.put("entities", a, {"bid": a, "kind": "company", "name": g[5], "country": g[6], "identity": "unresolved", "method": "name+country", "conf": 0.6, "activity": "Makes or ships food", "ev": ev})
    if b not in seen: seen.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": g[7], "country": "JP", "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": ev})
    link(W, {"from": a, "to": b, "type": "shipped_to", "class": "shipment_evidence", "shipments": g[0], "refused_at_border": g[0], "first_seen": g[1], "last_seen": g[2], "products": sorted(set(g[3]))[:4], "refusal_reasons": sorted(set(g[4]))[:3], "note": "Food stopped at Japan's ports because it broke the food law.", "basis": "source_states", "conf": 0.8, "method": "name_as_published", "ev": ev}); st["border rejection pairs"] += 1; st["Chinese border rejection pairs"] += g[6] == "CN"
print("companies by country", by.most_common(14), "| countries not recognised", miss.most_common(8), flush=True)
if not TEST and st["registrations"] < 15_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
