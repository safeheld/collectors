"""cnout-v1: companies abroad founded or bought by Chinese companies, from the Ministry of Commerce's public list of recorded investments (registers/cn_outbound.py). The list gives the company abroad (in Chinese), the Chinese investor and the country; no share, no number.
The Chinese investor meets our records by its full name; a Hong Kong company meets the Hong Kong register by its own Chinese name (the list writes simplified characters, the register traditional) and only where one company has it. A branch or an office is not a company: left out. Prints counts only.   Usage: build_cnout.py [test]"""
import collections, gzip, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "opencc-python-reimplemented"], check=True); import opencc
S = opencc.OpenCC("t2s"); HAN = re.compile(r"[\u4e00-\u9fff]"); st = collections.Counter(); URL = "http://femhzs.mofcom.gov.cn/fecpmvc_zj/pages/fem/CorpJWList.html"; ev = {"src": "cn-mofcom-abroad", "seen": DAY, "url": URL}
tidy = lambda n: re.sub(r"\s", "", n or "").replace("(", "（").replace(")", "）")
LAND = {}
for x in """HK=中国香港,香港;MO=中国澳门,澳门;TW=中国台湾,台湾;US=美国;SG=新加坡;VN=越南;TH=泰国;ID=印度尼西亚,印尼;MY=马来西亚;KH=柬埔寨;LA=老挝;MM=缅甸;PH=菲律宾;BN=文莱;TL=东帝汶;JP=日本;KR=韩国;KP=朝鲜;MN=蒙古;IN=印度;PK=巴基斯坦;BD=孟加拉国,孟加拉;LK=斯里兰卡;NP=尼泊尔;MV=马尔代夫;AF=阿富汗;KZ=哈萨克斯坦;KG=吉尔吉斯斯坦;TJ=塔吉克斯坦;UZ=乌兹别克斯坦;TM=土库曼斯坦;IR=伊朗;IQ=伊拉克;SA=沙特阿拉伯,沙特;AE=阿联酋,阿拉伯联合酋长国;QA=卡塔尔;KW=科威特;OM=阿曼;BH=巴林;YE=也门,也门共和国;JO=约旦;LB=黎巴嫩;SY=叙利亚;IL=以色列;PS=巴勒斯坦;TR=土耳其;GE=格鲁吉亚;AM=亚美尼亚;AZ=阿塞拜疆;RU=俄罗斯,俄罗斯联邦;BY=白俄罗斯;UA=乌克兰;MD=摩尔多瓦;DE=德国;GB=英国;FR=法国;IT=意大利;ES=西班牙;PT=葡萄牙;NL=荷兰;BE=比利时;LU=卢森堡;CH=瑞士;AT=奥地利;SE=瑞典;NO=挪威;DK=丹麦;FI=芬兰;IS=冰岛;IE=爱尔兰;PL=波兰;CZ=捷克;SK=斯洛伐克;HU=匈牙利;RO=罗马尼亚;BG=保加利亚;GR=希腊;CY=塞浦路斯;MT=马耳他;HR=克罗地亚;SI=斯洛文尼亚;RS=塞尔维亚;BA=波黑,波斯尼亚和黑塞哥维那,波斯尼亚-黑塞哥维那;ME=黑山;MK=北马其顿,马其顿;AL=阿尔巴尼亚;EE=爱沙尼亚;LV=拉脱维亚;LT=立陶宛;LI=列支敦士登;MC=摩纳哥;JE=泽西岛;GG=根西岛;IM=马恩岛;AU=澳大利亚;NZ=新西兰;PG=巴布亚新几内亚;FJ=斐济;SB=所罗门群岛;VU=瓦努阿图;WS=萨摩亚;MH=马绍尔群岛;TO=汤加;FM=密克罗尼西亚联邦,密克罗尼西亚;PW=帕劳;CA=加拿大;MX=墨西哥;BR=巴西;AR=阿根廷;CL=智利;PE=秘鲁;CO=哥伦比亚;VE=委内瑞拉;EC=厄瓜多尔;BO=玻利维亚;UY=乌拉圭;PY=巴拉圭;GY=圭亚那;SR=苏里南;PA=巴拿马;CR=哥斯达黎加;NI=尼加拉瓜;HN=洪都拉斯;GT=危地马拉;SV=萨尔瓦多;CU=古巴;JM=牙买加;DO=多米尼加共和国,多米尼加;TT=特立尼达和多巴哥;BB=巴巴多斯;BS=巴哈马;AG=安提瓜和巴布达;GD=格林纳达;KY=开曼群岛;VG=英属维尔京群岛;BM=百慕大群岛,百慕大;EG=埃及;ZA=南非;NG=尼日利亚;ET=埃塞俄比亚;KE=肯尼亚;TZ=坦桑尼亚;UG=乌干达;GH=加纳;ZM=赞比亚;ZW=津巴布韦;AO=安哥拉;MZ=莫桑比克;CD=刚果（金）,刚果民主共和国;CG=刚果（布）,刚果共和国;CM=喀麦隆;SN=塞内加尔;CI=科特迪瓦;ML=马里;GN=几内亚;GW=几内亚比绍;GQ=赤道几内亚;SL=塞拉利昂;LR=利比里亚;BJ=贝宁;TG=多哥;NE=尼日尔;TD=乍得;SD=苏丹;SS=南苏丹;DZ=阿尔及利亚;MA=摩洛哥;TN=突尼斯;LY=利比亚;MR=毛里塔尼亚;GA=加蓬;CF=中非共和国,中非;RW=卢旺达;BI=布隆迪;MW=马拉维;MG=马达加斯加;MU=毛里求斯;SC=塞舌尔;KM=科摩罗;DJ=吉布提;ER=厄立特里亚;SO=索马里;NA=纳米比亚;BW=博茨瓦纳;LS=莱索托;SZ=斯威士兰;BF=布基纳法索;GM=冈比亚;CV=佛得角""".split(";"):
    c, _, ns = x.partition("="); LAND.update({n: c for n in ns.split(",")})
