"""live-v1: companies read one at a time from registers that answer openly but publish no full file: Bulgaria (registers/bg.py) and the Maldives (registers/mv.py).
The service asks these registers itself when a client asks about such a company; what has been read is kept here, so it joins the rest of the graph. Counts only.
Usage: build_live.py bg.jl mv.jl"""
import collections, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import foreign
st = collections.Counter(); no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}; W = Writer("live-v1", ["entities", "ids", "links"]); DAY = time.strftime("%Y-%m-%d")
def both(l): l = no(l); W.put("links", l["from"], l); l["to"] != l["from"] and W.put("links", l["to"], l)
BG = dict(zip("абвгдежзийклмнопрстуфхцчшщъьюяыэ", "a b v g d e zh z i y k l m n o p r s t u f h ts ch sh sht a y yu ya y e".split())); UP, LO = str.maketrans({k.upper(): v.upper() for k, v in BG.items()} | BG), str.maketrans({k.upper(): v.capitalize() for k, v in BG.items()} | BG)
lat = lambda n: re.sub(r"[\"„“”«»']+", " ", n).upper().translate(UP); lat = (lambda f: lambda n: " ".join(f(n).split()))(lat); per = lambda n: " ".join(n.title().translate(LO).split())
FIRM = re.compile(r"(?i)\b(ЕООД|ООД|ЕАД|АД|ЕТ|СД|КД|АДСИЦ|ДЗЗД|LTD|LIMITED|LLC|INC|GMBH|AG|S\.?A\.?|B\.?V\.?|N\.?V\.?|HOLDING|ХОЛДИНГ|ЛИМИТИД|ЛИМИТЕД|ДРУЖЕСТВО|ФОНДАЦИЯ|СДРУЖЕНИЕ|ОБЩИНА|МИНИСТ|CORP|PLC|PVT)\b|[\"„«]")
LAND = {"БЪЛГАРИЯ": "BG", "ФРАНЦИЯ": "FR", "ГЕРМАНИЯ": "DE", "КИПЪР": "CY", "ИТАЛИЯ": "IT", "РУСКА ФЕДЕРАЦИЯ": "RU", "РУСИЯ": "RU", "ТУРЦИЯ": "TR", "ГЪРЦИЯ": "GR", "СЪРБИЯ": "RS", "РУМЪНИЯ": "RO", "НИДЕРЛАНДИЯ": "NL", "ХОЛАНДИЯ": "NL", "ШВЕЙЦАРИЯ": "CH", "АВСТРИЯ": "AT", "БЕЛГИЯ": "BE", "ИСПАНИЯ": "ES", "ЛЮКСЕМБУРГ": "LU", "МАЛТА": "MT", "УКРАЙНА": "UA", "ИЗРАЕЛ": "IL", "КИТАЙ": "CN", "ОБЕДИНЕНО КРАЛСТВО": "GB", "ВЕЛИКОБРИТАНИЯ": "GB", "СЪЕДИНЕНИ АМЕРИКАНСКИ ЩАТИ": "US", "САЩ": "US", "ПАНАМА": "PA", "БЕЛИЗ": "BZ", "СЕЙШЕЛИ": "SC", "СЕВЕРНА МАКЕДОНИЯ": "MK", "МАКЕДОНИЯ": "MK", "ЛИБАН": "LB", "ОБЕДИНЕНИ АРАБСКИ ЕМИРСТВА": "AE", "ВИРДЖИНСКИ ОСТРОВИ (БРИТАНСКИ)": "VG"}
land = lambda c: LAND.get(" ".join(str(c or "").upper().split()))
def bulgaria(f):
    src = "bg-register"; best = {}
    for l in open(f):
        r = json.loads(l)
        if r.get("none"): st["bg_not_there"] += 1; continue
        best.setdefault(r["b"][:9], []).append(r)
    ids = set(best)
    for i, R in best.items():
        R.sort(key=lambda r: r.get("day") or r.get("as_of") or "9999"); r = R[-1]; b = company_bid("BG-EIK", i); ev = {"src": src, "seen": DAY, "url": f"https://portal.registryagency.bg/CR/en/Reports/ActiveConditionTabResult?uic={i}"}; full = f"{r['n']} {''.join(re.findall(r'(?:ЕООД|ООД|ЕАД|АД)$', r.get('n') or ''))}".strip(); st["bg_companies"] += 1
        form = {"Дружество с ограничена отговорност": "OOD", "Еднолично дружество с ограничена отговорност": "EOOD", "Акционерно дружество": "AD", "Еднолично акционерно дружество": "EAD"}.get(r.get("form"), ""); nm = lat(r["n"]); nm = nm if not form or nm.endswith(form) else f"{nm} {form}"
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "name_en": r.get("e"), "name_local": r["n"], "ids": [f"BG-EIK:{i}"], "country": "BG", "legal_form": r.get("form"), "status": "Struck off" if r.get("ended") else "Active", "ended": r.get("ended"), "founded": r.get("d0"), "address": lat(re.sub(r"(Държава|Област|Община|Населено място):", "", r["adr"])).title() if r.get("adr") else None, "ev": ev})); W.put("ids", b, {"id": f"BG-EIK:{i}", "bid": b, "method": "official_id"})
        last = {}   # every owner and officer of any day read: the ones on the newest state are current, the others past, seen on that day
        for q in R:
            for k in ("own", "off"):
                for x in q.get(k, []):
                    if re.match(r"(?i)заличено", x["n"]): continue
                    key = (k, x["as"], lat(x["n"])); o = last.setdefault(key, {**x, "k": k}); o["d"] = min(filter(None, (o.get("d"), x.get("d"))), default=None); o["now"] = q is r; o["on"] = q.get("day") or q.get("as_of") or DAY
        cap = sum({n: o["a"] for (k, a, n), o in last.items() if k == "own" and o["now"] and o.get("a")}.values())
        for (k, a, n), o in last.items():
            num = re.sub(r"\D", "", str(o.get("id") or "")); c = land(o.get("c"))
            if len(num) in (9, 13) and c in (None, "BG") and (num[:9] in ids or FIRM.search(o["n"]) or a != "Real owner"): z, m, cf = company_bid("BG-EIK", num[:9]), "official_id", 1.0; num[:9] in ids or W.put("entities", z, {"bid": z, "kind": "company", "name": lat(o["n"]), "name_local": o["n"], "ids": [f"BG-EIK:{num[:9]}"], "country": "BG", "ev": ev})
            elif FIRM.search(o["n"]) or num: z, m = foreign.bid(c or "BG", o.get("id"), lat(o["n"])); cf = .8; W.put("entities", z, no({"bid": z, "kind": "company", "name": lat(o["n"]), "name_local": o["n"], "country": c or "BG", "reg_no": o.get("id"), "identity": "unresolved", "method": m, "ev": ev}))
            else: z, m, cf = person_bid(f"BG-PERSON:{' '.join(sorted(norm(lat(o['n']))))}") if len(o["n"].split()) == 3 else person_bid(f"BG-PERSON-LOCAL:{i}|{' '.join(sorted(norm(lat(o['n']))))}"), "three_names" if len(o["n"].split()) == 3 else "unresolved_local", .75 if len(o["n"].split()) == 3 else .5; W.put("entities", z, no({"bid": z, "kind": "person", "name": per(o["n"]), "name_local": o["n"].title(), "country": c, "nationality": c, "method": m, "ev": ev}))
            if z == b: continue
            t = "officer_of" if k == "off" else "beneficial_owner_of" if a == "Real owner" else "controls"; pc = o.get("p") or (100.0 if a == "Sole owner" else round(100 * o["a"] / cap, 2) if o.get("a") and cap and o["now"] else None); t = "holds_shares" if t == "controls" and pc is not None and pc < 25 else t
            both({"from": z, "to": b, "type": t, "role": a, "share_pct": pc if t != "holds_shares" else None, "pct": pc if t == "holds_shares" else None, "from_date": o.get("d"), "status": "active" if o["now"] and not r.get("ended") else "ended", "to_date": r.get("ended") if o["now"] else o["on"], "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["bg_" + t] += 1
            if t == "beneficial_owner_of": st["bg_real_owners"] += 1
def maldives(f):
    src = "mv-registry"; seen = set()
    for l in open(f):
        r = json.loads(l)
        if r["i"] in seen or not r.get("n"): continue
        seen.add(r["i"]); b = company_bid("MV-ENTITY", r["i"]); no_ = re.search(r"\b((?:C|SP|P|CS)-?\d{2,6}/?\d{4})\b", f"{r.get('no') or ''} {r.get('st') or ''}"); ev = {"src": src, "seen": DAY, "url": "https://business.egov.mv/BusinessRegistry"}; ids = [f"MV-REG:{no_[1]}"] if no_ else [f"MV-ENTITY:{r['i']}"]; gone_ = "dissol" in str(r.get("st")).lower()
        W.put("entities", b, no({"bid": b, "kind": "company", "name": r["n"], "ids": ids, "country": "MV", "legal_form": r.get("k"), "status": "Dissolved" if gone_ else "Active", "ev": ev})); [W.put("ids", b, {"id": i, "bid": b, "method": "official_id"}) for i in ids]; st["mv_companies"] += 1
        def link(n, d, t, role):
            if re.search(r"(?i)\b(pvt|ltd|limited|llc|inc|company|government|holdings?)\b", n): z, m = foreign.bid("MV", None, n); W.put("entities", z, {"bid": z, "kind": "company", "name": n, "country": "MV", "identity": "unresolved", "method": m, "ev": ev})
            else: z = person_bid(f"MV-PERSON-LOCAL:{r['i']}|{' '.join(sorted(norm(n)))}"); m = "unresolved_local"; W.put("entities", z, {"bid": z, "kind": "person", "name": n.title(), "country": "MV", "method": m, "ev": ev})
            both({"from": z, "to": b, "type": t, "role": role, "from_date": d, "status": "ended" if gone_ else "active", "basis": "source_states", "conf": .5 if m == "unresolved_local" else .7, "method": m, "ev": ev}); st["mv_" + t] += 1
        for n, d, *_ in r.get("sh", []): link(n, d, "controls", "Shareholder")
        for n, d in r.get("par", []): link(n, d, "controls", "Partner")
        for n, d in r.get("dir", []): link(n, d, "officer_of", "Director")
        if r.get("owner"): link(r["owner"], None, "controls", "Owner")
for f in sys.argv[1:]: (bulgaria if os.path.basename(f).startswith("bg") else maldives)(f)
print(dict(st), flush=True); W.close(dict(st))
