"""twlabour-v1: Taiwan, employers penalised for breaking labour law, the whole country: wages and hours, pensions, accident insurance, health and safety, equal treatment, hiring, union rights; and suppliers barred from public contracts. With the person in charge the notice names.
Ministry of Labour, open data (data.gov.tw sets 109896, 109897, 109898, 110908, 155978, 156800, 156904, 166670); Public Construction Commission, barred suppliers (set 5988). Each set's page states: "Open Government Data License, version 1.0" (business use allowed, source named: https://data.gov.tw/license).
The labour files print a name, not a number. A company (its name ends in "company") is placed on its business number only where the ministry's register of traders (set 79641) or the food firms' register (set 8938) prints that exact name with exactly one number; company names are unique in Taiwan, shop names are not, so a shop is kept by its name and its owner. A private person without a business is left out.
One record a company, law and year: how many penalties, the sum, the largest. Penalties can be under appeal or later withdrawn: the note is kept. Prints counts only.   Usage: build_twlabour.py [test] [folder with files already fetched]"""
import collections, csv, io, json, os, re, sys, tempfile, unicodedata, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
M = "https://apiservice.mol.gov.tw/OdService/download/A17000000J-0"; LAW = {   # set: (file, event, the law in English)
    "109896": ("30225-svj", "pay_and_hours", "Labour Standards Act: wages, working time, records"), "109898": ("30227-POn", "pay_and_hours", "Labour Pension Act: pension payments for staff"),
    "156800": ("30471-WCv", "pay_and_hours", "Occupational Accident Insurance Act: staff not insured or under-declared"), "155978": ("30466-h0a", "workplace_safety", "Occupational Safety and Health Act"),
    "109897": ("30226-sop", "workplace_discrimination", "Gender Equality in Employment Act"), "110908": ("30228-p2G", "workplace_discrimination", "Employment Service Act: discrimination and false hiring"),
    "156904": ("30472-56W", "workplace_discrimination", "Older Workers Employment Act: age discrimination"), "166670": ("30542-tEK", "union_rights", "Labour Union Act: acts against a union")}
SIDE = {"traders": "https://www.trade.gov.tw/OpenData/getOpenData.aspx?oid=678DFEBC68102C72", "food": "https://data.fda.gov.tw/data/opendata/export/97/csv", "barred": "https://web.pcc.gov.tw/vms/rvlm/rvlmPublicSearch/queryRVFile/json"}
HAVE = next((a for a in ARGS if os.path.isdir(a)), None); st = collections.Counter(); TMP = tempfile.mkdtemp()
def raw(n, u):
    p = next((f"{HAVE}/{x}" for x in (f"twl_{n}", f"tw_{n}.csv", f"tw_{n}.json") if HAVE and os.path.exists(f"{HAVE}/{x}")), None)
    if not p: p = f"{TMP}/{n}"; curl(u, 1800, p); time.sleep(1)
    b = open(p, "rb").read()
    if b[:2] == b"PK": z = zipfile.ZipFile(io.BytesIO(b)); b = z.read(z.namelist()[0])
    try: return b.decode("utf-8-sig")
    except UnicodeDecodeError: return b.decode("cp950", "replace")
