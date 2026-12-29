"""cnlisted-v1: who runs, owns and controls China's listed companies and the companies of their groups, as the companies themselves state it in official filings on the disclosure site the regulator names (cninfo.com.cn).
Two kinds of filing: the yearly report (directors and officers, ten largest holders, final controller, every company of the group with the share held) and the guarantee notice (a subsidiary's credit code, legal representative, start date, capital, town and holders).
A company is filed under its 18-character credit code wherever one filing gives it, else under its full Chinese name, which the state registers only once. Funds and nominee accounts among the ten largest holders are left out: they say nothing on who is behind. Prints counts only.
Usage: build_cnlisted.py [test]"""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign, cnname
from pypinyin import lazy_pinyin
st = collections.Counter(); P = "src/names/cnlisted/"; HAN = re.compile(r"[\u4e00-\u9fff]")
def lines(prefix):
    for k, _ in sorted(store.ls(prefix)):
        if k.endswith(".jl.gz"):
            for l in gzip.decompress(store.get(k)).decode().split("\n"):
                if l: yield json.loads(l)
def nm(n): n = re.sub(r"\s+", " ", (n or "").replace("(", "（").replace(")", "）") if HAN.search(n or "") else n or "").strip(" .，,；;、"); return re.sub(r"\s", "", n) if HAN.search(n) and not re.search(r"[A-Za-z]{3}", n) else n
AR = {x["c"]: x for x in lines(P + "ar25facts/")}; GU = list(lines(P + "facts/")); BD = list(lines(P + "bdfacts/")); print("bond reports", len(BD), end=" | "); print("yearly reports", len(AR), "guarantee notices", len(GU), flush=True)
if not TEST and (len(AR) < 4000 or len(GU) < 3000): raise SystemExit("the filings are not all there: nothing written")
# one name, one credit code: a name given two codes is left without one
C = collections.defaultdict(collections.Counter); F = {}
for g in sorted(GU, key=lambda x: x["d"]):
    for r in g["r"]:
        n = nm(r["name"])
        if r.get("code"): C[n][r["code"]] += 1
        o = F.setdefault(n, {}); o.update({k: r[k] for k in ("head", "date", "town", "cap", "ccy") if r.get(k)}); o["g"] = g["c"]; o["u"], o["d"] = g["u"], g["d"]
CODE = {n: v.most_common(1)[0][0] for n, v in C.items() if len(v) == 1 or v.most_common(2)[0][1] >= 3 * v.most_common(2)[1][1]}; back = collections.Counter(CODE.values()); CODE = {n: c for n, c in CODE.items() if back[c] == 1}
st["names with a credit code"] = len(CODE)
# the global identifier's record of a Chinese company carries its Chinese name and its credit code: a second way from a name to its code
G = collections.defaultdict(set); EN = {}
for i in range(NS if not TEST else 40):
    d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"src":"gleif"' not in l or '"country":"CN' not in l: continue
        e = json.loads(l); v = next((x.partition(":")[2].upper() for x in e.get("ids") or [] if re.fullmatch(r"9[1-3][0-9A-Z]{16}", x.partition(":")[2].upper())), None)
        for w in (e.get("name"), e.get("name_local")):
            if v and w and HAN.search(w): G[nm(w)].add(v)
        w = next((x for x in (e.get("name_en"), e.get("name")) if x and not HAN.search(x)), None)
        if v and w: EN[v] = w
have_ = set(CODE.values())
for n, v in G.items():
    if len(v) == 1 and n not in CODE and next(iter(v)) not in have_: CODE[n] = next(iter(v)); st["codes from the global identifier"] += 1
