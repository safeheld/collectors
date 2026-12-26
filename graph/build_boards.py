"""Who sits on the board and who holds the shares, from two national registers that publish it openly.
reg4-v1: Taiwan (Department of Commerce: directors, supervisors and managers, the shares each holds and the company each speaks for; Ministry of Finance: registered capital, branches). Open Government Data Licence.
reg5-v1: Argentina, Buenos Aires (Inspeccion General de Justicia: officers, partners, representatives of foreign companies, accounts filed). CC BY 4.0.
People are kept by name and role only. The Argentine file carries identity numbers: they are used in memory to tell that two entries are one person, and are never written, not even scrambled.
reg6-v1: South Korea, corporations selling online or by post (Fair Trade Commission, read by registers/kr_sellers.py: representative, address, own website, trading or closed). No restriction on use.
reg7-v1: Brazil, listed companies (Securities Commission CVM, yearly reference form): every holder step by step up to the top with exact shares and home country, companies held, boards, deals with related parties. ODbL.
reg8-v1: Chile, every legal entity known to the tax office since it began, with start and end of trading, and for those trading last year the sales band, workers and activity.
reg9-v1: Kazakhstan, every legal entity with its director (Ministry of Justice, read by registers/kz.py). Names are written in Latin letters, the register's own beside them.
Prints counts only. Usage: build_boards.py tw|ar|cvm|kr|cl|kz [folder with files already downloaded]"""
import collections, csv, gzip, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import foreign
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); WHAT, HELD = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "/tmp"
UA = "Buckingham-Intelligence/1.0 (hello@safeheld.com)"; st = collections.Counter(); no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}
def fetch(u, name):
    p = os.path.join(HELD, name)
    if not os.path.exists(p):
        r = subprocess.run(["curl", "-sSfL", "--retry", "6", "--retry-all-errors", "-A", UA, u, "-o", p]); assert r.returncode == 0 and os.path.getsize(p) > 1000, "not read: " + name
    return p
clean = lambda v: re.sub(r"\s+", " ", str(v or "").replace("\u3000", " ")).strip()
def both(W, l): l = no(l); W.put("links", l["from"], l); l["to"] != l["from"] and W.put("links", l["to"], l)
def other(W, name, country, src, url, **kw):   # a company known only by the name another company's file gives it. A name with no Latin letters keeps its own characters, or every such name in a country would be one company
    b = foreign.bid(country, None, name)[0] if len("".join(norm(name))) >= 4 else company_bid("FOREIGN-NAME", (country or "ZZ") + "|" + re.sub(r"\s", "", name))
    W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": country, "identity": "unresolved", "ev": {"src": src, "seen": DAY, "url": url}, **kw})); return b

# ---------------------------------------------------------------- Taiwan
# a foreign holder is written with its home country in front: "英屬維京群島商" is a British Virgin Islands company
HOME = {"日": "JP", "日本": "JP", "美": "US", "美國": "US", "英": "GB", "英國": "GB", "德": "DE", "德國": "DE", "法": "FR", "法國": "FR", "韓": "KR", "南韓": "KR", "韓國": "KR", "荷": "NL", "荷蘭": "NL", "瑞士": "CH", "瑞典": "SE", "丹麥": "DK", "挪威": "NO", "芬蘭": "FI", "比利時": "BE", "盧森堡": "LU",
    "義大利": "IT", "西班牙": "ES", "葡萄牙": "PT", "愛爾蘭": "IE", "奧地利": "AT", "捷克": "CZ", "波蘭": "PL", "匈牙利": "HU", "俄羅斯": "RU", "土耳其": "TR", "以色列": "IL", "印度": "IN", "印尼": "ID", "泰": "TH", "泰國": "TH", "越南": "VN", "菲律賓": "PH", "馬來西亞": "MY", "新加坡": "SG", "汶萊": "BN",
    "香港": "HK", "澳門": "MO", "大陸": "CN", "中國大陸": "CN", "加拿大": "CA", "澳大利亞": "AU", "澳洲": "AU", "紐西蘭": "NZ", "巴拿馬": "PA", "巴哈馬": "BS", "貝里斯": "BZ", "百慕達": "BM", "英屬百慕達": "BM", "百慕達群島": "BM", "模里西斯": "MU", "塞席爾": "SC", "賽席爾": "SC", "塞席爾共和國": "SC", "薩摩亞": "WS", "蕯摩亞": "WS", "薩摩爾": "WS", "西薩摩亞": "WS",
    "馬紹爾群島": "MH", "馬紹爾": "MH", "賴比瑞亞": "LR", "塞普勒斯": "CY", "賽普勒斯": "CY", "阿拉伯聯合大公國": "AE", "阿聯": "AE", "列支敦斯登": "LI", "馬爾他": "MT", "安奎拉": "AI", "安吉拉": "AI", "安圭拉": "AI", "英屬安奎拉": "AI", "英屬安吉拉": "AI", "英屬安圭拉": "AI", "英屬曼島": "IM", "英屬澤西": "JE", "英屬澤西島": "JE", "英屬根西島": "GG", "南非": "ZA", "墨西哥": "MX", "巴西": "BR"}
CARIB = [(re.compile(r"維[京爾]|維尔京|維珍"), "VG"), (re.compile(r"[開蓋]曼"), "KY"), (re.compile(r"直布羅陀"), "GI")]
SELF = re.compile(r"^[(（]?(.{1,12}?)商[)）]?[\s\-‧·．.、,:：]*")
GOV = re.compile(r"(?:政府|公所|委員會|基金管理會|[^股]部|署|國庫署|大學|學校|農會|漁會)$"); BODY = re.compile(r"股份有限公司|有限公司|公司$|合作社|企業社|基金會|法人|銀行|[A-Za-z]{3}|株式会社|株式會社|合夥")
def home(n):
    m = SELF.match(n)
    if not m: return None, n
    c = HOME.get(m[1]) or next((c for r, c in CARIB if r.search(m[1])), None); rest = n[m.end():].strip(" )）(（") if c else ""
    return (c, rest) if c and len(rest) > 1 else (None, n)
ROLE = {"董事": "Director", "監察人": "Supervisor", "董事長": "Chairman", "獨立董事": "Independent director", "副董事長": "Vice chairman", "常務董事": "Managing director", "執行業務股東": "Managing partner", "代表公司股東": "Representing partner", "股東": "Shareholder", "在中華民國境內負責人/代表人": "Representative in Taiwan", "訴訟代理人及非訴訟代理人": "Legal agent in Taiwan",
    "臨時管理人": "Temporary manager", "其他負責人": "Person in charge", "重整監督人": "Reorganisation supervisor", "重整人": "Reorganiser", "清理人": "Liquidator", "接管人": "Receiver", "經理人": "Manager"}