rows = lambda t: csv.DictReader(io.StringIO(t, newline=""))
sq = lambda x: re.sub(r"[\s　]+", "", unicodedata.normalize("NFKC", str(x or ""))).replace("臺", "台")
def day(s): m = re.fullmatch(r"(20\d\d)(\d\d)(\d\d)", clean(s)); return f"{m[1]}-{m[2]}-{m[3]}" if m and "01" <= m[2] <= "12" else None
def roc(s): m = re.match(r"(\d{2,3})(\d\d)(\d\d)\b", clean(s)); return f"{int(m[1]) + 1911}-{m[2]}-{m[3]}" if m else None
FIRM = re.compile(r"公司|商行|企業|行號|工作室|事務所|診所|醫院|學校|大學|中學|小學|幼兒園|補習班|協會|基金會|工會|公會|合作社|農會|漁會|管理委員會|委員會|餐廳|餐飲|飯店|旅館|民宿|工廠|工程|實業|商店|商號|藥局|超市|便利|加油站|養護|護理|中心|政府|公所|銀行|寺|宮|教會|館|坊|店|廠|社|行|號|堂|屋|園|處|局|所|隊|部|會|院|村|莊|軒|閣|鋪|舖|攤|吧|城|Inc|Ltd|Co\b", re.I)
PER = re.compile(r"[\u4e00-\u9fff·．.]{2,6}|[A-Za-z][A-Za-z .,'\-]{3,38}")
def who_is(s):   # "Name of the firm (person in charge)", "person that is the shop X", or a person alone
    s = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s or "")).strip(" .,;，。"); p = None; sure = False
    m = re.fullmatch(r"(.+?)\s*[（(]+\s*(?:負責人|代表人|即)?[:：]?\s*([^()（）]*?)\s*[)）]+\s*", s)
    if m and FIRM.search(m[1]): s, p = m[1].strip(), m[2].strip()
    elif re.match(r"^[^即]{2,12}即.{2,}", s) and not re.search(r"公司.*即", s): p, _, s = s.partition("即"); s = re.sub(r"[（(].*$", "", s).strip(" )）"); sure = True
    elif m and FIRM.search(m[2]): p, s = m[1].strip(), re.sub("^即", "", m[2]).strip()
    elif m and re.fullmatch(r"[\u4e00-\u9fff]{2,4}", m[2]) and m[1] != m[2] and len(m[1]) > 3 and not re.search(r"自然人|議員|委員|候選|擬參選|" + m[2], m[1]): s, p, sure = m[1].strip(), m[2], True   # a trade name with its owner behind it
    if p and s.startswith(p + "即") and len(s) > len(p) + 2: s = s[len(p) + 1:]
    s = re.sub(r"^(負責人|事業單位)[:：]", "", s).strip(); p = re.sub(r"\s", "", p) if p and re.search(r"[\u4e00-\u9fff]", p) else p
    if p and (not PER.fullmatch(p) or FIRM.search(p) and len(p) > 4 or re.search(r"公司|分公司|原名|已", p)): p = None
    return (s, p) if (sure or FIRM.search(s)) and 2 <= len(s) <= 70 and s != p else (None, None)
IDX = collections.defaultdict(set)   # exact company name -> business numbers
for r in rows(raw("traders", SIDE["traders"])):
    if re.fullmatch(r"\d{8}", clean(r["統一編號"])) and "公司" in r["廠商中文名稱"]: IDX[sq(r["廠商中文名稱"])].add(clean(r["統一編號"]))
st["company names in the traders' register"] = len(IDX)
for r in rows(raw("food", SIDE["food"])):
    if re.fullmatch(r"\d{8}", clean(r["公司統一編號"])) and "公司" in r["公司或商業登記名稱"]: IDX[sq(r["公司或商業登記名稱"])].add(clean(r["公司統一編號"]))
st["company names with a number"] = len(IDX); G, NAME, BOSS = {}, {}, {}
def place(nm, p):
    k = sq(nm); base = re.sub(r"(公司).{1,14}?(分公司|營業所|門市|廠)$", r"\1", k)
    for q in (k, base):
        if "公司" in q and len(IDX.get(q, ())) == 1: n = next(iter(IDX[q])); return ("TW-BAN", n), base != k and q == base
    return ("FOREIGN-NAME", f"TW|{base}" if "公司" in base else f"TW|{k}|{sq(p)}"), False
for ds, (f, event, law) in LAW.items():
    n = 0
    for r in rows(raw(ds, M + f)):
        n += 1; nm, p = who_is(r.get("事業單位名稱或負責人")); d = day(r.get("處分日期")) or day(r.get("公告日期"))
        if not nm: st["a private person or no firm's name: left out"] += 1; continue
        if not d or not "2005" <= d[:4] <= DAY[:4]: st["no usable date"] += 1; continue
        k, part = place(nm, p); show = re.sub(r"(公司).{1,14}?(分公司|營業所|門市|廠)$", r"\1", nm) if part else nm; NAME.setdefault(k, show); st["placed on a business number"] += k[0] == "TW-BAN"
        if p and d > BOSS.get(k, ("", ""))[0]: BOSS[k] = (d, p)
        money = re.sub(r"[^\d]", "", r.get("罰鍰金額") or r.get("處分金額或滯納金") or ""); money = int(money) if money and len(money) < 10 else 0; hurt = re.sub(r"\D", "", r.get("職業災害之罹災人數") or "")
        g = G.setdefault((k, ds, d[:4]), {"c": 0, "p": 0, "top": (-1,), "last": d, "hurt": 0, "app": 0, "by": collections.Counter()}); g["c"] += 1; g["p"] += money; g["last"] = max(g["last"], d); g["hurt"] += int(hurt) if hurt and len(hurt) < 4 else 0
        g["app"] += "訴願中" in (r.get("備註說明") or ""); g["by"][clean(r["主管機關"])] += 1
        if money > g["top"][0]: g["top"] = (money, d, clean(r["處分字號"])[:60], clean(r["違法法規法條"])[:120], clean(r["違反法規內容"])[:160])
    st[f"penalties read, set {ds}"] = n; st["penalties read"] += n
    if n < {"109896": 60000, "109898": 300000, "156800": 15000, "155978": 60000}.get(ds, 1): raise SystemExit(f"set {ds} is short ({n}): nothing written")
