"""cnplant-v1: Chinese factories and farms with their official 18-character credit code, from the national register of polluting sites: every site must hold a pollution permit or be registered before it may run.
Ministry of Ecology and Environment of China, the national public page: https://permit.mee.gov.cn/ (permits: 许可信息公开; registrations: 登记信息公开). No sign-in, no human check, no robots file on the host. No reuse line was found on it: the lead decides before loading.
Registrations (386,010 pages of ten stated on 28 December 2026, 3.86 million sites): the page stops at page 5,000 of any one question and asks the reader to narrow it, so it is asked province by province, then town by town, then day by day. It is never pushed past its limit.
Permits (38,294 pages, 383,000 larger sites): from here this list always answered its first page whatever page was asked for, so it is asked day by day in each province, and town by town on a day with more than ten. Slow: read it for chosen provinces only.
Kept: name, credit code (checked by its own check digit), province, town, trade, permit number, days. Farmers and shops trading alone (codes that begin with 92, or no code) are left out unless the word `sole` is given. Never kept: an identity number typed in place of a code, addresses. It names no owner.
At one call a second the registrations are about 390,000 calls, some twelve days on one machine at the two to three seconds a page takes. What was read is kept in a folder, so a run that stops goes on where it left off. Start with Xinjiang and its Production and Construction Corps (65, 66): 3,134 pages, 31,000 sites.
Usage: build_cnplant.py [test] [permits] [registered] [sole] [province numbers, as 65,66] [folder for what was read]     test: three pages of each question. Without a word: registrations only"""
import collections, datetime, html, json, os, re, sys, time, urllib.parse, urllib.request
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
B = "https://permit.mee.gov.cn/perxxgkinfo/syssb/xkgg/xkgg!"; st = collections.Counter(); SOLE = "sole" in ARGS; ONLY = next((a.split(",") for a in ARGS if re.fullmatch(r"\d\d(,\d\d)*", a)), None); DIR = next((a for a in ARGS if "/" in a), "/tmp/cnplant"); os.makedirs(DIR, exist_ok=True)
KINDS = [k for k in ("permits", "registered") if k in ARGS] or ["registered"]; ACT = {"permits": ("licenseInformation.action", 1), "registered": ("getRegisterInfo.action", 4900)}
AL = "0123456789ABCDEFGHJKLMNPQRTUWXY"; WT = [pow(3, i, 31) for i in range(17)]; ORGS = re.compile("公司|厂|院|中心|合作社|集团|局|站|学校|大学|所|处|社|委员会|政府")
def usci(x, nm):   # the national standard's check digit (GB 32100-2015); a number that begins like a personal identity number is taken only for a body whose name says what it is
    x = x[:18].upper()
    if not re.fullmatch(r"(9[1-3]|1[1-39]|5[1-39]|[2-8AY][1-9])\d{6}[0-9A-HJ-NP-RTUWXY]{10}", x) or AL[(31 - sum(AL.index(c) * w for c, w in zip(x[:17], WT)) % 31) % 31] != x[17]: return None
    return x if x[0] == "9" or (ORGS.search(nm) and not re.fullmatch(r"\d{6}(19|20)\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])\d{3}[\dX]", x)) else None
