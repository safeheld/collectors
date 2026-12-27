"""twowner-v1: who owns Taiwan's sole proprietorships and partnerships, which no national file says whole. Two official lists print the person in charge beside the business:
 New Taipei City, Economic Development Department, list of business registrations, open and closed (352,000): https://data.gov.tw/dataset/125322
 Ministry of Economic Affairs, businesses newly registered and businesses whose entry changed, every county, the last months: https://data.gov.tw/dataset/6668 and https://data.gov.tw/dataset/6669
Open Government Data License, version 1.0 (any use, the source named): https://data.gov.tw/license . Kept: business number, name, form, city, first and last day, the person in charge. Not kept: street. The number is the one tw-trader-v1 carries, so they meet.
Prints counts only.   Usage: build_twowner.py [test]"""
import collections, csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); CITY = {"臺北市": "Taipei", "台北市": "Taipei", "新北市": "New Taipei", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "基隆市": "Keelung", "新竹市": "Hsinchu City", "新竹縣": "Hsinchu County", "苗栗縣": "Miaoli", "彰化縣": "Changhua", "南投縣": "Nantou",
    "雲林縣": "Yunlin", "嘉義市": "Chiayi City", "嘉義縣": "Chiayi County", "屏東縣": "Pingtung", "宜蘭縣": "Yilan", "花蓮縣": "Hualien", "臺東縣": "Taitung", "澎湖縣": "Penghu", "金門縣": "Kinmen", "連江縣": "Lienchiang"}
def roc(d):
    d = re.sub(r"\D", "", d or ""); m = re.fullmatch(r"(\d{2,3})(\d\d)(\d\d)", d)
    if not m or not "01" <= m.group(2) <= "12" or not "01" <= m.group(3) <= "31": return None
    return f"{int(m.group(1)) + 1911}-{m.group(2)}-{m.group(3)}"
B = {}   # number -> [name, form, city, opened, closed, person, as of, source]
def take(n, nm, form, city, a, z, who, day, src):
    n = re.sub(r"\D", "", n or ""); nm, who = clean(nm), clean(who).replace("　", "").strip(" ,、")
    if len(n) != 8 or len(nm) < 2: st["no number or no name"] += 1; return
    if len(who) < 2 or re.search(r"\d|[＊*○Ｏ]|公司|有限|（歿）", who) or len(who) > 40: who = None; st["no usable person"] += 1
    o = B.get(n)
    if o and (o[6] or "") > (day or ""): return
    B[n] = [nm, form, city, a or (o and o[3]), z, who or (o and o[5]), day, src]
data = curl("https://data.ntpc.gov.tw/api/datasets/1ae53d31-a418-4209-83cb-474d91b7f3fc/csv/file", 900).decode("utf-8-sig", "replace")
for r in csv.DictReader(io.StringIO(data)):
    st["New Taipei rows"] += 1; f = re.sub(r"^\d+", "", r["org_code"] or ""); m = re.fullmatch(r"(\d{3})(\d\d)", clean(r["yyymmroc"])); take(r["ban_no"], r["buss_name"], f, "新北市", roc(r["set_app_date"]), roc(r["close_app_date"]), r["res_name"], f"{int(m.group(1)) + 1911}-{m.group(2)}" if m else None, "tw-ntpc-business")
del data
for ds in (6668, 6669):
    d = json.loads(curl(f"https://data.gov.tw/api/v2/rest/dataset/{ds}", 120))["result"]["distribution"]
    for x in {q["resourceDownloadUrl"]: q for q in d}.values():
        m = re.match(r"(\d{4})年(\d+)月", x.get("resourceDescription") or ""); day = f"{m.group(1)}-{int(m.group(2)):02d}" if m else None
        try: t = curl(x["resourceDownloadUrl"], 300).decode("utf-8-sig", "replace")
        except SystemExit: st["monthly lists not answered"] += 1; continue
        for r in csv.DictReader(io.StringIO(t)):
            if "負責人" not in r: st["monthly lists without the person"] += 1; break
            st["ministry rows"] += 1; take(r["統一編號"], r["商業名稱"], r["組織型態"], clean(r["縣市名稱"]), roc(r.get("設立日期")), None, r["負責人"], day, "tw-moea-business")
W = writer("twowner-v1"); URL = {"tw-ntpc-business": "https://data.gov.tw/dataset/125322", "tw-moea-business": "https://data.gov.tw/dataset/6668"}; FORM = {"獨資": "Sole proprietorship", "合夥": "Partnership"}
for n, (nm, form, city, a, z, who, day, src) in B.items():
    b = company_bid("TW-BAN", n); sole = form == "獨資"; ev = no({"src": src, "as_of": day, "seen": DAY, "url": URL[src]})
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True if sole else None, "name": nm, "ids": [f"TW-BAN:{n}"], "country": "TW", "city": CITY.get(city), "legal_form": FORM.get(form, "Branch of a sole proprietorship or partnership" if form else None), "status": "Closed" if z else "Active", "founded": a, "ended": z, "ev": ev})); W.put("ids", b, {"id": f"TW-BAN:{n}", "bid": b, "method": "official_id"})
    st["businesses"] += 1; st["businesses open"] += not z
    if not who: continue
    x = person_bid(f"TW-LOCAL:{n}|{who}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "method": "unresolved_local"}); st["with the person in charge"] += 1; st["open, with the person in charge"] += not z
    link(W, {"from": x, "to": b, "type": "controls" if sole else "officer_of", "role": "Owner (sole proprietor)" if sole else "Person in charge", "from_date": None, "to_date": z, "status": "ended" if z else "active", "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev})
if not TEST and st["with the person in charge"] < 250_000: raise SystemExit("too few businesses read: nothing written")
W.close(dict(st))
