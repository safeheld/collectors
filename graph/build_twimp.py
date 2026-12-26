"""twimp-v1: who brings which foreign factory's products into Taiwan, and every firm registered there to import or export with its English name and its representative. Five official files, renewed daily or weekly:
medical device licences and medicine licences (Food and Drug Administration, Taiwan: importer with its tax number, foreign factory, country), food stopped at the border since 2023 (importer, foreign maker or exporter, reason), foreign drug plants whose approval was withdrawn, and the register of importers and exporters (International Trade Administration).
Licence: Open Government Data License, Taiwan, version 1.0 (https://data.gov.tw/license): free use, also commercial, with the source named. The English name in the traders' register is what joins a Taiwanese firm in foreign customs files to its tax number.
A licence shows that the importer may sell this factory's product; it is not proof of a shipment, and each link says so. Not kept: streets, telephones. Prints counts only.
Usage: build_twimp.py [test] [folder with 68.zip, 36.zip, 52.csv, traders.csv already fetched] [notraders]"""
import io, zipfile
from tradekit import *
DIR = next((a for a in ARGS if os.path.isdir(a)), None); T = DIR or "/tmp/twimp"; os.makedirs(T, exist_ok=True); st = collections.Counter(); by = collections.Counter(); X = "https://data.fda.gov.tw/data/opendata/export/"
SRC = {"68.zip": X + "68/csv", "36.zip": X + "36/csv", "52.csv": X + "52/csv", "traders.csv": "https://www.trade.gov.tw/OpenData/getOpenData.aspx?oid=678DFEBC68102C72"}
if "notraders" in ARGS: SRC.pop("traders.csv")
for f, u in SRC.items():
    if not os.path.exists(f"{T}/{f}"): curl(u, 900, f"{T}/{f}")
def table(f):   # the site sends a zip or a plain file, as it likes
    b = open(f"{T}/{f}", "rb"); z = b.read(2) == b"PK"; b.seek(0); h = zipfile.ZipFile(b) if z else None; yield from csv.DictReader(io.TextIOWrapper(h.open(h.namelist()[0]) if z else b, "utf-8-sig", errors="replace", newline=""))
ZH = dict(x.split("=") for x in "中國大陸=CN|中國=CN|香港=HK|澳門=MO|日本=JP|越南=VN|印尼=ID|美國=US|印度=IN|泰國=TH|韓國=KR|法國=FR|智利=CL|菲律賓=PH|馬來西亞=MY|澳大利亞=AU|義大利=IT|西班牙=ES|緬甸=MM|埃及=EG|土耳其=TR|墨西哥=MX|秘魯=PE|德國=DE|塞席爾=SC|加拿大=CA|新加坡=SG|南非=ZA|羅馬尼亞=RO|巴西=BR|荷蘭=NL|斯里蘭卡=LK|保加利亞=BG|巴基斯坦=PK|巴拉圭=PY|阿拉伯聯合大公國=AE|紐西蘭=NZ|阿根廷=AR|奈及利亞=NG|汶萊=BN|波蘭=PL|肯亞=KE|克羅埃西亞=HR|瑞士=CH|摩洛哥=MA|瓜地馬拉=GT|伊朗=IR|挪威=NO|以色列=IL|烏克蘭=UA|希臘=GR|玻利維亞=BO|斐濟=FJ|丹麥=DK|比利時=BE|寮國=LA|坦尚尼亞=TZ|馬爾他=MT|英國=GB|衣索比亞=ET|孟加拉=BD|尼加拉瓜=NI|巴拿馬=PA|哥斯大黎加=CR|貝里斯=BZ|立陶宛=LT|奧地利=AT|柬埔寨王國=KH|葡萄牙=PT|瑞典=SE|芬蘭=FI|厄瓜多=EC|哥倫比亞=CO|捷克=CZ|匈牙利=HU|愛爾蘭=IE|蒙古=MN|尼泊爾=NP".split("|"))
W = writer("twimp-v1"); done = set(); MAK = {}; NAMED = {}
def importer(ban, nm, ev):
    nm = clean(nm); ban = re.sub(r"\D", "", ban or "")
    if not nm: return None
    if len(ban) == 8:
        b = company_bid("TW-BAN", ban); NAMED.setdefault(nm, b)
        if b not in done: done.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"TW-BAN:{ban}"], "country": "TW", "ev": ev}); W.put("ids", b, {"id": f"TW-BAN:{ban}", "bid": b, "method": "official_id"}); st["Taiwanese importers with number"] += 1
        return b
    b = NAMED.get(nm) or place("TW", nm)
    if b not in done and nm not in NAMED: done.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "country": "TW", "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": ev}); st["Taiwanese importers by name"] += 1
    return b
def maker(c, nm, ev, **k):
    nm = tidy(nm)
    if not c or not usable(nm): return None
    b = place(c, nm)
    if b not in MAK: MAK[b] = c; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": c, "identity": "unresolved", "method": "name+country", "conf": 0.6, **k, "ev": ev})); st["foreign factories"] += 1; by[c] += 1
    return b