print(dict(st), "English names", len(EN), flush=True)
LAND = {"香港": "HK", "澳门": "MO", "台湾": "TW", "新加坡": "SG", "美国": "US", "德国": "DE", "日本": "JP", "越南": "VN", "泰国": "TH", "印度尼西亚": "ID", "印尼": "ID", "印度": "IN", "马来西亚": "MY", "墨西哥": "MX", "英国": "GB", "法国": "FR", "韩国": "KR", "荷兰": "NL", "意大利": "IT", "西班牙": "ES", "波兰": "PL", "匈牙利": "HU", "捷克": "CZ", "罗马尼亚": "RO", "俄罗斯": "RU", "巴西": "BR", "加拿大": "CA",
        "澳大利亚": "AU", "澳洲": "AU", "新西兰": "NZ", "土耳其": "TR", "阿联酋": "AE", "迪拜": "AE", "沙特": "SA", "埃及": "EG", "南非": "ZA", "肯尼亚": "KE", "尼日利亚": "NG", "坦桑尼亚": "TZ", "柬埔寨": "KH", "缅甸": "MM", "老挝": "LA", "菲律宾": "PH", "孟加拉": "BD", "巴基斯坦": "PK", "哈萨克": "KZ", "乌兹别克": "UZ", "蒙古国": "MN", "瑞士": "CH", "瑞典": "SE", "丹麦": "DK", "芬兰": "FI", "挪威": "NO", "比利时": "BE", "卢森堡": "LU", "奥地利": "AT",
        "葡萄牙": "PT", "希腊": "GR", "以色列": "IL", "智利": "CL", "秘鲁": "PE", "阿根廷": "AR", "哥伦比亚": "CO", "开曼": "KY", "英属维尔京": "VG", "维尔京": "VG", "BVI": "VG", "塞舌尔": "SC", "毛里求斯": "MU", "百慕大": "BM", "爱尔兰": "IE", "塞尔维亚": "RS", "保加利亚": "BG", "斯洛伐克": "SK", "斯洛文尼亚": "SI", "摩洛哥": "MA", "刚果": "CD", "赞比亚": "ZM", "几内亚": "GN", "加纳": "GH", "埃塞俄比亚": "ET", "厄瓜多尔": "EC", "巴拿马": "PA"}
LONGEST = sorted(LAND, key=len, reverse=True); TAIL = {"GMBH": "DE", "SDN": "MY", "PTE": "SG", "PTY": None, "K.K": "JP", "KK": "JP", "LTDA": "BR", "S.R.O": "CZ", "KFT": "HU"}
def land(n, place=None):
    for t in (place or "", n[:9]):
        for w in LONGEST:
            if w in t and not (t is not place and re.search(rf"{w}(?:路|街|道|城|广场)", t)): return LAND[w]
    if HAN.search(n): return "CN"
    return next((c for w, c in TAIL.items() if c and re.search(rf"(?i)\b{re.escape(w)}\b", n)), None)
STATE = re.compile(r"(?:委员会|国资委|财政局|财政厅|财政部|人民政府|政府|管理局|管理办公室|监督管理办公室)$"); POOL = re.compile(r"基金|资管|资产管理计划|信托计划|理财|组合|账户|专户|社保|中央结算|保险产品|养老|集合|LOF|ETF|计划$|券商|自营|结算")
W = writer("cnlisted-v1"); made = {}
def firm(n, place=None, **kw):
    n = nm(n); code = CODE.get(n); c = land(n, place)
    if code: b, m, cf = company_bid("CN-USCC", code), "official_id", 1.0; c = "CN"
    elif HAN.search(n): b, m, cf = company_bid("FOREIGN-NAME", f"CN|{n}" if c == "CN" else f"{c}|{n}"), "country+name", 0.9
    else: b, m = foreign.bid(c, None, n); cf = 0.7
    if b not in made: made[b] = {"bid": b, "kind": "company", "name": n, "country": c, **({"ids": [f"CN-USCC:{code}"]} if code else {}), **({"identity": "unresolved"} if not HAN.search(n) else {})}
    e = made[b]
    if code and EN.get(code): kw = {**kw, "name_en": kw.get("name_en") or EN[code]}
    for k, v in kw.items():
        if v not in (None, "", []) and not e.get(k): e[k] = v
    return b, m, cf
