"""mn-v1: every company and organisation ever registered in Mongolia, trading, closed or struck off. Source: General Authority for State Registration, open data (https://opendata.burtgel.gov.mn, whole files free, CC BY 4.0; its robots page asks machines to take these files
and to leave the pages of single companies and people alone, which is done). Kept: register number, name, legal form, status, first and last day, address, ownership type, number of founders, main trade, branches with their manager. The file of founders names no company, so no founder is tied to one.
Prints counts only.   Usage: build_mn.py [test] [folder with the files]"""
import collections, csv, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); W = writer("mn-v1"); seen = {}; D = ARGS[0] if ARGS else "/tmp/mn"; os.makedirs(D, exist_ok=True); U = "https://opendata.burtgel.gov.mn"; ev = {"src": "mn-register", "seen": DAY, "url": U}
def table(n):
    p = f"{D}/{n}.csv"
    if not ARGS: curl(f"{U}/api/v1/downloads/{n}.csv", 2400, p); time.sleep(10)   # the wait its robots page asks for
    with open(p, encoding="utf-8-sig", newline="") as f: yield from csv.DictReader(f)
T = dict(zip("АБВГДЗИЙКЛМНОӨПРСТУҮФЫЭЪЬ", "A B V G D Z I I K L M N O U P R S T U U F Y E I I".split())); T.update({"Е": "E", "Ё": "YO", "Ж": "J", "Х": "KH", "Ц": "TS", "Ч": "CH", "Ш": "SH", "Щ": "SHCH", "Ю": "YU", "Я": "YA"})
latin = lambda s: clean("".join(T.get(c, c) for c in s.upper())); LAT = {"ХХК": "LLC", "ХК": "JSC"}
FORM = [(r"^ХХК /ББСБ/", "Limited liability company, non-bank financial institution"), (r"^ХХК /ДААТГАЛ", "Limited liability company, insurer"), (r"^ХХК /АУДИТ", "Limited liability company, auditor"), (r"^ХХК /ГХО/", "Limited liability company with foreign investment"), (r"ХАДГАЛАМЖ ЗЭЭЛ|ХЗХ", "Savings and credit cooperative"), (r"ӨМГӨӨЛЛИЙН", "Law firm, limited liability company"), (r"ХХК|ЧӨЛӨӨТ БҮС", "Limited liability company"), (r"ХК\b|ХУВЬЦААТ", "Joint-stock company"), (r"НҮТББ|ГҮТББ|ХОЛБОО", "Association or non-governmental organisation"), (r"ХОРШОО", "Cooperative"), (r"НӨХӨРЛӨЛ", "Partnership"),
        (r"САН$", "Foundation"), (r"ШБ|ШАШНЫ", "Religious organisation"), (r"ҮЙЛДВЭРЧНИЙ", "Trade union"), (r"ХМБ|МЭДЭЭЛЛИЙН", "Media organisation"), (r"^ТГ$|ТӨЛӨӨЛӨГЧИЙН", "Representative office of a foreign company"), (r"БОЛОВСРОЛ", "Educational organisation"), (r"ТБАГ|ТӨРИЙН|ААТҮГ|УТҮГ|ОНТҮГ", "State or municipal organisation")]
form = lambda *x: next((v for k, v in FORM for y in x if re.search(k, clean(y).upper())), clean(x[0]) or None)
STATE = {"Хэвийн": "Active", "Улсын бүртгэлээс хасагдсан": "Struck off the register", "Татан буугдсан": "Dissolved", "Хориг тавьсан": "Active, restricted by the authorities", "Хэсэгчилсэн хориг тавьсан": "Active, partly restricted by the authorities", "Татан бууж байна": "In dissolution", "Нэгдсэн": "Merged", "Нийлүүлсэн": "Merged into another company", "Хуваасан": "Divided"}
OWN = {"Хувийн": "Private", "Хувийн / Хамтарсан /": "Private, joint venture", "Гадаад улсын": "Foreign", "Төрийн өмчийн": "State", "ОНӨ-н оролцоотой": "Part municipal", "Орон нутгийн өмчийн": "Municipal", "ОНӨ-н оролцоотой / Хам /": "Part municipal, joint venture", "ТӨ-н оролцоотой": "Part state", "ТӨ-н оролцоотой / Хам /": "Part state, joint venture"}
ok = lambda d: d if re.match(r"(18|19|20)\d\d-\d\d-\d\d$", d or "") and d <= DAY else None
OUT = {}
for r in table("entities"):
    st["read"] += 1; n = clean(r["registerNumber"]); nm = clean(r["name"]).strip(" ,;\"'")
    if r["jurisdictionCode"] != "MN": st["firms abroad and bodies without a Mongolian number, left out"] += 1; continue
    if not re.match(r"\d{7}$", n) or len(nm) < 2: st["no usable number or name"] += 1; continue
    if n in OUT and (OUT[n]["status"] == "Active" or r["status"] != "Хэвийн"): st["twice"] += 1; continue
    f = clean(r["companyTypeName"]); short = f.split()[0] if f else ""; end = ok(r["dissolutionDate"]); cyr = bool(re.search("[А-Яа-яӨөҮү]", nm)); lat = latin(nm) if cyr else nm.upper(); short = short if short in LAT else ""
    b = company_bid("MN-REG", n); seen[r["recordId"]] = b; parts = [clean(x) for x in (r["registeredAddress"] or "").split(",")]; fc = clean(r["founderCount"])
    OUT[n] = no({"bid": b, "kind": "company", "name": f"{lat} {LAT[short]}" if short and LAT[short] not in lat.split() else lat, "name_local": f"{nm} {short}".strip() if cyr else None, "ids": [f"MN-REG:{n}"], "country": "MN", "legal_form": form(f, r["companyTypeFullName"]), "status": STATE.get(clean(r["status"]), "Not stated"),
        "founded": ok(r["foundingDate"]), "ended": end if clean(r["status"]) != "Хэвийн" else None, "address": latin(", ".join(p for p in parts if p)).title()[:200] or None, "city": latin(parts[0]).title() if parts and parts[0] else None, "ownership_type": OWN.get(clean(r["ownershipType"])), "founders": int(fc) if fc.isdigit() and 0 < int(fc) < 100000 else None, "ev": ev})
for e in OUT.values(): W.put("entities", e["bid"], e); W.put("ids", e["bid"], {"id": e["ids"][0], "bid": e["bid"], "method": "official_id"}); st["organisations"] += 1; st["trading"] += e["status"].startswith("Active"); st["with the number of founders"] += "founders" in e
had = set()
for r in table("branches"):
    b = seen.get(r["recordId"]); w = f"{clean(r['managerFirstName'])} {clean(r['managerLastName'])}".strip(" ."); st["branches"] += 1
    if not b or len(w.split()) < 2 or re.search(r"\d", w): continue
    p = clean(r["managerPseudonymId"]); x = person_bid(f"MN-REG-PERSON:{p}" if p else f"MN-REG-LOCAL:{b}|{w.upper()}")
    if (x, b) in had: continue
    had.add((x, b)); W.put("entities", x, no({"bid": x, "kind": "person", "name": latin(w).title(), "name_local": w if re.search("[А-Яа-я]", w) else None, "method": None if p else "unresolved_local"}))
    link(W, {"type": "officer_of", "from": x, "to": b, "role": "Manager of a branch", "status": "active", "from_date": ok(r["registeredDate"]), "basis": "source_states", "conf": 0.9 if p else 0.5, "method": "official_id" if p else "unresolved_local", "ev": ev}); st["branch managers"] += 1
print(dict(st), flush=True)
if not TEST and st["organisations"] < 300_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