if "traders.csv" in SRC:
    ev = {"src": "tw-traders-register", "seen": DAY, "url": "https://data.gov.tw/dataset/79641"}
    for r in table("traders.csv"):
        ban, nm = clean(r["統一編號"]), clean(r["廠商中文名稱"]); st["trader rows"] += 1
        if not re.fullmatch(r"\d{8}", ban) or not nm: st["trader without a number or name"] += 1; continue
        b = company_bid("TW-BAN", ban); done.add(b); NAMED[nm] = b; en = clean(r["廠商英文名稱"]); i, e = r["進口資格"] == "有", r["出口資格"] == "有"
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "name_en": en or None, "ids": [f"TW-BAN:{ban}"], "country": "TW", "may_import": i, "may_export": e, "trader_since": day(r["原始登記日期"]), "ev": ev})); W.put("ids", b, {"id": f"TW-BAN:{ban}", "bid": b, "method": "official_id"}); st["registered traders"] += 1; st["allowed to import or export today"] += i or e
        p = clean(r["代表人"])
        if len(p) < 2 or firm(p) or supply_shape.is_org(p) or re.search(r"公司|有限|商行|企業|基金|協會|\d", p): st["no usable representative"] += 1; continue
        x = person_bid(f"TW-TRADE-LOCAL:{b}|{re.sub(r'\s', '', p)}"); W.put("entities", x, {"bid": x, "kind": "person", "name": p, "method": "unresolved_local"})   # a person is known inside one firm only
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative", "as_of": day(r["核發日期"]), "status": "active" if i or e else "unknown", "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev}); st["representatives named"] += 1
for f, cls, lbl, act, page in (("68.zip", "medical_device_registration", "device", "Maker of medical devices", "9576"), ("36.zip", "medicine_licence", "medicine", "Maker of medicines", "9122")):
    ev = {"src": f"tw-tfda-{lbl}-licences", "seen": DAY, "url": f"https://data.gov.tw/dataset/{page}"}; P = Pairs()
    for r in table(f):
        st[lbl + " rows"] += 1; c = clean(r["製造廠國別"]).upper(); c = c if re.fullmatch(r"[A-Z]{2}", c) else None
        if c == "TW" or not c: st[lbl + " made in Taiwan or country not given"] += 1; continue
        b = maker(c, r["製造商名稱"], ev, activity=act); a = b and importer(r["申請商統一編號"], r["申請商名稱"], ev)
        if a: P.add(a, b, r["英文品名"] or r["中文品名"], day(r["發證日期"]), not clean(r["註銷狀態"]) and (day(r["有效日期"]) or "9") >= DAY)
    for (a, b), q in P.d.items():
        link(W, {"from": a, "to": b, "type": "buys_from", "class": cls, "status": "active" if q["live"] else "ended", "approvals": q["n"], "approvals_in_force": q["live"], "first_seen": q["a"], "last_seen": q["z"], "products": [x for x, _ in q["w"].most_common(5)], "note": "Holds Taiwan's licence for this factory's product. Not proof of a shipment.", "basis": "source_states", "conf": 0.8, "method": "official_id+name", "ev": ev}); st[lbl + " pairs"] += 1; st[f"Chinese {lbl} pairs"] += MAK[b] == "CN"; st[lbl + " pairs in force"] += bool(q["live"])
ev = {"src": "tw-tfda-border-rejections", "seen": DAY, "url": "https://data.gov.tw/dataset/6133"}; R = {}
for r in table("52.csv"):
    st["border rejection rows"] += 1; c = ZH.get(clean(r["產地"])); b = maker(c, r["製造廠或出口商名稱"], ev, activity="Makes or exports food"); a = b and importer(None, r["進口商名稱"], ev)
    if a: q = R.setdefault((b, a), [0, None, None, collections.Counter(), collections.Counter()]); q[0] += 1; d = day(r["發布日期"]); q[1] = min(q[1] or d, d or q[1]) if d or q[1] else None; q[2] = max(q[2] or "", d or "") or None; q[3][clean(r["主旨"])[:60]] += 1; q[4][clean(r["原因"])[:60]] += 1
for (b, a), q in R.items():
    link(W, {"from": b, "to": a, "type": "shipped_to", "class": "shipment_evidence", "shipments": q[0], "refused_at_border": q[0], "first_seen": q[1], "last_seen": q[2], "products": [x for x, _ in q[3].most_common(4)], "refusal_reasons": [x for x, _ in q[4].most_common(3)], "note": "Food stopped at Taiwan's border because it broke the food rules.", "basis": "source_states", "conf": 0.8, "method": "name_as_published", "ev": ev}); st["border rejection pairs"] += 1; st["Chinese border rejection pairs"] += MAK[b] == "CN"
print("factories by country", by.most_common(14), flush=True)
if not TEST and (st["device pairs"] < 18_000 or st["medicine pairs"] < 5_000 or "traders.csv" in SRC and st["registered traders"] < 300_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