rows = [tuple(json.loads(l)) for k, _ in sorted(store.ls("src/cn-outbound/")) for l in gzip.decompress(store.get(k)).decode().split("\n") if l]
rows = list(dict.fromkeys(rows)); print("lines", len(rows), flush=True)
if len(rows) < (100 if TEST else 70000): raise SystemExit("the list is not all there: nothing written")
want = {S.convert(tidy(a)) for a, b, c in rows if LAND.get(tidy(c)) == "HK"}
G, H = collections.defaultdict(set), collections.defaultdict(set)
for root in ("uk-v1", "cnlisted-v1", "cnfut-v1", "cnplant-v1", "hk-v1"):
    for i in range(NS):
        d = store.get(f"src/graph/{root}/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if root == "hk-v1":
                if not HAN.search(l): continue
                e = json.loads(l)
                for w in (e.get("name"), e.get("name_local")):
                    if w and HAN.search(w) and (k := S.convert(tidy(w))) in want: H[k].add(e["bid"])
                continue
            if '"country":"CN' not in l: continue
            e = json.loads(l); v = next((x.partition(":")[2].upper() for x in e.get("ids") or [] if re.fullmatch(r"9[1-3][0-9A-Z]{16}", x.partition(":")[2].upper())), None)
            for w in (e.get("name"), e.get("name_local")):
                if v and w and HAN.search(w): G[tidy(w)].add(v)
G = {n: next(iter(v)) for n, v in G.items() if len(v) == 1}; print("Chinese names with a credit code", len(G), "Hong Kong names met", len(H), flush=True)
if len(G) < 20_000: raise SystemExit("the names are not all there: nothing written")
W = writer("cnout-v1"); made = set()
def put(b, e):
    if b not in made: made.add(b); W.put("entities", b, no({"bid": b, "kind": "company", **e, "ev": ev}))
def parent(n):
    c = G.get(n); b, m = (company_bid("CN-USCC", c), "official_id") if c else (company_bid("FOREIGN-NAME", f"CN|{n}"), "country+name")
    if b not in made and c: W.put("ids", b, {"id": f"CN-USCC:{c}", "bid": b, "method": "official_id"})
    put(b, {"name": n, "country": "CN", "ids": [f"CN-USCC:{c}"] if c else None}); return b, m
seen = set()
for a, b, c in rows:
    a, b, land = tidy(a), tidy(b), LAND.get(tidy(c))
    if not land: st["country not placed"] += 1; continue
    if re.search(r"(分公司|代表处|办事处|联络处|分支机构|经理部|项目部|分部|支店|营业所)$", a): st["branches and offices, left out"] += 1; continue
    if len(a) < 4 or len(b) < 4 or not HAN.search(b) or re.fullmatch(r"[\u4e00-\u9fff·]{2,4}", b): st["left out, short or a person"] += 1; continue
    p, m = parent(b); st["investor by credit code"] += m == "official_id"; h = H.get(S.convert(a)) if land == "HK" else None
    if h and len(h) == 1: k, mk = next(iter(h)), "official register, same Chinese name"; st["met on the Hong Kong register"] += 1
    else: k, mk = company_bid("FOREIGN-NAME", f"{land}|{a}"), "country+name"; put(k, {"name": a, "country": land, "identity": "unresolved"})
    if (p, k) in seen or p == k: continue
    seen.add((p, k)); st["in " + land] += 1; st["links"] += 1
    link(W, {"from": p, "to": k, "type": "holds_shares", "role": "Chinese investor on China's record of investments abroad (share not stated)", "status": "active", "basis": "source_states", "conf": 0.85, "method": "country+name", "ev": ev})
st["companies"] = len(made); print(dict(st.most_common(40)), flush=True)
if not TEST and st["links"] < 40000: raise SystemExit("too few: nothing written")
W.close(dict(st.most_common(40)))
