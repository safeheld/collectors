"""Who runs and who owns Swiss companies, from the commercial register entries collected by registers/swiss_gazette.py: each company's entries are read in order of date, so a person who
left is shown as gone and a new role replaces the old one. Partners of a GmbH, Sàrl or Sagl carry their share of the capital. Also bankruptcies, liquidations, mergers, earlier names,
and the companies removed from the register since 2018. Layer chg-v1. Prints counts only."""
import collections, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
seen, st = time.strftime("%Y-%m-%d"), collections.Counter()
EN = [(r"liquidat", "Liquidator"), (r"revisionsstelle|organe de révision|ufficio di revisione", "Auditor"), (r"gesellschafter(?:in)? und (?:vorsitzende\w* der geschäftsführung)|associée?[- ](?:et )?(?:président\w* des gérants)", "Partner and chair of the management"), (r"gesellschafter\w* und geschäftsführer|associée?s?[- ](?:et )?gérant|soci[oa] e gerente|soci[oa] gerente", "Partner and managing director"),
      (r"präsident\w*.*verwaltungsrat|président\w*.*conseil d'administration|^administrat(?:eur|rice),? président|presidente.*consiglio d'amministrazione|^président\w*$|^presidente$", "Chair of the board"), (r"vizepräsident|vice-président|vicepresident|vice-president", "Deputy chair"), (r"delegiert\w*.*verwaltungsrat|délégué", "Managing director on the board"), (r"mitglied des verwaltungsrat|administrat(?:eur|rice)|membre du conseil d'administration|membro del consiglio d'amministrazione|amministrat", "Director"),
      (r"stiftungsrat|conseil de fondation|consiglio di fondazione", "Trustee"), (r"vorstand|comité|comitato", "Committee member"), (r"vorsitzende\w* der geschäftsführung|président\w* des gérants", "Chair of the management"), (r"geschäftsführer|gérant|gerente", "Managing director"), (r"mitglied der (?:geschäftsleitung|direktion)|direkt|direct|dirett", "Executive"), (r"gesellschafter|associé|soci[oa]\b", "Partner"), (r"inhaber|titulaire|titolare", "Owner"), (r"zweigniederlassung|succursale", "Branch manager"), (r"präsident", "Chair"), (r"kassier|caissier|cassiere", "Treasurer"), (r"sekretär|secrétaire|segretari", "Secretary"), (r"mitglied|membre|membro", "Member of the governing body")]
EN = [(re.compile(a, re.I), b) for a, b in EN]
def role(p):
    r = p.get("r") or ""
    for rx, e in EN:
        if rx.search(r): return e
    return "Authorised signatory" if p.get("s") and not re.search(r"ohne|sans|senza", p["s"]) else "Officer"
uid = lambda u: re.sub(r"[^A-Z0-9]", "", str(u).upper())
who = lambda p: uid(p["u"]) if p.get("u") else " ".join(sorted(norm(p["n"])))
H = collections.defaultdict(list)
for k, _ in store.ls("src/ch-gazette/"):
    for x in gzip.decompress(store.get(k)).decode().split("\n"):
        if x:
            o = json.loads(x)
            if o.get("u"): H[uid(o["u"])].append(o); st["entries"] += 1
            else: st["entry_without_number"] += 1
