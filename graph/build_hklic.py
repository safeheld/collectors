"""hklic-v1: Hong Kong, firms that hold a licence or are on a register of a government department: electrical contractors (with their disciplinary notices), radio dealers, sellers of poisons and medicines, money lenders, telecoms carriers and service providers, pesticide dealers, gas contractors, plumbing contractors; and winners of government supply contracts.
Open data of the Hong Kong Government. Terms, https://data.gov.hk/en/terms-and-conditions : the data may be copied and distributed "for both commercial and non-commercial purposes on a free-of-charge basis", source named.
Kept: name in English and Chinese, licence, number, end day, district, disciplinary notices. Not kept: telephone, e-mail, street. No list prints the company number: a limited company stands by its full name inside Hong Kong (a name is unique on that register); a shop by its name and its licence. Names that read as a private person's are left out.
"X O/B Y LIMITED" means shop X operated by company Y: the company holds the licence, the shop is its trade name. Prints counts only.   Usage: build_hklic.py [test]"""
import collections, csv, datetime, io, json, os, re, sys, time, openpyxl
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
from firmname import firm
O, E, st = "https://www.ofca.gov.hk/filemanager/ofca/common/datagovhk/", "https://www.emsd.gov.hk/filemanager/en/", collections.Counter()
CN = re.compile(r"[\u3400-\u9fff]"); LTD = re.compile(r"\b(LIMITED|LTD|INC|CORPORATION|LLC|PLC)\b\.?|有限公司", re.I)
WORK = re.compile(r"\b(CO|COMPANY|ENGINEER\w*|ELECTRIC\w*|SERVICES?|TRADING|TECHNOLOG\w*|SYSTEMS?|DECORATION|DESIGN|CONTRACTORS?|WORKS|CENTRE|CENTER|PHARMACY|DISPENSARY|MEDICINE|STORES?|SHOP|SUPERMARKET|HOSPITAL|CLINIC|SCHOOL|COLLEGE|UNIVERSITY|HOTEL|BANK|INTERNATIONAL|ENTERPRISES?|INDUSTR\w*|DEVELOPMENT|AIR ?CONDITION\w*|REPAIR\w*|MAINTENANCE|DEPARTMENT|GROUP|HOUSE|PRODUCTS?|SUPPL\w+|FACTORY|EQUIPMENT|LAMP|LIGHT\w*|TELECOM\w*|MACHINERY|INTERIOR|FIRM|ASSOCIAT\w*)\b", re.I); WCN = re.compile(r"公司|工程|電業|電器|水電|行$|店|藥房|藥行|中心|集團|企業|裝飾|設計|冷氣|機電|服務|貿易|科技|醫院|診所|商|社$|廠|堂|號|記$|坊|屋|樓|所$")
def iso2(s):
    if isinstance(s, datetime.datetime): return s.strftime("%Y-%m-%d")
    s = clean(s)
    for f in ("%d/%m/%Y", "%d-%b-%y", "%d %b %Y", "%d-%b-%Y", "%Y-%m-%d", "%d/%b/%Y"):
        try: return datetime.datetime.strptime(s, f).strftime("%Y-%m-%d")
        except ValueError: pass
def xl(u): R = openpyxl.load_workbook(io.BytesIO(curl(u)), read_only=True).worksheets[0].iter_rows(values_only=True); h = [clean(x) for x in next(R)]; return [dict(zip(h, r)) for r in R if any(r)]
def tab(u): b = curl(u); t = b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8-sig", "replace"); return [{clean(k): clean(v) for k, v in r.items() if k and not isinstance(v, list)} for r in csv.DictReader(io.StringIO(t, newline=""))]
W = writer("hklic-v1"); made, done = {}, set()
def ent(b, rec):
    if b not in made: made[b] = 1; W.put("entities", b, no({"bid": b, **rec}))
    return b