W = writer("twlabour-v1"); made = set()
def ent(k):
    b = company_bid(*k)
    if b not in made: made.add(b); num = k[0] == "TW-BAN"; W.put("entities", b, no({"bid": b, "kind": "company", "name": NAME[k], "ids": [f"TW-BAN:{k[1]}"] if num else None, "country": "TW", "identity": None if num else "unresolved", "ev": {"src": "tw-mol-penalties", "seen": DAY, "url": "https://announcement.mol.gov.tw/"}})); num and W.put("ids", b, {"id": f"TW-BAN:{k[1]}", "bid": b, "method": "official_id"}); st["firms"] += 1; st["firms on a business number"] += num
    return b
def boss(k, b, p, d, ev, how):
    x = person_bid(f"TW-LOCAL:{k[1]}|{re.sub(r'\s', '', p)}"); y = (x, b)
    if y in made: return
    made.add(y); W.put("entities", x, {"bid": x, "kind": "person", "name": p, "method": "unresolved_local"}); st["people named in charge"] += 1
    link(W, {"from": x, "to": b, "type": "officer_of", "role": "Person in charge " + how, "as_of": d, "status": "recorded", "basis": "source_states", "conf": 0.85, "method": "unresolved_local", "ev": ev})
for (k, ds, y), g in G.items():
    b = ent(k); f, event, law = LAW[ds]; t = g["top"]; ev = {"src": "tw-mol-penalties", "seen": DAY, "url": f"https://data.gov.tw/dataset/{ds}"}
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": event, "from_date": f"{y}-01-01", "last_date": g["last"], "status": "recorded", "year": int(y), "cases": g["c"], "penalty": g["p"] or None, "currency": "TWD", "law": law, "authority": g["by"].most_common(1)[0][0], "people_hurt": g["hurt"] or None, "under_appeal": g["app"] or None,
        "largest": no({"penalty": t[0] if t[0] > 0 else None, "date": t[1], "case": t[2], "article": t[3], "what": t[4]}) if len(t) > 1 else None, "basis": "source_states" if k[0] == "TW-BAN" else "buckingham_infers", "conf": 0.93 if k[0] == "TW-BAN" else 0.7, "method": "full_legal_name_unique" if k[0] == "TW-BAN" else "as_named", "ev": ev})); st["records written"] += 1; st["records: " + event] += 1
    if k in BOSS: boss(k, b, BOSS[k][1], BOSS[k][0], ev, "(named in the penalty notice)")
for r in json.loads(raw("barred", SIDE["barred"]))["Rvlmd_List"]["Rvlmd"]:   # barred suppliers: number, name, person in charge, why, from when to when
    n = str(r.get("Corporation_Number") or "").zfill(8); nm = clean(r["Corporation_Name"]); st["bans read"] += 1
    if not re.fullmatch(r"\d{8}", n) or not nm or n == "0" * 8: st["ban without a number"] += 1; continue
    k = ("TW-BAN", n); NAME.setdefault(k, nm); b = ent(k); a, z = roc(r["Effective_Date"]), roc(r["Expire_Date"]); ev = {"src": "tw-pcc-barred", "seen": DAY, "url": "https://data.gov.tw/dataset/5988"}
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "public_contract_ban", "from_date": a, "to_date": z, "status": "ended" if z and z < DAY else "active", "authority": clean(r["Announce_Agency_Name"]), "case": clean(r["Case_no"])[:60], "what": clean(r["GPA101_Caluse"])[:200] or None, "contract": clean(r["Case_Name"])[:160] or None, "law": "Government Procurement Act, article 101", "basis": "source_states", "conf": 0.97, "method": "official_id", "ev": ev})); st["bans written"] += 1
    p = clean(r["Supplier_Principal"])
    if p and PER.fullmatch(p) and not re.search("公司", p): boss(k, b, p, a, ev, "(named in the ban)")
W.close(dict(st))