SUR = {"单": "Shan", "解": "Xie", "仇": "Qiu", "区": "Ou", "查": "Zha", "曾": "Zeng", "盖": "Ge", "朴": "Piao", "尉迟": "Yuchi", "翟": "Zhai", "乐": "Yue", "洗": "Xian", "冼": "Xian", "缪": "Miao", "员": "Yun", "秘": "Bi", "覃": "Qin", "召": "Shao", "哈": "Ha", "折": "She", "黑": "He", "繁": "Po", "宓": "Mi", "华": "Hua", "任": "Ren", "纪": "Ji", "长孙": "Zhangsun", "万": "Wan"}; TWO = ("欧阳", "司马", "上官", "诸葛", "东方", "皇甫", "尉迟", "公孙", "慕容", "令狐", "长孙")
def latin_(n):
    if not HAN.search(n): return None
    k = 2 if n[:2] in TWO else 1; a, b = n[:k], n[k:]; return f"{SUR.get(a) or ''.join(lazy_pinyin(a)).capitalize()} {''.join(lazy_pinyin(b)).capitalize()}"
seenp = set()
def person(n, scope):   # a person is known within one group only: the same name elsewhere may be somebody else
    n = re.sub(r"\s", "", n); x = person_bid(f"CN-PERSON-LOCAL:{scope}|{n}")
    if x not in seenp: seenp.add(x); W.put("entities", x, no({"bid": x, "kind": "person", "name": n, "name_en": latin_(n), "method": "unresolved_local"})); st["people"] += 1
    return x
T = [("董事长", "Chairman"), ("董事局主席", "Chairman"), ("董事会主席", "Chairman"), ("独立非执行董事", "Independent director"), ("独立董事", "Independent director"), ("职工代表董事", "Employee director"), ("职工董事", "Employee director"), ("非执行董事", "Non-executive director"), ("执行董事", "Executive director"), ("监事会主席", "Chairman of supervisors"), ("监事", "Supervisor"), ("总经理", "General manager"), ("首席执行官", "Chief executive"), ("总裁", "President"),
     ("财务总监", "Finance director"), ("财务负责人", "Finance director"), ("首席财务官", "Finance director"), ("总会计师", "Chief accountant"), ("董事会秘书", "Board secretary"), ("党委书记", "Party secretary"), ("总工程师", "Chief engineer"), ("技术总监", "Technical director"), ("董事", "Director")]
def role(t):
    t = re.sub(r"\s", "", t); out = []
    for w in re.split(r"[、，,；;/]|兼", t):
        w = re.sub(r"[（(].*$", "", w); vice = "副" in w; w2 = w.replace("副", "").replace("常务", "").replace("高级", "").replace("联席", "")
        r = next((e for z, e in T if z in w2), None)
        if r: r = f"Deputy {r[0].lower() + r[1:]}" if vice and r in ("Chairman", "General manager", "President", "Party secretary") else r; out.append(r)
    return ", ".join(dict.fromkeys(out)) or "Senior officer"
def both(l): l = no(l); W.put("links", l["from"], l); l["to"] != l["from"] and W.put("links", l["to"], l)
seen = set()
def tie(a, b, kind, key=None, **kw):
    if a == b or (a, b, key or kind) in seen: return False
    seen.add((a, b, key or kind)); both({"from": a, "to": b, "type": kind, "status": "active", "basis": "source_states", **kw}); return True
def ev(u, d): return {"src": "cn-listed-filings", "seen": DAY, "as_of": d, "url": "http://static.cninfo.com.cn/" + u}
def exch(c): return "Beijing" if c[0] in "89" and c[:1] != "9" or c[:3] == "920" else "Shanghai" if c[0] in "69" else "Shenzhen"
names = {}
for c, x in AR.items(): names[c] = nm(x.get("name") or "")
for g in GU:   # where the report's first page gave no name, the notices' own signature does
    if not names.get(g["c"]) and g.get("l"): names[g["c"]] = nm(g["l"])
LISTED = {}
for c, n in names.items():
    if not n or not n.endswith("公司"): st["listed companies without a full name"] += 1; continue
    x = AR.get(c) or {}; f = F.get(n, {}); LISTED[c] = firm(n, "中国", name_en=clean(x.get("en"))[:120] or None, tickers=[c], exchanges=[exch(c)], listed=True, founded=f.get("date"), city=f.get("town"), capital=f.get("cap"), capital_currency=f.get("ccy"), ev=ev(x["u"], x["d"]) if x else None); st["listed companies"] += 1