AUTH = {"EMSD": "Electrical and Mechanical Services Department, Hong Kong", "OFCA": "Office of the Communications Authority, Hong Kong", "DH": "Department of Health, Drug Office, Hong Kong", "CR": "Companies Registry, Registrar of Money Lenders, Hong Kong", "AFCD": "Agriculture, Fisheries and Conservation Department, Hong Kong", "WSD": "Water Supplies Department, Hong Kong", "GLD": "Government Logistics Department, Hong Kong"}
def auth(a): return ent(company_bid("AUTHORITY", "HK-" + a), {"kind": "company", "name": AUTH[a], "country": "HK", "ev": {"src": "hk-open-data", "seen": DAY, "url": "https://data.gov.hk"}})
def split(s):   # English and Chinese in one cell, and "shop O/B company"
    s = clean(s); m = re.match(r"^(.*?)\s*\(\s*([^()]*[\u3400-\u9fff][^()]*)\)\s*$", s); en, zh = (m[1], clean(m[2])) if m else ((s, None) if not CN.search(s) else (None, s) if not re.search(r"[A-Za-z]{3}", s) else (s, None)); shop = None
    if en and not zh and (m := re.match(r"^([\u3400-\u9fff（）()]{3,})\s+([A-Za-z].{4,})$", en)): zh, en = m[1], m[2]
    if zh and "未有" in zh: zh = None
    if en and re.search(r"\bO/B\b", en, re.I): shop, en = (clean(x) for x in re.split(r"\bO/B\b", en, maxsplit=1, flags=re.I)); shop = shop.strip(" -") or None
    if en: en = re.sub(r"(\b(?:LIMITED|LTD)\b\.?)\s+(?=\S).*$", r"\1", en) if not re.search(r"\(.*(LIMITED|LTD).*\)", en) else en   # the branch written behind the company's name
    return en or None, zh, shop
def take(a, what, ref, en, zh, end, url, shop=None, **more):
    st["lines"] += 1; nm = en or zh
    if not nm or not (LTD.search(nm) or zh and LTD.search(zh) or firm(nm) or WORK.search(nm) or zh and WCN.search(zh)): st["reads as a private person: left out"] += 1; return None
    lim = bool(LTD.search(en or "") or LTD.search(zh or "")); key = " ".join(norm(en)) if en and norm(en) else re.sub(r"\s", "", zh or nm); b = company_bid("FOREIGN-NAME", f"HK|{key}" if lim else f"HK|{key}|{a} {ref}")
    if b not in made: st["firms"] += 1; st["limited companies"] += lim
    ent(b, {"kind": "company", "name": nm, "name_local": zh if zh != nm else None, "country": "HK", "identity": "unresolved", "ev": {"src": "hk-open-data", "seen": DAY, "url": url}})
    if (b, what, ref) in done: return b
    done.add((b, what, ref)); st["licences: " + what] += 1
    W.put("links", b, no({"from": b, "to": auth(a), "type": "holds_licence", "licence_type": what, "reference": ref, "status": "ended" if end and end < DAY else "active", "to_date": end, "trade_name": shop, "as_of": DAY, **more, "basis": "source_states", "conf": 0.95, "method": "as_named", "ev": {"src": "hk-open-data", "seen": DAY, "url": url}})); return b
u = E + "content_458/dataset/registered_electrical_contractor.xlsx"; R = xl(u); floor = {"electrical": len(R)}
for r in R:
    b = take("EMSD", "Registered electrical contractor", clean(r["Registered Electrical Contractor No."]), clean(r["English Name"]) or None, clean(r["Chinese Name"]) or None, iso2(r["Expiry Date"]), u)
    for i in "12345" if b else "":
        d = iso2(r.get(f"Disciplinary Action Gazette Date {i}"))
        if d: W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "register_mark", "from_date": d, "what": "Disciplinary action against a registered electrical contractor, published in the Government Gazette", "case": "Government Notice " + clean(r.get(f"Government Notice No. {i}")), "authority": AUTH["EMSD"], "status": "recorded", "basis": "source_states", "conf": 0.95, "method": "as_named", "ev": {"src": "hk-open-data", "seen": DAY, "url": clean(r.get(f"Government Notice URL English {i}")) or u}})); st["disciplinary notices"] += 1
