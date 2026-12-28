"""twfood-v1: Taiwan, every firm entered in the food firms' register, with its official business number: importers, makers, restaurants, shops. How many places of each kind, in which counties.
Food and Drug Administration, open data (data.gov.tw set 8938, "food firms' register"). The page states: "Open Government Data License, version 1.0" (business use allowed, source named: https://data.gov.tw/license). No robots file on the file's host.
Kept: name, business number, counties, number of places by kind, the first entry number. Not kept: street addresses. It names no owner (twowner-v1 and reg4-v1 do). Prints counts only.   Usage: build_twfood.py [test] [the file, already fetched]"""
import collections, csv, io, os, re, sys, tempfile, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
U = "https://data.fda.gov.tw/data/opendata/export/97/csv"; st = collections.Counter(); F = next((a for a in ARGS if os.path.isfile(a)), None)
CITY = dict(x.split("=") for x in "台北市=Taipei|新北市=New Taipei|桃園市=Taoyuan|台中市=Taichung|台南市=Tainan|高雄市=Kaohsiung|基隆市=Keelung|新竹市=Hsinchu|新竹縣=Hsinchu County|苗栗縣=Miaoli|彰化縣=Changhua|南投縣=Nantou|雲林縣=Yunlin|嘉義市=Chiayi|嘉義縣=Chiayi County|屏東縣=Pingtung|宜蘭縣=Yilan|花蓮縣=Hualien|台東縣=Taitung|澎湖縣=Penghu|金門縣=Kinmen|連江縣=Lienchiang".split("|"))
KIND = {"公司/商業登記": "registered firm", "餐飲場所": "restaurant or canteen", "販售場所": "shop or warehouse", "工廠/製造場所": "factory"}
if not F: F = tempfile.mkdtemp() + "/f"; curl(U, 1800, F)
b = open(F, "rb"); z = b.read(2) == b"PK"; b.seek(0); h = zipfile.ZipFile(b) if z else None
def check(n):   # the check digit of a Taiwanese business number (rule of 2023: divisible by 5)
    s = sum(sum(divmod(int(c) * w, 10)) for c, w in zip(n, (1, 2, 1, 2, 1, 2, 4, 1))); return s % 5 == 0 or n[6] == "7" and (s + 1) % 5 == 0
G = {}
for r in csv.DictReader(io.TextIOWrapper(h.open(h.namelist()[0]) if z else b, "utf-8-sig", errors="replace", newline="")):
    st["entries"] += 1; n, nm = clean(r["公司統一編號"]), clean(r["公司或商業登記名稱"])
    if not n: st["stalls and others without a business number: left out"] += 1; continue
    if not re.fullmatch(r"\d{8}", n) or not check(n): st["no sound business number"] += 1; continue
    if len(nm) < 2: st["no name"] += 1; continue
    k = KIND.get(clean(r["登錄項目"])); st["entries: " + (k or "other")] += 1; g = G.setdefault(n, {"n": collections.Counter(), "k": collections.Counter(), "c": collections.Counter(), "home": None, "no": None}); g["n"][nm] += 1; g["k"][k or "other"] += 1
    c = CITY.get(clean(r["業者地址"]).replace("臺", "台")[:3]); g["c"][c] += bool(c)
    if k == "registered firm" or not g["no"]: g["home"], g["no"] = c or g["home"], clean(r["食品業者登錄字號"])
if not TEST and len(G) < 200_000: raise SystemExit("the file is short: nothing written")
W = writer("twfood-v1"); reg = company_bid("AUTHORITY", "TW-FDA"); ev = {"src": "tw-tfda-food-register", "seen": DAY, "url": "https://data.gov.tw/dataset/8938"}; W.put("entities", reg, {"bid": reg, "kind": "company", "name": "Food and Drug Administration, Taiwan", "country": "TW", "ev": ev})
for n, g in G.items():
    b = company_bid("TW-BAN", n); nm = g["n"].most_common(1)[0][0]; st["firms"] += 1; st["firms whose name says company"] += "公司" in nm; st["firms with a factory"] += g["k"]["factory"] > 0; st["firms with several places"] += sum(g["k"].values()) > 2
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"TW-BAN:{n}"], "country": "TW", "city": g["home"], "ev": ev})); W.put("ids", b, {"id": f"TW-BAN:{n}", "bid": b, "method": "official_id"})
    W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Entry in the food firms' register, needed to make, import, sell or serve food in Taiwan", "reference": g["no"], "status": "active", "as_of": DAY, "places": {k: v for k, v in g["k"].items() if k != "registered firm"} or None, "counties": [c for c, _ in g["c"].most_common(6) if c] or None, "basis": "source_states", "conf": 0.97, "method": "official_id", "ev": ev}))
W.close(dict(st))
