"""li-v1: who runs Liechtenstein's companies, establishments, foundations and trust enterprises: boards, trustees, managers, liquidators, auditors, partners, from every commercial register entry in the official gazette since mid 2015,
read by registers/li_gazette.py into src/li-gazette/: https://apps.llv.li/amtsblatt/ . Entries are read in order of day, so a person who left is shown as gone. Names of beneficial owners are not public there. Prints counts only.   Usage: build_li.py [test] [folder with BLOCK.jl files]"""
import collections, glob, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
URL = "https://apps.llv.li/amtsblatt/"; st = collections.Counter(); E = collections.defaultdict(list)
for f in (sorted(glob.glob(os.path.join(ARGS[0], "*.jl"))) if ARGS else sorted(k for k, _ in store.ls("src/li-gazette/"))):
    for l in (open(f, encoding="utf-8") if ARGS else gzip.decompress(store.get(f)).decode().split("\n")):
        if len(l) > 10: o = json.loads(l); E[o["id"]].append(o); st["entries"] += 1
EN = [(r"nachtragsliquidator|liquidator", "Liquidator"), (r"revisionsstelle|prüfer", "Auditor"), (r"gesellschafter", "Partner"), (r"vizepräsident", "Deputy chair"), (r"präsident\w*.*verwaltungsrat", "Chair of the board"), (r"präsident\w*.*stiftungsrat", "Chair of the foundation council"), (r"mitglied des verwaltungsrat", "Director"), (r"stiftungsrat", "Member of the foundation council"), (r"treuhänderrat|treuhänder", "Trustee"), (r"verwahr", "Custodian of the bearer shares"), (r"verwaltungsgesellschaft", "Fund management company"), (r"repräsentan", "Legal representative at the address for service"), (r"zustell", "Agent for service"), (r"vorstand", "Member of the committee"), (r"geschäftsführer|geschäftsleitung", "Managing director"), (r"direktor", "Executive"), (r"inhaber", "Owner"), (r"kassier", "Treasurer"), (r"präsident", "Chair"), (r"beistand|kurator", "Court-appointed guardian"), (r"mitglied", "Member of the governing body")]; EN = [(re.compile(a, re.I), b) for a, b in EN]
FORM = {"Aktiengesellschaft": "Joint-stock company (AG)", "Gesellschaft mit beschränkter Haftung": "Limited liability company (GmbH)", "Anstalt": "Establishment (Anstalt)", "Stiftung": "Foundation", "Eingetragene Stiftung": "Registered foundation", "Treuunternehmen": "Trust enterprise (Treuunternehmen)", "Verein": "Association", "Genossenschaft": "Cooperative", "Trust": "Trust"}
def role(r):
    for rx, e in EN:
        if rx.search(r or ""): return e
    return "Authorised signatory"
key = lambda n: " ".join(sorted(norm(n))) or n.casefold(); W = writer("li-v1"); seen = set(); NM = collections.defaultdict(set)
strip = lambda n: re.sub(r"\s+in (?:Nachtragsl|L)iquidation\b.*$", "", n)
for i, L in E.items(): L.sort(key=lambda o: (o["d"], o["i"])); NM[key(strip(L[-1].get("n2") or L[-1]["n"]))].add(i)
for i, L in E.items():
    b = company_bid("LI-FL", i); last = L[-1]; nm = strip(last.get("n2") or last["n"]); now, gone, end = {}, [], None; liq = "iquidation" in (last.get("n2") or last["n"]); ev = {"src": "li-amtsblatt", "seen": DAY, "url": f"{URL}kundmachung/display/{last['i']}"}
    for o in L:
        for p in o.get("out", []):
            h = now.pop(key(p["n"]), None); gone.append((p, h[1] if h else None, o["d"]))
        for p in o.get("in", []): k = key(p["n"]); now[k] = (p, now[k][1] if k in now else None if p.get("b") else o["d"])
        if o.get("gone"): end = o["d"]
    f = next((o["f"] for o in reversed(L) if o.get("f")), None); new = next((o["d"] for o in L if o.get("new")), None)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": ["LI-FL:" + i], "country": "LI", "city": last.get("t"), "legal_form": FORM.get(f, f), "status": "Removed from the register" if end else "In liquidation" if liq else None, "founded": new, "ev": ev})); W.put("ids", b, {"id": "LI-FL:" + i, "bid": b, "method": "official_id"}); st["companies and foundations"] += 1; st["with a person or firm in office"] += bool(now) and not end; st["with anybody named"] += bool(now or gone)
    for p, d1, d2 in [(p, d, None) for p, d in now.values()] + gone:
        k = key(p["n"])
        if p["k"] == "p": x = person_bid(f"LI-LOCAL:{i}|{k}"); m, c = "unresolved_local", 0.9; rec = {"bid": x, "kind": "person", "name": p["n"], "method": m}
        elif len(NM.get(k, ())) == 1: x = company_bid("LI-FL", next(iter(NM[k]))); m, c, rec = "full_legal_name", 0.85, None
        else: x = company_bid("LI-NAME", k); m, c = "name", 0.6; rec = {"bid": x, "kind": "company", "name": p["n"], "identity": "unresolved", "ev": ev}
        if x == b: continue
        if rec and x not in seen: seen.add(x); W.put("entities", x, rec)
        r = p.get("r") or ""; own = re.search(r"gesellschafter(?!sversamm)|inhaber", r, re.I); e = d2 or end
        base = {"from": x, "to": b, "from_date": d1, "to_date": e, "status": "ended" if e else "active", "basis": "source_states", "conf": c, "method": m, "ev": ev}
        if own: link(W, {**base, "type": "controls", "role": "Partner"}); st["partners"] += 1
        if not own or "," in r: link(W, {**base, "type": "officer_of", "role": role(re.sub(r"(?i)gesellschafter(in)?,? ?", "", r) if own else r)}); st["officers"] += 1; st["officers in office"] += not e
if not TEST and st["companies and foundations"] < 15000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