for c, x in AR.items():
    if c not in LISTED: continue
    b = LISTED[c][0]; e = ev(x["u"], x["d"]); hd = nm(x.get("head") or "")
    P_ = {}
    for n, t, gone in x["people"]:
        if gone: st["people who left"] += 1; continue
        P_[n] = role(t)
    if hd: P_[hd] = ", ".join(dict.fromkeys([*(P_.get(hd, "").split(", ") if P_.get(hd) else []), "Legal representative"]))
    for n, t in P_.items(): st["directors and officers"] += tie(person(n, c), b, "officer_of", role=t, as_of=x["d"], conf=0.5, method="unresolved_local", ev=e)
    for n, (p, kd) in x["holders"].items():
        n = nm(n)
        if "自然人" in kd or (re.fullmatch(r"[\u4e00-\u9fff·]{2,4}", n) and not n.endswith(("公司", "集团"))):
            if p < 1: continue
            a, m, cf = person(n, c), "unresolved_local", 0.5
        elif POOL.search(n): st["funds and nominee accounts left out"] += 1; continue
        else: a, m, cf = firm(n, ev=e, **({"legal_form": "Public body"} if STATE.search(n) else {}))
        st["holders"] += tie(a, b, "controls" if p >= 25 else "holds_shares", key="own", role="Shareholder", share_pct=p if p >= 25 else None, pct=p if p < 25 else None, as_of=x["d"], conf=cf, method=m, ev=e)
    for n in x["controllers"]:
        n = nm(n)
        if len(n) <= 4 and not n.endswith(("公司", "集团")): a, m, cf = person(n, c), "unresolved_local", 0.5; st["groups controlled by a person"] += 1
        else: a, m, cf = firm(n, ev=e, **({"legal_form": "Public body"} if STATE.search(n) else {})); st["groups controlled by the state or a body"] += 1
        tie(a, b, "controls", key="ctrl", role="Final controller, as the company states it", as_of=x["d"], conf=cf, method=m, ev=e)
    for n, (p, place) in x["subs"].items():
        n = nm(re.split(r"[，,；;](?!\s*(?:Ltd|LTD|Inc|INC|LLC|S\.|Co|Limited))|\[注|（注|\[|注\d", n)[0])
        if len(n) < 5 or re.search(r"等\d+|共\d+|家公司|小计|合计", n): continue
        if HAN.search(n) and not re.search(r"有限|股份|合伙|集团|厂$|院$|中心|研究所$|学校$|合作社|基金会", n): st["short names left out"] += 1; continue   # "Shanghai Haineng Company": a nickname, not the name in the register
        a, m, cf = firm(n, place, ev=e); st["companies owned"] += tie(b, a, "parent_of", key="sub", role="Company of the group, from its yearly report", share_pct=p, as_of=x["d"], conf=cf, method=m, ev=e)
for g in sorted(GU, key=lambda x: x["d"], reverse=True):
    if g["c"] not in LISTED: continue
    b = LISTED[g["c"]][0]; e = ev(g["u"], g["d"])
    for r in g["r"]:
        n = nm(r["name"]); f = F[n]; a, m, cf = firm(n, None, founded=f.get("date"), city=f.get("town"), capital=f.get("cap"), capital_currency=f.get("ccy"), ev=e)
        if a == b: continue
        st["companies named in notices"] += 1
        if (a, "head") not in seen: seen.add((a, "head")); st["legal representatives"] += tie(person(f["head"], g["c"]), a, "officer_of", role="Legal representative", as_of=f["d"], conf=0.5, method="unresolved_local", ev=e)
        for h, p in r["holders"].items():
            if h == "@":
                if (b, a, "sub") in seen: continue
                st["owners from notices"] += tie(b, a, "parent_of" if p >= 50 else "holds_shares", key="sub", role="Company of the group, from its guarantee notice" if p >= 50 else "Shareholder", share_pct=p if p >= 50 else None, pct=p if p < 50 else None, as_of=g["d"], conf=cf, method=m, ev=e)
            elif h.startswith("人"): st["people who own"] += tie(person(h[1:], g["c"]), a, "controls" if p >= 25 else "holds_shares", key="own", role="Shareholder", share_pct=p if p >= 25 else None, pct=p if p < 25 else None, as_of=g["d"], conf=0.5, method="unresolved_local", ev=e)
            else:
                z = firm(h, ev=e); st["other owners"] += tie(z[0], a, "controls" if p >= 25 else "holds_shares", key="own", role="Shareholder", share_pct=p if p >= 25 else None, pct=p if p < 25 else None, as_of=g["d"], conf=z[2], method=z[1], ev=e)