ABROAD = re.compile(r"[A-Za-z]{3}|[‧·・•．]|.{6}")   # a foreign person's name written out by sound: "彼得‧邦菲爵士" is Sir Peter Bonfield
VACANT = re.compile(r"缺|解任|請辭|辭任|辭職|死亡|歿|補選|改選|撤銷|無$|^[\W\d]*$"); SAME = str.maketrans("台", "臺"); key = lambda n: re.sub(r"[\s\W]", "", n).translate(SAME).upper()
def roc(d): return f"{int(d[:3]) + 1911}-{d[3:5]}-{d[5:7]}" if re.fullmatch(r"\d{7}", d or "") and "01" <= d[3:5] <= "12" and "01" <= d[5:7] <= "31" else None
def taiwan(W):
    src, url = "tw-moea", "https://data.gov.tw/dataset/96731"; D = collections.defaultdict(list); name = {}; cap = {}; ban = collections.defaultdict(set)
    for r in csv.reader(open(fetch("https://data.gcis.nat.gov.tw/od/file?oid=7E5201D9-CAD2-494E-8920-5319D66F66A1", "dir.csv"), encoding="utf-8-sig", errors="replace", newline="")):
        r = [clean(x) for x in r]
        if len(r) < 6 or not re.fullmatch(r"\d{8}", r[0]): st["tw_left_out"] += 1; continue
        name[r[0]] = re.sub(r"[(（]無統編[)）]", "", r[1]).strip(); D[r[0]].append((r[2], r[3], r[4], int(r[5]) if r[5].isdigit() else 0))
    for i, n in name.items(): ban[key(n)].add(i)
    z = zipfile.ZipFile(fetch("https://eip.fia.gov.tw/data/BGMOPEN1.zip", "mof.zip")); R = csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))), encoding="utf-8-sig", errors="replace", newline="")); heads = []
    for r in R:
        if len(r) < 7 or not re.fullmatch(r"\d{8}", r[1]): continue
        if "公司" in r[6] and "分公司" not in r[6] or r[6] in ("合作社", "有限合夥"):
            cap[r[1]] = int(r[4]) if r[4].isdigit() else 0
            if r[1] not in name: ban[key(r[3])].add(r[1])
        elif "分公司" in r[6] and re.fullmatch(r"\d{8}", r[2]) and r[2] != r[1]: heads.append((r[2], r[1]))
    # companies whose shares are traded or publicly offered: ticker, exchange, website, auditor, shares in issue, and holders of a tenth or more
    LIST, BIG, CODE = {}, collections.defaultdict(list), {}
    for f, mk in (("https://openapi.twse.com.tw/v1/opendata/t187ap03_L", "Taiwan Stock Exchange"), ("https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O", "Taipei Exchange"), ("https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_R", "Taipei Exchange, emerging board"), ("https://openapi.twse.com.tw/v1/opendata/t187ap03_P", None)):
        for r in json.load(open(fetch(f, f.rsplit("/", 1)[-1] + ".json"), encoding="utf-8")):
            g = lambda *k: next((clean(r[x]) for x in k if r.get(x) and clean(r[x]) not in ("－", "-", "無")), None); i = g("營利事業統一編號", "UnifiedBusinessNo.")
            if not re.fullmatch(r"\d{8}", i or ""): continue
            n = re.sub(r"\D", "", g("已發行普通股數或TDR原股發行股數", "IssueShares") or ""); w = re.search(r"((?:[a-z0-9\-]+\.)+[a-z]{2,8})", (g("網址", "WebAddress") or "").lower()); aud = g("簽證會計師事務所", "AccountingFirm") or ""
            CODE[g("公司代號", "SecuritiesCompanyCode")] = i; LIST[i] = no({"tickers": [g("公司代號", "SecuritiesCompanyCode")] if mk else None, "exchanges": [mk] if mk else None, "website": re.sub(r"^www\.", "", w[1]) if w else None, "trading_name": g("英文簡稱", "Symbol"), "auditor": next((e for k, e in (("勤業", "Deloitte"), ("資誠", "PwC"), ("安侯", "KPMG"), ("安永", "EY")) if k in aud), aud or None), "_n": int(n) if n else None}); st["tw_listed"] += bool(mk)
    for f in ("https://openapi.twse.com.tw/v1/opendata/t187ap02_L", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap02_O"):
        for r in json.load(open(fetch(f, f.rsplit("/", 1)[-1] + ".json"), encoding="utf-8")):
            i = CODE.get(clean(r.get("公司代號") or r.get("SecuritiesCompanyCode"))); h = clean(r.get("大股東名稱"))
            if i and len(h) > 1: BIG[i].append(h)
    N = collections.Counter(a for a, _ in heads); sent = collections.Counter()
    for a, b in heads:   # a chain with thousands of shops: every shop knows its head office, the head office carries the count and the first hundred
        sent[a] += 1; put = both if sent[a] <= 100 else lambda W, l: W.put("links", l["to"], no(l))
        put(W, {"from": company_bid("TW-BAN", a), "to": company_bid("TW-BAN", b), "type": "branch_parent_of", "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "tw-mof", "seen": DAY, "url": "https://data.gov.tw/dataset/9400"}}); st["tw_branches"] += 1
    holder = {}
    def firm(n):   # the company a board member speaks for: the register's own number where one company alone has that name
        if n in holder: return holder[n]
        ids = ban.get(key(n)) or (); c, plain = home(n)
        if len(ids) == 1: b, how, cf = company_bid("TW-BAN", next(iter(ids))), "exact_name_in_register", 0.95
        elif GOV.search(n) and not BODY.search(n): b, how, cf = other(W, n, "TW", src, url, legal_form="Public body"), "name", 0.8
        else:
            c = c or ("TW" if not re.search(r"[A-Za-z]{4}", n) and not re.search("株式", n) else "JP" if "株式" in n else None); b, how, cf = other(W, plain, c, src, url, **({"name_local": n} if plain != n else {})), "name", 0.6
            st["tw_foreign_holders" if c != "TW" else "tw_holders_by_name"] += 1
        holder[n] = b, how, cf, c or "TW"; return holder[n]
    J = collections.defaultdict(list)
    for r in csv.reader(open(fetch("https://data.gcis.nat.gov.tw/od/file?oid=4F0BBF29-E4D6-4A8B-99F9-92A1642AA080", "mgr.csv"), encoding="utf-8-sig", errors="replace", newline="")):
        r = [clean(x) for x in r]
        if len(r) >= 4 and re.fullmatch(r"\d{8}", r[0]) and not VACANT.search(r[2]): name.setdefault(r[0], re.sub(r"[(（]無統編[)）]", "", r[1]).strip()); J[r[0]].append((r[2], roc(r[3])))
    for i, n in name.items():
        b = company_bid("TW-BAN", i); stock = "股份" in n; L = D.get(i, []); ev = {"src": src, "seen": DAY, "url": url}
        W.put("entities", b, {"bid": b, "kind": "company", "name": n, "ids": [f"TW-BAN:{i}"], "country": "TW", **({"capital": cap[i], "capital_currency": "TWD"} if cap.get(i) else {}), **({"branches": N[i]} if N.get(i) else {}), **{k: v for k, v in LIST.get(i, {}).items() if k[0] != "_"}, "ev": ev}); W.put("ids", b, {"id": f"TW-BAN:{i}", "bid": b, "method": "official_id"}); st["tw_companies"] += 1
        held = {}   # the shares belong to the company spoken for, once, however many people speak for it
        for role, p, corp, q in L:
            if not VACANT.search(p) or corp: held[corp or p] = max(held.get(corp or p, 0), q)
        issued = LIST.get(i, {}).get("_n"); whole = issued or cap.get(i, 0) / (10 if stock else 1); tot = sum(held.values()); ok = whole > 0 and 0 < tot <= whole * 1.005   # a share is NT$10 unless the company says otherwise: where the board would hold more than the whole company, no percentage is given
        st["tw_with_percentages"] += ok; st["tw_board_holds_all"] += ok and tot >= whole * .995; who = {}; roles = collections.defaultdict(list)
        for role, p, corp, q in L:
            if VACANT.search(p) or len(p) < 2: st["tw_empty_seats"] += 1; continue
            fb = firm(corp) if corp else None; org = not corp and BODY.search(p) and len(p) > 4
            if org: f = firm(p); x, m, cf = f[0], f[1], f[2]
            elif fb: x, m, cf = person_bid(f"TW-SPEAKS-FOR:{fb[0]}|{p}"), "name+company_represented", 0.85
            else: x, m, cf = person_bid(f"TW-PERSON-LOCAL:{i}|{p}"), "unresolved_local", 0.5
            if not org and x not in who: W.put("entities", x, {"bid": x, "kind": "person", "name": p, **({} if ABROAD.search(p) else {"country": "TW"}), "method": m})
            who[x] = (m, cf); roles[(x, corp)].append(ROLE.get(role, "Board member")); st["tw_seats"] += 1
        for (x, corp), rs in roles.items():
            both(W, {"from": x, "to": b, "type": "officer_of", "role": ", ".join(dict.fromkeys(rs)), "represents": corp or None, "represents_id": firm(corp)[0] if corp else None, "status": "active", "basis": "source_states", "conf": who[x][1], "method": who[x][0], "ev": ev}); st["tw_officers"] += 1
        for h, q in held.items():
            if not q: continue
            corp = any(c == h for _, _, c, _ in L); org = corp or BODY.search(h) and len(h) > 4
            if org: x, m, cf, _ = firm(h)
            else: x, m, cf = person_bid(f"TW-PERSON-LOCAL:{i}|{h}"), "unresolved_local", 0.5
            pc = min(100.0, round(100 * q / whole, 2)) if ok else None
            if x == b: st["tw_own_shares"] += 1; continue
            both(W, {"from": x, "to": b, "type": "controls" if pc and pc >= 25 else "holds_shares", "role": "Shareholder", "share_pct": pc if pc and pc >= 25 else None, "pct": pc if pc and pc < 25 else None, "shares" if stock else "capital_held": q, "share_from": ("worked out from the shares held and the shares in issue" if issued else "worked out from the shares held and the registered capital") if pc else None, "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev})
            st["tw_owners" if pc and pc >= 25 else "tw_shareholders"] += 1; st["tw_owned_by_company"] += bool(org)
        for h in BIG.get(i, ()):   # a holder of a tenth or more who has no seat on the board
            if h in held or any(key(h) == key(z) for z in held): continue
            org = BODY.search(h) and len(h) > 4 or GOV.search(h)
            if re.search(r"專戶|託管|受託", h): st["tw_nominee_accounts"] += 1; continue   # shares kept by a bank for somebody else name the bank, not the owner
            if org: x, m, cf, _ = firm(h)
            else: x, m, cf = person_bid(f"TW-PERSON-LOCAL:{i}|{h}"), "unresolved_local", 0.5; W.put("entities", x, {"bid": x, "kind": "person", "name": h, "country": "TW", "method": m})
            if x != b: both(W, {"from": x, "to": b, "type": "holds_shares", "role": "Shareholder of 10% or more", "share_band": "10-to-100", "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": {"src": "tw-twse", "seen": DAY, "url": "https://openapi.twse.com.tw/"}}); st["tw_big_holders"] += 1
        for p, d in J.get(i, ()):
            x = person_bid(f"TW-PERSON-LOCAL:{i}|{p}")
            if x not in who: W.put("entities", x, {"bid": x, "kind": "person", "name": p, "country": "TW", "method": "unresolved_local"}); who[x] = 1
            both(W, {"from": x, "to": b, "type": "officer_of", "role": "Manager", "from_date": d, "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {**ev, "url": "https://data.gov.tw/dataset/139887"}}); st["tw_managers"] += 1

# ---------------------------------------------------------------- Argentina
AR = "https://datos.jus.gob.ar/dataset/entidades-constituidas-en-la-inspeccion-general-de-justicia-igj"
FORMS = {"SOCIEDAD DE RESPONSABILIDAD LIMITADA": "Limited liability company (SRL)", "SOC. ANONIMA": "Public limited company (SA)", "SOCIEDAD ANONIMA UNIPERSONAL (SAU)": "Single-shareholder company (SAU)", "SOCIEDAD POR ACCIONES SIMPLIFICADA": "Simplified joint-stock company (SAS)", "SOCIEDAD EXTRANJERA": "Foreign company registered in Argentina", "SOCIEDAD EN COMANDITA POR ACCIONES": "Partnership limited by shares",
    "SOCIEDAD EN COMANDITA SIMPLE": "Limited partnership", "SOCIEDAD COLECTIVA": "General partnership", "ASOCIACION CIVIL": "Civil association", "FUNDACION": "Foundation", "UNION TRANSITORIA": "Joint venture", "CONTRATO DE FIDEICOMISO": "Trust", "CAMARA": "Trade chamber", "FEDERACION": "Federation", "CONFEDERACION": "Confederation", "SOCIEDAD DE GARANTIA RECIPROCA": "Mutual guarantee company",
    "ENTIDAD EXTRANJERA SIN FINES DE LUCRO": "Foreign non-profit body", "CONTRATO DE COLABORACION": "Cooperation agreement", "CONSORCIO DE COOPERACION": "Cooperation consortium", "SOCIEDAD DE CAPITAL E INDUSTRIA": "Capital and industry partnership", "SUCURSAL DEDICADA O ESPECIAL ART 170 L 27742 RIGI": "Special branch (RIGI)", "AGRUPACION DE COLABORACION": "Cooperation group"}
GONE = [(r"FUSION", "merged into another company"), (r"ESCISION", "split"), (r"JURISDIC|JURIS\.|DOMICILIO", "moved to another province's register"), (r"TRANSFORM", "changed legal form"), (r"SOC\.?\s?EXT|EXTRANJERA|118|123|124", "foreign company's registration cancelled"), (r"DUPLICIDAD", None), (r"CANCEL|DISOL|LIQUID", "cancelled")]
CORP = re.compile(r"(?:\b(?:S ?A|S ?R ?L|S ?A ?S|S ?A ?U|S ?C ?A|LTD|LTDA|LIMITED|INC|INCORPORATED|LLC|L ?L ?P|B ?V|N ?V|CORP|CORPORATION|GMBH|A ?G|S ?P ?A|S ?L|PLC|S ?A ?R ?L|HOLDINGS?|COMPANY|BANK)|^(?:SOCIEDAD|FIDEICOMISO|BANCO|FUNDACION|ASOCIACION|COOPERATIVA|MUNICIPALIDAD|MINISTERIO|COMPANIA)\b.*)$")
LOCAL = re.compile(r"(?:S ?R ?L|S ?A ?S|S ?A ?U|S ?C ?A)$"); day8 = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"(19|20)\d{6}", d or "") else None
def argentina(W):
    p = next((os.path.join(HELD, f) for f in sorted(os.listdir(HELD), reverse=True) if re.fullmatch(r"igj-entidades-\d{6}\.csv", f)), None)
    if not p:
        J = json.loads(open(fetch("https://datos.jus.gob.ar/api/3/action/package_show?id=entidades-constituidas-en-la-inspeccion-general-de-justicia-igj", "igj.json")).read())["result"]["resources"]
        u = next(r["url"] for r in J if re.fullmatch(r"IGJ - 20\d\d semestre [12]", r["name"].strip()) and r["url"].endswith(".zip")); z = zipfile.ZipFile(fetch(u, "igj.zip")); m = max(re.findall(r"igj-entidades-(\d{6})\.csv", " ".join(z.namelist())))
        for k in ("entidades", "autoridades", "domicilios", "balances", "asambleas"): z.extract(next(n for n in z.namelist() if n.endswith(f"igj-{k}-{m}.csv")), HELD)
        p = os.path.join(HELD, f"igj-entidades-{m}.csv")
    month = re.search(r"(\d{6})\.csv$", p)[1]; as_of = f"{month[:4]}-{month[4:]}"; rows = lambda k: csv.DictReader(open(os.path.join(HELD, f"igj-{k}-{month}.csv"), encoding="utf-8-sig", errors="replace", newline="")); ev = {"src": "ar-igj", "seen": DAY, "url": AR}
    acc, met, addr = {}, {}, {}
    for r in rows("balances"):
        d = day8(r["fecha_balance"])
        if d and d <= DAY and d > acc.get(r["numero_correlativo"], ("",))[0]: acc[r["numero_correlativo"]] = (d, r["capital_informado"])
    for r in rows("asambleas"):
        d = day8(r["fecha_realizacion"])
        if d and d <= DAY and d > met.get(r["numero_correlativo"], ""): met[r["numero_correlativo"]] = d
    for r in rows("domicilios"):
        if r["descripcion_tipo_domicilio"] == "LEGAL": addr[r["numero_correlativo"]] = clean(r["localidad"])
    P = collections.defaultdict(list)
    for r in rows("autoridades"):
        if clean(r["apellido_nombre"]): P[r["numero_correlativo"]].append((clean(r["apellido_nombre"]), r["tipo_administrador"], r["tipo_documento"], re.sub(r"\D", "", r["numero_documento"] or "").lstrip("0")))
    # one person across companies: the same identity number AND at least two shared name words. The ID written comes from the first company and name seen, not from the number
    same = collections.defaultdict(list)
    for i in sorted(P, key=int):
        for n, _, t, q in P[i]:
            w = frozenset(x for x in norm(n) if len(x) > 1)
            if 6 <= len(q) <= 9 and len(set(q)) > 2 and len(w) > 1:
                L = same[(t, q)]
                if not any(len(w & a) > 1 for a, _ in L): L.append((w, person_bid(f"AR-IGJ-PERSON:{i}|{' '.join(sorted(w))}")))
    put, done, names = set(), set(), {}
    for r in rows("entidades"):
        i, n, f, q = r["numero_correlativo"], clean(r["razon_social"]), clean(r["descripcion_tipo_societario"]), re.sub(r"\D", "", r["cuit"] or "")
        if i in done or not n: continue
        done.add(i)
        if f not in FORMS: st["ar_not_a_registered_company"] += 1; continue
        gone = r["dada_de_baja"] == "S"; why = next((w for x, w in GONE if re.search(x, r["detalle_baja"] or "")), "cancelled") if gone else None
        if gone and why is None: continue
        a, m = acc.get(i), met.get(i); q = q if len(q) == 11 else None
        if not q and not P.get(i) and max((a or ("",))[0], m or "") < "2000": st["ar_old_name_only"] += 1; continue   # a name from decades ago with no tax number, no officer and no accounts says nothing
        b = company_bid("AR-CUIT", q) if q else company_bid("AR-IGJ", i); ids = ([f"AR-CUIT:{q}"] if q else []) + [f"AR-IGJ:{i}"]; seen = q and b in put; put.add(b)
        W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "ids": ids, "country": "AR", "region": "Buenos Aires City", "city": (addr.get(i) or "").title() or None, "legal_form": FORMS[f], "status": f"inactive: {why}" if gone else None, "last_accounts": a and a[0], "last_meeting": m, "ev": ev})); st["ar_companies"] += not seen; st["ar_with_tax_number"] += bool(q)
        for x in ids: W.put("ids", b, {"id": x, "bid": b, "method": "official_id"})
        L = {}
        for nm, t, dt, dn in P.get(i, ()):
            up = " ".join(norm(nm)); w = frozenset(x for x in up.split() if len(x) > 1)
            if not up or len(up) < 5: st["ar_no_name"] += 1; continue
            if CORP.search(up):
                x = names.get((nm.upper(), t)) or other(W, nm, "AR" if LOCAL.search(up) else None, "ar-igj", AR); names[(nm.upper(), t)] = x; m_, cf, kind = "name", 0.6, "company"
            else:
                hit = next((y for a_, y in same.get((dt, dn), ()) if len(w & a_) > 1), None); x = hit or person_bid(f"AR-PERSON-LOCAL:{i}|{' '.join(sorted(w)) or up}"); m_, cf, kind = ("official_person_number", 0.95, "person") if hit else ("unresolved_local", 0.5, "person")
                if x not in put:
                    put.add(x); s = [y.strip() for y in nm.split(",")]; W.put("entities", x, no({"bid": x, "kind": "person", "name": nm.replace(",", " ").replace("  ", " ").title(), "country": "AR" if dt in ("1", "2", "3") else None, "method": m_})); st["ar_people"] += 1
            L.setdefault((x, t), (m_, cf))
        crowd = sum(t == "S" for _, t in L) > 10   # the register keeps everybody who was ever entered as a partner, without dates: a long list is a history, not today's owners
        for (x, t), (m_, cf) in L.items():
            if x == b: continue
            both(W, {"from": x, "to": b, "type": "controls" if t == "S" and not crowd else "officer_of", "role": "Entered as a partner in the register, now or in the past" if t == "S" and crowd else {"S": "Partner", "R": "Legal representative"}.get(t, "Director or officer"), "status": "ended" if gone else "active", "as_of": as_of, "basis": "source_states", "conf": cf, "method": m_, "ev": ev}); st["ar_partners_of_long_lists" if t == "S" and crowd else "ar_partners" if t == "S" else "ar_officers"] += 1
# ---------------------------------------------------------------- Brazil, listed companies
LAND = {"Brasil": "BR", "Estados Unidos": "US", "Itália": "IT", "Bahamas": "BS", "Luxemburgo": "LU", "Holanda": "NL", "Países Baixos": "NL", "Espanha": "ES", "Canadá": "CA", "México": "MX", "China": "CN", "Ilhas Virgens (Britânicas)": "VG", "Suíça": "CH", "Grã-Bretanha (Reino Unido, UK)": "GB", "Reino Unido": "GB", "Escócia": "GB", "Inglaterra": "GB", "Colômbia": "CO", "Ilhas Cayman": "KY", "Cayman": "KY", "Cingapura": "SG", "França": "FR",
    "Barbados": "BB", "Japão": "JP", "Argentina": "AR", "Bermudas": "BM", "Emirados Árabes Unidos": "AE", "Portugal": "PT", "Alemanha": "DE", "Áustria": "AT", "Bélgica": "BE", "Chile": "CL", "Uruguai": "UY", "Paraguai": "PY", "Peru": "PE", "Panamá": "PA", "Hong Kong": "HK", "Irlanda": "IE", "Israel": "IL", "Índia": "IN", "Austrália": "AU", "Coreia do Sul": "KR", "Coréia do Sul": "KR", "Suécia": "SE", "Noruega": "NO", "Dinamarca": "DK", "Finlândia": "FI", "Ilhas Virgens (Americanas)": "VI", "Curaçao": "CW", "Malta": "MT", "Chipre": "CY", "Guernsey": "GG", "Jersey": "JE", "Liechtenstein": "LI", "Mônaco": "MC", "Arábia Saudita": "SA", "Catar": "QA", "Kuwait": "KW", "África do Sul": "ZA", "Maurício": "MU", "Taiwan": "TW", "Tailândia": "TH", "Venezuela": "VE", "Equador": "EC", "Bolívia": "BO"}
SEAT = [(r"Diretor Presidente", "Chief executive"), (r"Rela[cç][oõ]es com Investidores|Rel\. Invest", "Investor relations director"), (r"Diretor Financeiro", "Finance director"), (r"Diretor Vice", "Vice president"), (r"Presidente do (?:Conselho|C\.A)", "Chair of the board"), (r"Vice Pres", "Vice chair of the board"), (r"C\.F\.", "Member of the audit council"), (r"Independente", "Independent board member"), (r"Conselh", "Board member"), (r"Diretor", "Director")]
REL = [(k, e) for k, e in ((r"(?i)comum|mesm[oa]s?\b|\bgrupo|\bligad|controlad\w*\s+(?:indiretamente\s+)?p(?:or|el[oa]s?)\s+(?:acionist|control|holding|integrant|sr)|subsidi\w+\s+d[oa]\s+(?:acionist|control)|controlad\w+\s+(?:indireta\s+)?d[oa]\s+(?:acionist|control)", "company of the same group"), (r"(?i)administra(?:dor|..o)|pessoal.chave|diretor|conselh|parente|fam.lia|c.njuge", "a director, or a person or company close to one"),
    (r"(?i)^(?:empresa|sociedade|entidade)?s?\s*(?:controlada|subsidi)|companhia . controladora|\bSPE\b|prop.sito espec", "its subsidiary"), (r"(?i)^(?:a\s+)?(?:acionista|controlador|s.cio)|. acionista", "its shareholder"), (r"(?i)coligad|joint|participa..o|empreendimento", "a company it part-owns"))]
def listed_brazil(W):
    y = int(DAY[:4]); base = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/"; url = "https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre"; done = set(); ent = {}; dig = lambda v: re.sub(r"\D", "", v or ""); num = lambda v: float(v) if re.fullmatch(r"\d+(\.\d+)?", v or "") else None
    ev = {"src": "br-cvm", "seen": DAY, "url": url}
    def firm(name, doc, land, scheme_name=False):
        d = dig(doc); c = LAND.get(clean(land)) or ("BR" if len(d) == 14 and len(set(d)) > 1 and not clean(land) else None)   # a number of fourteen noughts stands for a company abroad
        if len(d) == 14 and len(set(d)) > 1:
            b = company_bid("BR-CNPJ", d[:8])
            if b not in ent: ent[b] = 1; W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": c, "ids": [f"BR-CNPJ:{d[:8]}"], "ev": ev}))
            return b, "official_id", 1.0, c, True
        b = foreign.bid(c, None, name)[0]
        if b not in ent: ent[b] = 1; W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": c, "identity": "unresolved", "ev": ev}))
        return b, "name", 0.7, c, False
    def human(name, doc, born=None):
        d = dig(doc); w = " ".join(norm(name)); m = "***" + d[3:9] + "**" if len(d) == 11 and len(set(d)) > 1 else ""   # written the way the tax register writes it, so a listed company's director is the same person there
        b = person_bid(f"BR-PERSON:{w}|{m}") if m else person_bid(f"BR-PERSON-LOCAL:cvm|{w}"); k = (m, w[:4])
        if m and "?" in name and k in known_: return known_[k]   # one filing lost its accents ("ALT?RIO"): the clean spelling of the same person stands
        if m and "?" not in name: known_.setdefault(k, (b, "name+masked_id", 0.9))
        if b not in ent or born and not ent[b]: ent[b] = born or ""; W.put("entities", b, no({"bid": b, "kind": "person", "name": name.title() if name.isupper() else name, "country": "BR" if m else None, "birth": born, "method": "name+masked_id" if m else "unresolved_local"}))
        return b, "name+masked_id" if m else "unresolved_local", 0.9 if m else 0.5
    for year in (y, y - 1):   # this year's form; last year's for a company that has not filed again
        z = zipfile.ZipFile(fetch(f"{base}fre_cia_aberta_{year}.zip", f"fre_cia_aberta_{year}.zip")); R = lambda k: csv.DictReader(io.TextIOWrapper(z.open(f"fre_cia_aberta_{k}_{year}.csv"), encoding="cp1252", errors="replace", newline=""), delimiter=";"); now = set()
        for r in R("posicao_acionaria"):
            q = dig(r["CNPJ_Companhia"])[:8]
            if q in done or not q: continue
            if q not in now: now.add(q); b = company_bid("BR-CNPJ", q); W.put("entities", b, {"bid": b, "kind": "company", "name": clean(r["Nome_Companhia"]), "ids": [f"BR-CNPJ:{q}"], "country": "BR", "ev": ev}); W.put("ids", b, {"id": f"BR-CNPJ:{q}", "bid": b, "method": "official_id"}); st["br_listed"] += 1
            n = clean(r["Acionista"]); pct, votes = num(r["Percentual_Total_Acoes_Circulacao"]), num(r["Percentual_Acao_Ordinaria_Circulacao"])
            if not r["Tipo_Pessoa_Acionista"] or not n or n in ("Outros", "Ações Tesouraria") or not (pct or votes): continue
            up = clean(r["Acionista_Relacionado"]); to = firm(up, r["CPF_CNPJ_Acionista_Relacionado"], LANDOF.get((year, r["ID_Documento"], r["ID_Acionista_Relacionado"]), ""))[0] if up else company_bid("BR-CNPJ", q)
            if r["Tipo_Pessoa_Acionista"] == "PF": x, m, cf = human(n, r["CPF_CNPJ_Acionista"])
            else: x, m, cf, _, _ = firm(n, r["CPF_CNPJ_Acionista"], r["Nacionalidade"])
            pct = min(100, round(pct or 0, 3)); votes = min(100, round(votes or 0, 3)); big = max(pct, votes) >= 25 or r["Acionista_Controlador"] == "S"
            if x == to or (x, to) in seen_: continue
            seen_.add((x, to)); both(W, {"from": x, "to": to, "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": pct if big else None, "pct": None if big else pct, "votes_band": f"{votes:g}%" if votes and abs(votes - pct) > .01 else None, "status": "active", "as_of": r["Data_Composicao_Capital_Social"] or None, "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["br_owners" if big else "br_shareholders"] += 1; st["br_foreign_owner"] += r["Nacionalidade"] not in ("", "Brasil")
        for r in R("participacao_sociedade"):
            q = dig(r["CNPJ_Companhia"])[:8]; p, n = num(r["Participacao_Emissor"]), clean(r["Razao_Social"])
            if q in done or not n or not p: continue
            x, m, cf, _, known = firm(n, r["CNPJ"], r["Pais_Sede"]); a = company_bid("BR-CNPJ", q); p = min(100, round(p, 3))
            if x == a or (a, x) in seen_: continue
            seen_.add((a, x)); both(W, {"from": a, "to": x, "type": "controls" if p >= 25 else "holds_shares", "role": "Shareholder", "share_pct": p if p >= 25 else None, "pct": p if p < 25 else None, "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["br_companies_held"] += 1
        S = collections.defaultdict(list)
        for r in R("administrador_membro_conselho_fiscal"):
            q = dig(r["CNPJ_Companhia"])[:8]; n = clean(r["Nome"])
            if q in done or len(n) < 5: continue
            b0 = r["Data_Nascimento"][:7] if re.match(r"19\d\d-\d\d|20[01]\d-\d\d", r["Data_Nascimento"] or "") else None; x, m, cf = human(n, r["CPF"], b0); S[(x, q)].append((next((e for k, e in SEAT if re.search(k, r["Cargo_Eletivo_Ocupado"])), "Officer"), r["Data_Inicio_Primeiro_Mandato"][:10] or None, m, cf))
        for (x, q), L in S.items():
            both(W, {"from": x, "to": company_bid("BR-CNPJ", q), "type": "officer_of", "role": ", ".join(dict.fromkeys(t[0] for t in L)), "from_date": min((t[1] for t in L if t[1]), default=None), "status": "active", "basis": "source_states", "conf": L[0][3], "method": L[0][2], "ev": ev}); st["br_board_seats"] += 1
        D = collections.defaultdict(list)
        for r in R("transacao_parte_relacionada"):
            q = dig(r["CNPJ_Companhia"])[:8]; n = clean(r["Parte_Relacionada"])
            if q in done or len(n) < 4: continue
            D[(q, n.upper())].append((num(r["Montante_Envolvido"]) or 0, r["Data_Transacao"][:10], n, r["Documento_Parte_Relacionada"], r["Tipo_Pessoa"], next((e for k, e in REL if re.search(k, r["Relacao_Emissor"] or "")), "a related party"), "lender" if re.search("(?i)credor", r["Posicao_Contratual_Emissor"] or "") else "borrower or payer" if re.search("(?i)devedor", r["Posicao_Contratual_Emissor"] or "") else None))
        for (q, _), L in D.items():
            v, d, n, doc, t, rel, side = max(L, key=lambda x: x[1]); person = t == "PF" or len(dig(doc)) == 11
            x = human(n, doc)[0] if person else firm(n, doc, "")[0]; a = company_bid("BR-CNPJ", q)
            if x == a: continue
            both(W, {"from": a, "to": x, "type": "related_party_deal", "relation": rel, "side": side, "deals": len(L), "value": round(sum(y[0] for y in L)) or None, "largest": round(max(y[0] for y in L)) or None, "currency": "BRL", "from_date": min((y[1] for y in L if y[1]), default=None), "to_date": max((y[1] for y in L if y[1]), default=None), "status": "reported", "basis": "source_states", "conf": 0.9 if dig(doc) else 0.6, "ev": ev}); st["br_related_deals"] += len(L); st["br_related_pairs"] += 1
        done |= now
known_ = {}; LANDOF, seen_ = {}, set()   # home country of each holder in the form, so that a holder further up is recognised by the same country
def lands():
    y = int(DAY[:4])
    for year in (y, y - 1):
        z = zipfile.ZipFile(fetch(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_{year}.zip", f"fre_cia_aberta_{year}.zip"))
        for r in csv.DictReader(io.TextIOWrapper(z.open(f"fre_cia_aberta_posicao_acionaria_{year}.csv"), encoding="cp1252", errors="replace", newline=""), delimiter=";"): LANDOF[(year, r["ID_Documento"], r["ID_Acionista"])] = r["Nacionalidade"]
# ---------------------------------------------------------------- South Korea
KSTATE = {"정상영업": "active", "영업재개": "active", "휴업처리": "suspended trading", "폐업처리": "closed", "직권말소": "struck off by the authority", "직권취소": "registration cancelled by the authority", "타시군구전입": "active"}
MALL = re.compile(r"(?:^|\.)(?:naver|coupang|11st|gmarket|auction|interpark|kakao|daum|instagram|facebook|youtube|tistory|cafe24|smartstore|google|apple|wemakeprice|tmon|ssg|lotteon|imweb|modoo|shopee|amazon|qoo10|ebay|blogspot|wordpress|wixsite|github|notion|linktr)\.[a-z.]+$")
def shop(w):   # the company's own web address, not its stall on a marketplace
    for m in re.finditer(r"(?:https?://)?((?:[a-z0-9\-]+\.)+[a-z]{2,12})(?=[/\s:,;?]|$)", (w or "").lower()):
        d = re.sub(r"^www\.", "", m[1])
        if not MALL.search("." + d) and not re.fullmatch(r"[\d.]+", d): return d
def korea(W):
    src, url = "kr-ftc", "https://www.data.go.kr/data/15083251/fileData.do"; ev = {"src": src, "seen": DAY, "url": url}
    for line in gzip.decompress(store.get("src/reg/kr-sellers.jl.gz")).decode().split("\n"):
        if not line: continue
        r = json.loads(line); i, n = r["i"], clean(r.get("n")).replace("^", ","); mid = i[3:5]
        if not n: st["kr_without_a_name"] += 1; continue
        if not ("81" <= mid <= "88"): st["kr_not_a_corporation"] += 1; continue   # the two middle figures say what kind of taxpayer it is
        good = r.get("s") in KSTATE; b = company_bid("KR-BRN", i); w = next((x for x in (shop(y) for y in [r.get("w")] + (r.get("ws") or [])) if x), None) if good else None; d = r.get("d") or ""
        W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "ids": [f"KR-BRN:{i}"], "country": "KR", "legal_form": "Branch of a company" if mid == "85" else "Non-profit corporation" if mid == "82" else "Public body" if mid == "83" else "Branch of a foreign company" if mid == "84" else "Company", "status": KSTATE.get(r.get("s")), "address": clean(r.get("a", "").replace("^", ", ")) or None, "website": w, "sells": (r.get("g") or None) if good else None, "seller_since": f"{d[:4]}-{d[4:6]}-{d[6:]}" if re.fullmatch(r"(19|20)\d{6}", d) else None, "ev": ev}))
        W.put("ids", b, {"id": f"KR-BRN:{i}", "bid": b, "method": "official_id"}); st["kr_companies"] += 1; st["kr_with_own_website"] += bool(w); st["kr_trading"] += KSTATE.get(r.get("s")) == "active"
        for p in re.split(r"[,^/;·]| 외 ?\d*", r.get("p") or ""):
            p = clean(re.sub(r"[(（].*?[)）]|외 ?\d+ ?[인명]", "", p))
            if not re.fullmatch(r"[가-힣]{2,5}|[A-Za-z][A-Za-z .\-']{4,50}", p): st["kr_name_left_out"] += bool(p); continue
            x = person_bid(f"KR-PERSON-LOCAL:{i}|{p}"); W.put("entities", x, no({"bid": x, "kind": "person", "name": p.title() if p.isupper() else p, "country": "KR" if re.match("[가-힣]", p) else None, "method": "unresolved_local"}))
            both(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative director", "status": "active" if KSTATE.get(r.get("s")) == "active" else "ended", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev}); st["kr_representatives"] += 1
# ---------------------------------------------------------------- Chile
CLF = {211: "Limited liability company (Ltda)", 212: "Single-owner limited company (EIRL)", 213: "Privately held joint-stock company (SA)", 214: "Publicly held joint-stock company (SA)", 215: "General partnership", 216: "Partnership limited by shares", 217: "Mining company", 218: "Bank", 219: "Pension fund manager", 220: "Insurance company", 221: "Investment platform company", 222: "Sports joint-stock company", 223: "Joint-stock company (SpA)", 224: "Limited partnership", 225: "Public investment fund", 226: "Private investment fund", 227: "Mutual guarantee company", 228: "General partnership", 229: "Mutual fund", 230: "Special joint-stock company",
    411: "Foreign company without residence in Chile", 413: "Regional office of a foreign company", 414: "Foreign company registered as an investor in Chile", 415: "Permanent establishment of a foreign company", 416: "Branch of a foreign company", 417: "Foreign digital platform", 511: "Government body", 512: "Government body", 513: "Government body", 514: "Government body", 515: "Government body", 516: "State university or college", 517: "Government body", 611: "Municipality", 612: "Municipal school", 613: "Municipal body", 711: "International organisation", 712: "Embassy", 811: "Residents' or community association", 812: "Sports club", 813: "Foundation", 814: "Corporation (non-profit)", 815: "Trade association", 816: "Trade union", 817: "Cooperative", 818: "Non-profit organisation", 819: "Education corporation", 820: "Education body"}
BAND = {2: "under $8,000", 3: "$8,000 to $25,000", 4: "$25,000 to $100,000", 5: "$100,000 to $200,000", 6: "$200,000 to $400,000", 7: "$400,000 to $1 million", 8: "$1 million to $2 million", 9: "$2 million to $4 million", 10: "$4 million to $8 million", 11: "$8 million to $25 million", 12: "$25 million to $40 million", 13: "over $40 million"}   # the tax office's sales bands are set in UF, a unit worth about 42 US dollars
def chile(W):
    src, url, B = "cl-sii", "https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html", "https://www.sii.cl/estadisticas/nominas/"; ev = {"src": src, "seen": DAY, "url": url}; now = {}; y = int(DAY[:4]) - 1
    z = zipfile.ZipFile(fetch(f"{B}PUB_EMPRESAS_PJ_{y}.zip", f"PUB_EMPRESAS_PJ_{y}.zip")); n = z.namelist()[0]
    for r in csv.reader(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(r) < 20 or not r[1].isdigit(): continue
        now[r[1]] = (int(r[4] or 0), int(r[5] or 0) if (r[5] or "0").isdigit() else 0, r[6], bool(r[13] and r[13] != "0"), r[16].capitalize(), r[19].title())
    z = zipfile.ZipFile(fetch(B + "PUB_NOMBRES_PJ.zip", "PUB_NOMBRES_PJ.zip")); dmy = lambda d: f"{d[6:]}-{d[3:5]}-{d[:2]}" if re.fullmatch(r"\d\d-\d\d-\d{4}", d or "") else None
    for r in csv.reader(io.TextIOWrapper(z.open("PUB_NOMBRES_PJ.txt"), encoding="utf-8", errors="replace", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(r) < 6 or not r[0].isdigit() or not r[2].isdigit() or len(clean(r[3])) < 2: st["cl_left_out"] += 1; continue
        k = int(r[2])
        if k not in CLF or re.match(r"PRUEBA PJ", r[3]): st["cl_not_a_legal_entity"] += 1; continue   # estates of the dead, shared buildings and partnerships in fact carry people's names
        i = f"{r[0]}-{r[1]}"; b = company_bid("CL-RUT", i); t = now.get(r[0]); end = dmy(r[5])
        size = no({"year": y, "sales": BAND.get(t[0]), "workers": t[1] or None, "equity": "negative" if t[3] else None}) if t else None
        W.put("entities", b, no({"bid": b, "kind": "company", "name": clean(r[3]), "ids": [f"CL-RUT:{i}"], "country": "CL", "legal_form": CLF[k], "status": "active" if t and not end else "ceased trading" if end else "registered, no activity reported last year", "trading_since": dmy(r[4]) or (t[2] if t else None), "ended": end, "activity": t[4] if t else None, "city": t[5] if t else None, "size": size if size and len(size) > 1 else None, "ev": ev}))
        W.put("ids", b, {"id": f"CL-RUT:{i}", "bid": b, "method": "official_id"}); st["cl_companies"] += 1; st["cl_trading"] += bool(t); st["cl_with_sales_band"] += bool(size and size.get("sales")); st["cl_with_workers"] += bool(size and size.get("workers")); st["cl_negative_equity"] += bool(size and size.get("equity")); st["cl_foreign"] += 411 <= k <= 417
# ---------------------------------------------------------------- Kazakhstan
CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяәғқңөұүһі", "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya a gh q ng o u u h i".replace("_", "").split(" ")))
def latin(t): return "".join((lambda v: v.upper() if ch.isupper() and (len(v) < 2 or n.isupper() or not n.isalpha()) else v.capitalize() if ch.isupper() else v)(CYR[ch.lower()]) if ch.lower() in CYR else ch for ch, n in zip(t, t[1:] + " "))
KZF = [(r"филиал|представительство", "Branch", "Branch of"), (r"товарищество с ограниченной ответственностью|тоо\b|жауапкершілігі шектеулі серіктестігі", "Limited liability partnership (TOO)", "LLP"), (r"товарищество с дополнительной", "Partnership with additional liability", "ALP"), (r"акционерное общество|ао\b", "Joint-stock company (AO)", "JSC"), (r"коммандитное товарищество", "Limited partnership", "LP"), (r"полное товарищество", "General partnership", "GP"),
    (r"(?:коммунальное |республиканское )?государственное (?:коммунальное |казенное )*(?:казенное )?предприятие|(?:коммунальное|республиканское) .{0,40}предприятие", "State enterprise", "State Enterprise"), (r"(?:коммунальное |республиканское )?государственное учреждение|коммунальное .{0,30}учреждение", "State institution", "State Institution"), (r".{0,40}кооператив", "Cooperative", "Cooperative"), (r"(?:республиканское |местное |областное )?общественное объединение", "Public association", "Public Association"), (r".{0,40}религиозное объединение", "Religious association", "Religious Association"),
    (r"(?:корпоративный |частный |общественный |благотворительный )?.{0,20}фонд", "Foundation", "Foundation"), (r"(?:частное |негосударственное )?.{0,30}учреждение", "Private institution", "Institution"), (r"объединение юридических лиц|ассоциация", "Association", "Association"), (r"(?:крестьянское|фермерское)", "Farm", "Farm"), (r"коллегия адвокатов|адвокатская", "Law office", "Law Office"), (r"объединение", "Association", "Association"), (r"профсоюз|профессиональный союз", "Trade union", "Trade Union")]
def kazakhstan(W):
    src, url = "kz-moj", "https://data.egov.kz/datasets/view?index=gbd_ul"; ev = {"src": src, "seen": DAY, "url": url}; done = set()
    for k in range(230):
        f = os.path.join(HELD, f"{k:03d}.jl.gz"); d = open(f, "rb").read() if os.path.exists(f) else store.get(f"src/reg/kz/{k:03d}.jl.gz")
        if not d: st["kz_blocks_missing"] += k < 202; continue
        for line in gzip.decompress(d).decode().split("\n"):
            if not line: continue
            r = json.loads(line); i, full = r.get("b") or "", clean(r.get("n") or r.get("k"))
            if not re.fullmatch(r"\d{12}", i) or i in done or len(full) < 3: st["kz_left_out"] += 1; continue
            done.add(i); b = company_bid("KZ-BIN", i); form, short = next(((e, a) for x, e, a in KZF if re.match(x, full, re.I)), (None, None)); q = re.search(r"[\"«<“](.+)[\"»>”]", full); core_ = clean(re.sub(r"[\"«»<>“”]", "", q[1])) if q and form != "Branch" else None
            tail = clean(full[q.end():]) if q else ""; nm = f"{latin(core_)} {short}" if core_ and short and not tail else latin(re.sub(r"[\"«»]", "", full))
            W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "name_local": full, "name_kk": r.get("k") if r.get("k") != full else None, "trading_name": f"TOO {latin(core_)}" if core_ and short == "LLP" else f"AO {latin(core_)}" if core_ and short == "JSC" else None, "ids": [f"KZ-BIN:{i}"], "country": "KZ", "legal_form": form, "status": {"Зарегистрирован": "active", "Ликвидирован": "liquidated", "Прекращена деятельность": "ended"}.get(r.get("s"), latin(r.get("s") or "") or None), "founded": r.get("d") if re.match(r"(19|20)\d\d-", r.get("d") or "") else None, "address": clean(r.get("a")) or None, "activity": clean(r.get("o")).capitalize() or None, "ev": ev}))
            W.put("ids", b, {"id": f"KZ-BIN:{i}", "bid": b, "method": "official_id"}); st["kz_companies"] += 1; p = clean(r.get("p")); w = p.split()
            if 2 <= len(w) <= 5 and all(re.fullmatch(r"[^\W\d_][\w'\-]*\.?", x) for x in w) and not CORPKZ.search(p):
                x = person_bid(f"KZ-PERSON-LOCAL:{i}|{p.upper()}"); W.put("entities", x, no({"bid": x, "kind": "person", "name": latin(p.title()), "name_local": p, "country": "KZ", "method": "unresolved_local"})); both(W, {"from": x, "to": b, "type": "officer_of", "role": "Director", "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev}); st["kz_directors"] += 1
            elif p: st["kz_director_left_out"] += 1
CORPKZ = re.compile(r"(?i)\b(тоо|ао|зао|оао|товарищество|компания|нет|отсутств|ликвид|неизвест|временн|управля|конкурсн)")
def main():
    if WHAT == "cvm": lands()
    W = Writer({"tw": "reg4-v1", "ar": "reg5-v1", "cvm": "reg7-v1", "kr": "reg6-v1", "cl": "reg8-v1", "kz": "reg9-v1"}[WHAT], ["entities", "ids", "links"]); {"tw": taiwan, "ar": argentina, "cvm": listed_brazil, "kr": korea, "cl": chile, "kz": kazakhstan}[WHAT](W); print(WHAT, dict(st), flush=True); W.close(dict(st))
main()