W = Writer("chg-v1", ["entities", "ids", "links"]); W.allow_shrink = True
def both(l): W.put("links", l["from"], l); l["to"] != l["from"] and W.put("links", l["to"], l)
page = lambda o: f"https://www.shab.ch/#!/search/publications/detail/{o['i']}"
for u, L in H.items():
    L.sort(key=lambda o: (o["d"], o["i"])); b = company_bid("CH-UID", u); now, gone_, was, cap, ep, E = {}, {}, [], None, None, []; last = L[-1]; st["companies"] += 1
    for o in L:
        cap = o.get("cap") or cap
        if o.get("was"): was.append(o["was"])
        for p in o.get("out", ()):
            q = who(p); x = now.pop(q, None); gone_[q] = {**(x or p), "to": o["d"], "o": o}
        for p in o.get("in", ()):
            q = who(p); x = now.get(q); now[q] = {**p, "since": (x or {}).get("since") or (None if p.get("b") else o["d"]), "o": o, **({"q": x["q"], "v": x["v"]} if x and "q" in x and "q" not in p else {})}; gone_.pop(q, None)
        for e in o.get("e", ()):
            t = {"bankruptcy_opened": "insolvency_proceeding", "debt_moratorium": "court_reorganisation"}.get(e) or ("solvent_liquidation" if e == "liquidation" and not {"bankruptcy_opened", "bankruptcy_closed", "bankruptcy_lifted"} & set(o["e"]) and "merger" not in o["e"] else None)
            if t and (not ep or ep["event"] != t or ep["status"] == "ended"):
                if ep and ep["status"] == "active" and t == "solvent_liquidation": continue
                ep = {"from": b, "to": b, "type": "event", "event": t, "from_date": o["d"], "to_date": None, "status": "active", "outcome": None, "notices": 1, "basis": "source_states", "ev": {"src": "ch-shab", "url": page(o), "seen": seen}}; E.append(ep); st["event_" + t] += 1
            elif e in ("bankruptcy_closed", "bankruptcy_lifted") and ep and ep["event"] == "insolvency_proceeding" and ep["status"] == "active": ep.update(status="ended", to_date=o["d"], outcome="lifted by the court" if e == "bankruptcy_lifted" else "closed")
        if o.get("m") and o["k"] == "removed":
            t = company_bid("CH-UID", uid(o["m"][0])); both({"from": b, "to": t, "type": "succeeded_by", "how": "merged", "from_date": o["d"], "basis": "source_states", "conf": 1, "method": "official_id", "ev": {"src": "ch-shab", "url": page(o), "seen": seen}}); st["mergers"] += 1
    for ep in E: W.put("links", b, ep)
    if last["k"] == "removed":
        W.put("entities", b, {"bid": b, "kind": "company", "name": last.get("n"), "ids": [f"CH-UID:{u}"], "country": "CH", "status": "removed from the register", "ended": last["d"], "city": last.get("seat"), "former_names": [x for x in dict.fromkeys(was) if x != last.get("n")][:6], "ev": {"src": "ch-shab", "url": page(last), "seen": seen}}); W.put("ids", b, {"id": f"CH-UID:{u}", "bid": b, "method": "official_id"}); st["removed_companies"] += 1
    elif was: W.put("entities", b, {"bid": b, "kind": "company", "name": last.get("n"), "ids": [f"CH-UID:{u}"], "country": "CH", "former_names": [x for x in dict.fromkeys(was) if x != last.get("n")][:6], "ev": {"src": "ch-shab", "url": page(last), "seen": seen}}); st["renamed"] += 1
    whole = cap or sum(p["q"] * p["v"] for p in now.values() if p.get("q") and p.get("v")) or None
    for G, live in ((now, True), (gone_, False)):
        for q, p in G.items():
            if p.get("u"): pb = company_bid("CH-UID", uid(p["u"]))
            else: pb = person_bid(f"CH-PERSON-LOCAL:{u}|{q}"); W.put("entities", pb, {"bid": pb, "kind": "person", "name": p["n"], "country": "CH", "method": "unresolved_local"})
            share = round(100 * p["q"] * p["v"] / whole, 1) if live and whole and p.get("q") and p.get("v") else None; r = role(p)
            ev = {"src": "ch-shab", "url": page(p["o"]), "seen": seen}
            both({"from": pb, "to": b, "type": "officer_of", "role": r, "role_local": p.get("r"), "signs": p.get("s"), "status": "active" if live else "ended", "from_date": p.get("since"), **({} if live else {"to_date": p["to"]}), "basis": "source_states", "ev": ev}); st["officers" if live else "officers_left"] += 1
            if share and 0 < share <= 100.5: both({"from": pb, "to": b, "type": "controls", "role": "Partner", "share_pct": min(share, 100), "status": "active", "from_date": p.get("since"), "basis": "source_states", "ev": ev}); st["owners"] += 1
print("ch gazette", dict(st), flush=True); W.close(dict(st))