PROV = dict(zip("11 12 13 14 15 21 22 23 31 32 33 34 35 36 37 41 42 43 44 45 46 50 51 52 53 54 61 62 63 64 65 66".split(), "Beijing,Tianjin,Hebei,Shanxi,Inner Mongolia,Liaoning,Jilin,Heilongjiang,Shanghai,Jiangsu,Zhejiang,Anhui,Fujian,Jiangxi,Shandong,Henan,Hubei,Hunan,Guangdong,Guangxi,Hainan,Chongqing,Sichuan,Guizhou,Yunnan,Tibet,Shaanxi,Gansu,Qinghai,Ningxia,Xinjiang,Xinjiang Production and Construction Corps".split(",")))
LAST = [0.0]
def ask(act, **q):
    for t in range(4):
        time.sleep(max(0, 1 - (time.time() - LAST[0]))); LAST[0] = time.time(); st["calls"] += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(B + act, data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": UA}), timeout=90) as r: return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): raise SystemExit(f"the site refuses ({e.code}): stopped, nothing written")   # a refusal is final
        except Exception: pass
        time.sleep(20 * (t + 1))
    raise SystemExit("the site does not answer: stopped, nothing written")
def towns(p): return [(r["regioncode"], r["regionname"]) for r in json.loads(ask("getRegions.action", parentCode=p))["regions"]]
def table(t):
    if "getRegions" not in t: raise SystemExit("not the page expected (a check or an error page): stopped, nothing written")
    n = re.search(r"共(\d+)页", t); out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        c = [clean(html.unescape(x)) for x in re.findall(r'<td title="([^"]*)"', tr)]
        if len(c) >= 6: out.append(c)
    return int(n.group(1)) if n else 0, out
def question(kind, **q):   # one question, page by page; answers None when it is too wide and must be narrowed
    act, cap = ACT[kind]; key = os.path.join(DIR, kind + "_" + "_".join(q[k] for k in sorted(q)) + ".jl")
    if os.path.exists(key): return [json.loads(l) for l in open(key)]
    n, rows = table(ask(act, **{"page.pageNo": 1, **q})); st["pages stated"] += n if n <= cap else 0
    if n > cap: return None
    for p in range(2, (min(n, 3) if TEST else n) + 1): rows += table(ask(act, **{"page.pageNo": p, **q}))[1]
    if not TEST:
        with open(key + ".part", "w") as f: f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        os.replace(key + ".part", key)
    return rows
def days():
    d = datetime.date.today()
    while d >= datetime.date(2017, 6, 1): yield d.isoformat(); d -= datetime.timedelta(1)
def everything(kind, p):
    if kind == "permits":
        for i, d in enumerate(days()):
            if TEST and i > 12: return
            r = question(kind, province=p, publishtime=d)
            if r is not None: yield from r; continue
            for c, _ in towns(p):
                r = question(kind, province=p, city=c, publishtime=d)
                if r is None: st["permits: more than ten in one town in one day, only the first ten can be had"] += 1; r = table(ask(ACT[kind][0], **{"page.pageNo": 1, "province": p, "city": c, "publishtime": d}))[1]
                yield from r
        return
    r = question(kind, province=p)
    if r is not None: yield from r; return
    for c, _ in towns(p):
        r = question(kind, province=p, city=c)
        if r is not None: yield from r; continue
        for d in days():
            r = question(kind, province=p, city=c, publishtime=d)
            if r is None: st["day too large in one town"] += 1
            else: yield from r
            if TEST and st["calls"] > 60: return
W = writer("cnplant-v1"); made = {}; ev = {"src": "cn-mee-permits", "seen": DAY, "url": "https://permit.mee.gov.cn/"}; reg = company_bid("AUTHORITY", "CN-MEE"); done = set()
W.put("entities", reg, {"bid": reg, "kind": "company", "name": "Ministry of Ecology and Environment of China", "country": "CN", "ev": ev})
for p, pn in towns("000000000000"):
    if ONLY and p[:2] not in ONLY: continue
    for kind in KINDS:
        for r in everything(kind, p):
            st["lines"] += 1; town, no_, nm, trade = r[1], re.sub(r"\s", "", r[2]), r[3], r[4]; c = usci(no_, nm)
            if not c: st["no credit code (mostly farmers)"] += 1; continue
            if c[:2] == "92": st["one-person businesses"] += 1
            if c[:2] == "92" and not SOLE: continue
            if (no_, kind) in done: st["the same site twice"] += 1; continue
            done.add((no_, kind)); b = company_bid("CN-USCC", c); live = None
            if kind == "permits": a, _, z = r[5].partition("至"); a, z = iso(a), iso(z)
            else: a, z = iso(r[5]), None
            if c not in made:
                made[c] = nm; W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True if c[:2] == "92" else None, "name": nm, "name_local": nm, "ids": [f"CN-USCC:{c}"], "country": "CN", "region": PROV.get(p[:2]), "city": town, "activity": trade, "legal_form": {"91": "Company", "92": "One-person business", "93": "Farmers' cooperative"}.get(c[:2]), "ev": ev}))
                W.put("ids", b, {"id": f"CN-USCC:{c}", "bid": b, "method": "official_id"}); st["companies"] += 1; st[f"in {PROV.get(p[:2])}"] += 1
            W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Pollution permit for a site in China" if kind == "permits" else "Site registered as a small source of pollution in China", "reference": no_, "status": "ended" if z and z < DAY else "active", "from_date": a, "to_date": z, "site": nm, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})); st[kind] += 1
if not TEST and not ONLY and st["companies"] < 1_500_000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