byname_ = {n: c for c, n in names.items() if n}
for x in BD:   # the groups behind listed bonds, most of them not listed themselves
    n = nm(x.get("name") or "")
    if not HAN.search(n) or not n.endswith("公司"): continue
    if n in byname_ and byname_[n] in AR: st["bond issuers whose shares are listed"] += 1; continue
    e = ev(x["u"], x["d"]); b, _, _ = firm(n, "中国", name_en=clean(x.get("en"))[:120] or None, ev=e); sc = f"BOND|{n}"; st["unlisted groups with bonds"] += 1; P_ = {}
    for w, t in x["people"]: P_[w] = role(t)
    hd = nm(x.get("head") or "")
    if hd: P_[hd] = ", ".join(dict.fromkeys([*(P_.get(hd, "").split(", ") if P_.get(hd) else []), "Legal representative"]))
    for w, t in P_.items(): st["directors and officers of unlisted groups"] += tie(person(w, sc), b, "officer_of", role=t, as_of=x["d"], conf=0.5, method="unresolved_local", ev=e)
    for k in ("owner", "ctrl"):
        if not x.get(k): continue
        for w in re.split(r"[、；;]", x[k][0]):
            w = nm(w); pc = x[k][1] if x[k][1] and 0 < x[k][1] <= 100 and not re.search(r"[、；;]", x[k][0]) else None
            if len(w) < 2 or re.search(r"^(?:无|不适用|/|-|同|详见)", w): continue
            if re.fullmatch(r"[\u4e00-\u9fff·]{2,4}", w) and not w.endswith(("公司", "集团", "政府")): a, m, cf = person(w, sc), "unresolved_local", 0.5
            else: a, m, cf = firm(w, ev=e, **({"legal_form": "Public body"} if STATE.search(w) else {}))
            if k == "owner": st["owners of unlisted groups"] += tie(a, b, "controls" if not pc or pc >= 25 else "holds_shares", key="own", role="Controlling shareholder", share_pct=pc if pc and pc >= 25 else None, pct=pc if pc and pc < 25 else None, as_of=x["d"], conf=cf, method=m, ev=e)
            else: st["final controllers of unlisted groups"] += tie(a, b, "controls", key="ctrl", role="Final controller, as the company states it", as_of=x["d"], conf=cf, method=m, ev=e)
# our own rendering cannot know where the brand begins ("Tianshanyingda"); where the US forced labour list prints the very same letters as one company's rendering, and no other company held has them, the list's spacing is used, so that the two are found under one name
SPELT, ONE = collections.defaultdict(set), collections.Counter()
for i in range(NS):
    d = store.get(f"src/graph/sanctions-v1/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"UFLPA"' in l: n = json.loads(l)["name"]; SPELT[cnname.key(n)].add(n)
RD = {b: r for b, e in made.items() if HAN.search(e["name"]) and (r := cnname.render(e["name"])) and not HAN.search(r)}; ONE.update(cnname.key(r) for r in RD.values())
for b, e in made.items():
    if b in RD and not e.get("name_en"):
        r = RD[b]; k = cnname.key(r); e["name_en_by"] = "Buckingham's rendering, not the company's own"; st["English names rendered"] += 1
        if len(k) >= 12 and len(SPELT.get(k, ())) == 1 and ONE[k] == 1 and r != (n := next(iter(SPELT[k]))): r = n; st["rendering spaced as the US forced labour list prints it"] += 1
        e["name_en"] = r
    W.put("entities", b, no(e)); st["companies"] += 1; st["in " + str(e.get("country"))] += 1
    for i in e.get("ids") or []: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
print(dict(st.most_common(60)), flush=True)
if not TEST and (st["listed companies"] < 4000 or st["companies owned"] < 30000): raise SystemExit("too few: nothing written")
W.close({k: v for k, v in st.most_common(40)})