time.sleep(1); u = O + "xru_en.csv"; R = tab(u); floor["radio"] = len(R)
for r in R: take("OFCA", "Radio dealer licence (unrestricted)", r["LICENCE_NO"], *(lambda n: (n, None) if not CN.search(n) else (None, n))(r["LICENSEE_NAME"]), None, u)
for f, what in (("carrier_lic_en.csv", "Telecoms carrier licence"), ("clots_licensee_en.csv", "Registered telecoms service provider (class licence)")):
    time.sleep(1); u = O + f; R = tab(u); st[f"rows {f}"] = len(R)
    for r in R:
        k = next((k for k in r if re.search(r"licensee|name|company", k, re.I) and not re.search(r"no\b|number|type|address", k, re.I)), None); n = next((k for k in r if re.search(r"licen[cs]e.*no|registration.*no|number", k, re.I)), None)
        if k and r[k]: en, zh, shop = split(r[k]); take("OFCA", what, r.get(n) or re.sub(r"\W+", "-", r[k])[:40], en, zh, None, u, shop)
time.sleep(1); u = "https://www.drugoffice.gov.hk/eps/psi/DrugDealerList.xml"; R = ET.fromstring(curl(u)).findall("drugDealer"); floor["drug"] = len(R)
for r in R: g = lambda t: clean(r.findtext(t)); en, zh, shop = split(g("companyName")); take("DH", "Medicines and poisons: " + g("licenceType"), g("companyAddress")[:0] + (g("district") or "Hong Kong") + " / " + (shop or en or zh or ""), en, zh, None, u, shop, district=g("district").title() or None)
time.sleep(1); u = "https://www.cr.gov.hk/datagovhk/psi/ml_licensees.csv"; R = tab(u); floor["money lenders"] = len(R)
for r in R: take("CR", "Money lender's licence", r["ML_Lic_No"], r["Name_Eng"] or None, r["Name_Chi"] or None, iso2(r["Expiry_Date"]), u)
for f, what in (("Part_I_Licensee_List.csv", "Pesticides licence, part I"), ("Part_II_Licensee_List.csv", "Pesticides licence, part II")):
    time.sleep(1); u = "https://www.afcd.gov.hk/english/quarantine/qua_pesticide/qua_pes_pes/files/" + f; R = tab(u); st[f"rows {f}"] = len(R)
    for r in R:
        k = next((k for k in r if re.search(r"name|company|licensee", k, re.I) and not re.search("chi|中", k, re.I)), None); n = next((k for k in r if re.search(r"licen[cs]e.*no|no\.", k, re.I)), None)
        if k and r[k]: en, zh, shop = split(r[k]); take("AFCD", what, r.get(n) or r[k][:40], en, zh, None, u, shop)
time.sleep(1); u = "https://www.gld.gov.hk/datagovhk/procurement/ContractsAwarded_EN.csv"
for r in tab(u):
    for nm in re.split(r";|\n", r.get("Contractor(s)") or ""):
        nm = clean(nm)
        if not firm(nm): st["contract without a firm's name"] += 1; continue
        b = ent(company_bid("FOREIGN-NAME", f"HK|{' '.join(norm(nm))}"), {"kind": "company", "name": nm, "country": "HK", "identity": "unresolved", "ev": {"src": "hk-gld-contracts", "seen": DAY, "url": u}}); m = re.search(r"HK\$([\d,.]+)", r.get("Amount") or "")
        link(W, {"from": b, "to": auth("GLD"), "type": "government_contract", "what": clean(r["Particulars"])[:200], "reference": r["Tender Reference"], "from_date": iso2(r["Contract Award Date"]), "value": round(float(m[1].replace(",", "").rstrip("."))) if m else None, "currency": "HKD" if m else None, "awards": 1, "status": "awarded", "basis": "source_states", "conf": 0.9, "method": "as_named", "ev": {"src": "hk-gld-contracts", "seen": DAY, "url": u}}); st["government supply contracts"] += 1
for k, n in {"electrical": 12000, "radio": 4000, "drug": 3000, "money lenders": 1500}.items():
    if floor[k] < n: raise SystemExit(f"{k}: only {floor[k]} rows: nothing written")
W.close({**dict(st), "rows": floor})
