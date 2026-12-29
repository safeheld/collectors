"""cnfut-v1: China's futures companies with every shareholder and his percentage, and their directors and managers, from the public notices of the China Futures Association (cfachina.org, information the law has each firm publish). The association prints no credit code: a company
meets our records by its full Chinese name. Kept: names, share, title, dates. Never kept: sex, schooling, career, telephone, address, e-mail. One question every two seconds. Prints counts only.   Usage: build_cnfut.py [test]"""
import collections, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import foreign
A = "https://www.cfachina.org/orc-report/api/basic/"; WHO = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; st = collections.Counter(); made = set()
W = writer("cnfut-v1"); URL = "https://www.cfachina.org/informationpublicity/futurescompanyinformantionpublicity/qhgsgdxx/"; ev = {"src": "cn-cfa", "seen": DAY, "url": URL}
def ask(path, **d):
    for t in range(3):
        time.sleep(2); r = subprocess.run(["curl", "-sS", "--fail", "-m", "60", "-A", WHO, *( ["-X", "POST", "-d", "&".join(f"{k}={v}" for k, v in d.items())] if d else []), A + path], capture_output=True)
        if r.returncode == 0:
            try: return json.loads(r.stdout.decode("utf8", "replace")).get("data") or {}
            except ValueError: pass
        time.sleep(10)
    raise SystemExit("the association does not answer: nothing written")
def rows(path, **d): return ask(path, pageNo=1, pageSize=200, **d).get("dataList") or []
HAN = re.compile(r"[\u4e00-\u9fff]"); G = collections.defaultdict(set)
def tidy(n): return re.sub(r"\s", "", (n or "").replace("(", "（").replace(")", "）"))
for root in ("uk-v1", "cnlisted-v1"):   # Chinese names and their credit codes: the global identifier's records and the filings of listed companies
    for i in range(NS):
        d = store.get(f"src/graph/{root}/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if '"country":"CN' not in l: continue
            e = json.loads(l); v = next((x.partition(":")[2].upper() for x in e.get("ids") or [] if re.fullmatch(r"9[1-3][0-9A-Z]{16}", x.partition(":")[2].upper())), None)
            for w in (e.get("name"), e.get("name_local")):
                if v and w and HAN.search(w): G[tidy(w)].add(v)
G = {n: next(iter(v)) for n, v in G.items() if len(v) == 1}; print("Chinese names with a credit code", len(G), flush=True)
if len(G) < 20_000: raise SystemExit("the names are not all there: nothing written")
def firm(name):   # the same key as cnlisted-v1 gives a Chinese company
    n = tidy(name); code = G.get(n); b, m = (company_bid("CN-USCC", code), "official_id") if code else (company_bid("FOREIGN-NAME", f"CN|{n}"), "country+name")
    if b not in made: made.add(b); st["found by credit code"] += bool(code); W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "country": "CN", "ids": [f"CN-USCC:{code}"] if code else None, "ev": ev})); code and W.put("ids", b, {"id": f"CN-USCC:{code}", "bid": b, "method": "official_id"})
    return b, m
L = rows("companyBaseInfo"); st["futures companies"] = len(L)
if len(L) < 100: raise SystemExit("list is short: nothing written")
for c in L[:4] if TEST else L:
    i = c["compId"]; b, _ = firm(c["name"]); own = 0
    for s in rows("shareholderInfo/", compId=i):
        nm = re.sub(r"\s", "", s.get("name") or ""); 
        if len(nm) < 2: continue
        try: p = round(float(s.get("percent")), 4)
        except (TypeError, ValueError): p = None
        if p is not None and not 0 < p <= 100: p = None
        if "自然人" in (s.get("economicType") or "") or len(nm) <= 4 and not re.search("公司|集团|中心|企业|厂|局|会$", nm): o = person_bid(f"CN-CFA-OWNER:{i}|{nm}"); W.put("entities", o, {"bid": o, "kind": "person", "name": nm, "country": "CN", "method": "unresolved_local"}); mt, cf = "unresolved_local", 0.9
        elif not HAN.search(nm): o, mt = foreign.bid("ZZ", None, clean(s["name"])); o in made or W.put("entities", o, {"bid": o, "kind": "company", "name": clean(s["name"]), "identity": "unresolved", "ev": ev}); made.add(o); cf = 0.8
        else: o, mt = firm(nm); cf = 0.9
        big = p is not None and p >= 25; link(W, {"from": o, "to": b, "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": p if big else None, "pct": None if big else p, "status": "active", "start": s.get("joinDate"), "basis": "source_states", "conf": cf, "method": mt, "ev": ev}); own += 1; st["shareholders"] += 1
    st["companies with their shareholders"] += bool(own)
    for s in rows("upperManager/", compId=i):
        nm = re.sub(r"\s", "", s.get("name") or ""); t = clean(s.get("currTitle"))
        if len(nm) < 2 or not t: continue
        o = person_bid(f"CN-CFA-OFFICER:{i}|{nm}"); W.put("entities", o, {"bid": o, "kind": "person", "name": nm, "country": "CN", "method": "unresolved_local"}); link(W, {"from": o, "to": b, "type": "officer_of", "role": t, "status": "active", "basis": "source_states", "conf": 0.95, "method": "unresolved_local", "ev": ev}); st["directors and managers"] += 1
if not TEST and st["companies with their shareholders"] < 100: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
