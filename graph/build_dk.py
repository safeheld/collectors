"""Denmark into the graph, from the Danish Business Authority. The full company register (CVR): every company and association with its status,
directors, board, liquidators and registered owners with their stakes, past and present; each person carries the register's own person number, so one
director is one person across all companies. Sole traders and estates are left out. The latest filed annual report adds the figures, the financial
standing and the companies it holds shares in. Prints counts only."""
import collections, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign, pycountry
from fin import link as standing, history
from resolve_keys import key
DAY = store.stored("src/reg/dk-cvr/") or time.strftime("%Y-%m-%d"); SRC = "dk-virk-accounts"; st = collections.Counter()
R = {}
for p in range(4):
    b = store.get(f"src/reg/dk/part-{p}.jl.gz")
    if not b: raise SystemExit(f"part {p} not read yet")
    for x in gzip.decompress(b).decode().split("\n"):
        if x: j = json.loads(x); R[j["cvr"]] = j
print("reports", len(R), flush=True)
HIST = {}   # earlier years of accounts, one line a company as registers/dk_accounts.py --company writes it; kept as text and opened only when its company is written. None saved yet: nothing changes
for o, _ in store.ls("src/reg/dk-history/"):
    for x in gzip.decompress(store.get(o)).decode().split("\n"):
        m = re.match(r'\{"cvr":"(\d+)"', x)
        if m: HIST[m[1]] = x
print("companies with earlier years", len(HIST), flush=True)
byname = collections.defaultdict(set)
for c, j in R.items():
    k = key("DK", j.get("name"))
    if k: byname[k].add(c)
REG = [(q, n) for q in range(5) for n in range(json.loads(store.get(f"src/reg/dk-cvr/{q}.meta.json") or b'{"files": 0}')["files"])]; FULL = {q for q, _ in REG} == set(range(5))
def register():
    for q, n in REG if FULL else []:
        for x in gzip.decompress(store.get(f"src/reg/dk-cvr/{q}-{n:03d}.jl.gz")).decode().split("\n"):
            if x: yield json.loads(x)
OUT = {"Enkeltmandsvirksomhed", "Personligt ejet Mindre Virksomhed", "Dødsbo", "Enhed under oprettelse i Erhvervsstyrelsen"}; PARTNERS = {"Interessentskab", "Partrederi"}
STAT = {"NORMAL": "active", "Aktiv": "active", "Fremtid": "not yet active", "UNDERKONKURS": "in bankruptcy", "UNDERFRIVILLIGLIKVIDATION": "in voluntary liquidation", "UNDERTVANGSOPLØSNING": "in compulsory dissolution", "UNDERREKONSTRUKTION": "in court-led restructuring", "UNDERREASSUMERING": "being restored to the register",
        "OPLØSTEFTERKONKURS": "dissolved after bankruptcy", "TVANGSOPLØST": "compulsorily dissolved", "OPLØSTEFTERFRIVILLIGLIKVIDATION": "dissolved after voluntary liquidation", "OPLØSTEFTERERKLÆRING": "dissolved by declaration", "OPLØSTEFTERFUSION": "dissolved after merger", "OPLØSTEFTERSPALTNING": "dissolved after demerger", "OPLØSTEFTERGRÆNSEOVERSKRIDENDEFUSION": "dissolved after merger", "OPLØST": "dissolved", "SLETTET": "removed from the register", "slettet": "removed from the register", "Slettet": "removed from the register", "OPLØSTEFTERGRÆNSEOVERSKRIDENDEHJEMSTEDSFLYTNING": "moved its registered office abroad", "Ophørt": "closed"}
KIND = {"Anpartsselskab": "Private limited company (ApS)", "Aktieselskab": "Public limited company (A/S)", "Interessentskab": "General partnership (I/S)", "Kommanditselskab": "Limited partnership (K/S)", "Partnerselskab": "Limited partnership company (P/S)", "Kommanditaktieselskab/Partnerselskab": "Limited partnership company (P/S)", "Forening": "Association", "Frivillig forening": "Voluntary association", "Erhvervsdrivende fond": "Commercial foundation", "Fonde og andre selvejende institutioner": "Foundation or self-governing institution", "Anden udenlandsk virksomhed": "Foreign business", "Iværksætterselskab": "Entrepreneurial company (IVS)",
        "Filial af udenlandsk aktieselskab, kommanditakties": "Branch of a foreign company", "Filial af udenlandsk anpartsselskab eller selskab": "Branch of a foreign company", "Andelsselskab (-forening)": "Cooperative", "Andelsselskab (-forening) med begrænset ansvar": "Cooperative with limited liability", "Statslig administrativ enhed": "State body", "Folkekirkelige Institutioner": "Church institution", "Partrederi": "Shipping partnership"}
ORGAN = {"Direktion": "Executive board", "Bestyrelse": "Board of directors", "Tilsynsråd": "Supervisory board", "Likvidator": "Liquidator", "Likvidator iht. vedtægt": "Liquidator", "Filialbestyrere": "Branch manager", "Daglig ledelse": "Day-to-day management", "Forretningsudvalg": "Management committee", "Ledelse": "Management", "RevisionsvirksomhedLedelse": "Management", "Administrator": "Administrator", "Styrelse": "Governing board", "Forretningsfører": "Business manager", "Repræsentantskab": "Board of representatives", "Repræsentanter": "Representative", "Interessenter": "Partner, fully liable", "Komplementarer": "General partner", "Komplementar": "General partner", "Generalagent": "General agent", "Tegningsberettigede": "Authorised signatory"}
FUNC = {"FORMAND": "Chair", "NÆSTFORMAND": "Deputy chair", "ADM. DIR.": "Chief executive", "ADM. DIR": "Chief executive", "SUPPLEANT": "Alternate board member", "PERSONLIG_SUPPLEANT": "Alternate board member", "ØKONOMIDIREKTØR": "Finance director"}
STAKE = [(.05, "5-to-10"), (.1, "10-to-15"), (.15, "15-to-20"), (.2, "20-to-25"), (.25, "25-to-33"), (.3333, "33-to-50"), (.5, "50-to-67"), (.6667, "67-to-90"), (.9, "90-to-100"), (1.0, "100%")]   # the register records stakes in these steps
LEFT = set(); LIVE = {}
for x in register():
    if x["f"] in OUT or not x["n"] or x["f"] in PARTNERS and x["e"]: LEFT.add(x["cvr"]); continue
    LIVE[x["cvr"]] = not x["e"]
    if not x["e"]:
        k = key("DK", x["n"])
        if k: byname[k].add(x["cvr"])
print("full register", FULL, "kept", len(LIVE), "left out", len(LEFT), flush=True)
FORM = [(r"\b(APS|ANPARTSSELSKAB)\b", "Private limited company (ApS)"), (r"\b(A ?/? ?S|AKTIESELSKAB)\b", "Public limited company (A/S)"), (r"\b(P ?/? ?S|PARTNERSELSKAB)\b", "Limited partnership company (P/S)"), (r"\b(K ?/? ?S|KOMMANDITSELSKAB)\b", "Limited partnership (K/S)"), (r"\b(I ?/? ?S|INTERESSENTSKAB)\b", "General partnership (I/S)"), (r"\b(IVS)\b", "Entrepreneurial company (IVS)"),
        (r"\b(AMBA|A M B A|ANDELSSELSKAB)\b", "Cooperative with limited liability"), (r"\bFOND(EN)?\b", "Foundation"), (r"\b(SE)\b$", "European company")]
CT = {"DANMARK": "DK", "SVERIGE": "SE", "NORGE": "NO", "TYSKLAND": "DE", "ENGLAND": "GB", "STORBRITANNIEN": "GB", "UK": "GB", "HOLLAND": "NL", "NEDERLANDENE": "NL", "FRANKRIG": "FR", "SPANIEN": "ES", "ITALIEN": "IT", "POLEN": "PL", "USA": "US", "KINA": "CN", "FINLAND": "FI", "ISLAND": "IS", "FÆRØERNE": "FO", "GRØNLAND": "GL", "SCHWEIZ": "CH", "ØSTRIG": "AT", "BELGIEN": "BE", "IRLAND": "IE", "TJEKKIET": "CZ", "UNGARN": "HU", "RUMÆNIEN": "RO", "LITAUEN": "LT", "LETLAND": "LV", "ESTLAND": "EE", "INDIEN": "IN", "TYRKIET": "TR", "GRÆKENLAND": "GR", "KROATIEN": "HR", "BULGARIEN": "BG", "UKRAINE": "UA", "RUSLAND": "RU", "SYDAFRIKA": "ZA", "AUSTRALIEN": "AU", "BRASILIEN": "BR", "HONGKONG": "HK", "DUBAI": "AE", "LUXEMBOURG": "LU", "SLOVAKIET": "SK"}
def land(o):   # the country in "Oslo, Norge", "Hamburg, Germany"; a Danish town alone is Denmark
    if not o: return None
    for w in reversed(re.split(r"[,/()\-]", o)):
        w = w.strip().upper().strip(". ")
        if w in CT: return CT[w]
        if len(w) >= 4:
            try: return pycountry.countries.lookup(w).alpha_2
            except LookupError: pass
    return None
TOWNS = {(j.get("city") or "").strip().upper() for j in R.values()} | {(j.get("office") or "").strip().upper() for j in R.values()}
W = Writer("dk-v1", ["entities", "ids", "links"]); W.allow_shrink = FULL; no = lambda r: {k: v for k, v in r.items() if v not in (None, "", [])}
def put(l):
    l = no(l); W.put("links", l["from"], l)
    if shard(l["to"]) != shard(l["from"]): W.put("links", l["to"], l)
def pct(x):
    m = re.search(r"\d+(?:[.,]\d+)?", x or "")
    if not m: return None
    v = float(m.group(0).replace(",", ".")); v = v * 100 if v <= 1 else v; return round(v, 2) if 0 < v <= 100 else None
def span(g, kind):   # the period a role or stake covers: open if any part of it is open
    A = [a for a in g["a"] if a[0] == kind and a[1]]
    if not A: return None
    o = [a for a in A if not a[3]]; z = max(o or A, key=lambda a: a[2] or ""); return z[1], min((a[2] for a in A if a[2]), default=None), None if o else z[3]
for x in register():
    c = x["cvr"]
    if c in LEFT: continue
    b = company_bid("DK-CVR", c); nm = " ".join(x["n"].split()); a = x["a"] or {}; j = R.get(c) or {}; url = f"https://datacvr.virk.dk/enhed/virksomhed/{c}"; ev = {"src": "dk-cvr", "seen": DAY, "url": url}; act = [r for r in x["r"] if any(g["h"] == "REVISION" and (span(g, "FUNKTION") or (0, 0, 1))[2] is None for g in r["r"])]
    status = STAT.get(x["s"]) or ("closed" if x["e"] else "active"); st["unknown_status"] += x["s"] not in STAT
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "names": [y for y in x["b"] if y][:6], "ids": [f"DK-CVR:{c}"], "country": "DK", "legal_form": KIND.get(x["f"], x["f"]), "status": status, "founded": x["d"], "closed": x["e"], "address": None if x["f"] in PARTNERS else a.get("s") or a.get("f"), "city": a.get("c"), "postcode": str(a["z"]) if a.get("z") else None,
                                  "activity": (j.get("activity") or x["i"] or "")[:200] or None, "website": x["w"], "auditor": act[0]["n"] if act else j.get("auditor"), "no_marketing": True if x["p"] else None, "ev": ev}))
    W.put("ids", b, {"id": f"DK-CVR:{c}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["companies_active"] += not x["e"]
    for r in x["r"]:
        n = " ".join(r["n"].split()); made = False; person = r["t"] == "PERSON" or r["t"] == "ANDEN_DELTAGER" and any(g["h"] == "LEDELSESORGAN" and g["n"] in ("Direktion", "Bestyrelse", "Tilsynsråd") for g in r["r"])   # only a person may sit on a Danish board
        for g in r["r"]:
            own = g["h"] == "REGISTER" and g["n"] == "EJERREGISTER"
            if own: s = span(g, "EJERANDEL_PROCENT")
            elif g["n"] in ORGAN or g["h"] == "LEDELSESORGAN" or g["h"] == "HOVEDSELSKAB" or g["h"] == "HVIDVASK": s = span(g, "FUNKTION")
            else: continue   # founders and auditors are not owners or managers
            if not s: st["no_period"] += 1; continue
            v, d0, d1 = s; d1 = d1 or x["e"]
            if d1 and not x["e"] and d1 < "2010": st["old_roles_left_out"] += 1; continue
            if person: y, m, cf = person_bid(f"DK-ENHED:{r['i']}"), "official_id", 1.0
            elif r["t"] == "VIRKSOMHED" and re.match(r"\d{8}$", str(r["k"] or "")):
                y, m, cf = company_bid("DK-CVR", str(r["k"])), "official_id", 1.0
                if str(r["k"]) in LEFT: st["owner_is_sole_trader"] += 1; continue
            else: y, m, cf = foreign.bid(r["l"] if r["l"] and len(r["l"]) == 2 else None, None, n)[0], "name", 0.6
            if y == b: continue
            if not made:
                made = True
                if person: W.put("entities", y, no({"bid": y, "kind": "person", "name": n, "country": r["l"], "method": m}))
                elif m == "name": W.put("entities", y, no({"bid": y, "kind": "company", "name": n, "country": r["l"], "identity": "unresolved", "ev": ev}))
            l = {"from": y, "to": b, "from_date": d0, "to_date": d1, "status": "ended" if d1 else "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev}
            if own:
                try: q = float(v)
                except ValueError: st["stake_not_readable"] += 1; continue
                vs = span(g, "EJERANDEL_STEMMERET_PROCENT"); step = lambda z: next((w for lo, w in reversed(STAKE) if z >= lo - 1e-6), None)
                try: vq = float(vs[0]) if vs and bool(vs[2]) == bool(s[2]) else 0
                except ValueError: vq = 0
                band, votes = step(q), step(vq)   # votes are kept apart from shares: a founder's foundation often holds few shares and most votes
                if not band and not votes: st["stake_below_5"] += 1; continue
                l.update(no({"type": "controls" if max(q, vq) >= .25 else "holds_shares", "share_band": band or "0-to-5", "votes_band": votes})); st["votes_above_shares"] += vq > q + 1e-6; st["owners"] += 1; st["owners_current"] += not d1; st["owner_" + ("person" if person else "company")] += 1
            elif g["h"] == "HVIDVASK":
                if v != "Reel ejer": continue
                l["type"] = "beneficial_owner_of"; st["beneficial_owners"] += 1
            elif g["h"] == "HOVEDSELSKAB": l["type"] = "branch_parent_of"; st["branches"] += 1
            else: l.update({"type": "officer_of", "role": FUNC.get(v.strip().upper()) or ORGAN.get(g["n"]) or "Management"}); st["officers"] += 1; st["officers_current"] += not d1
            put(l)
for c, j in R.items():
    if FULL and c in LEFT: st["accounts_of_left_out"] += 1; continue
    full = c in LIVE; b = company_bid("DK-CVR", c); nm = " ".join((j.get("name") or "").split()); up = " ".join(norm(nm)); ev = {"src": SRC, "seen": j.get("filed") or DAY, "url": f"https://datacvr.virk.dk/enhed/virksomhed/{c}"}
    if not nm: st["no_name"] += 1; continue
    a = " ".join(x for x in (j.get("street"), j.get("house")) if x)
    if not full: W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"DK-CVR:{c}"], "country": "DK", "legal_form": next((f for p, f in FORM if re.search(p, up)), None), "founded": j.get("founded") if re.match(r"\d{4}-\d\d-\d\d$", j.get("founded") or "") else None,
                                  "address": a or None, "city": (j.get("city") or j.get("office") or "").strip() or None, "postcode": j.get("postcode"), "activity": (j.get("activity") or "")[:200] or None, "auditor": j.get("auditor"), "ev": ev}))
    if not full: W.put("ids", b, {"id": f"DK-CVR:{c}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["from_accounts_only"] += 1
    q = {"d": j.get("end"), "ccy": j.get("ccy"), "cur": j.get("cur") or {}, "prev": j.get("prev") or {}, "going_concern_doubt": bool(j.get("doubt"))}
    for k in ("creditors_within_one_year", "creditors_after_one_year"):
        for d in (q["cur"], q["prev"]):
            if k in d: d[k] = abs(d[k])
    l = standing(b, q, SRC, ev["url"], j.get("filed") or DAY)
    if l and c in HIST: l = history(l, json.loads(HIST[c])["years"]); st["accounts_with_earlier_years"] += "history" in l
    if l: W.put("links", b, l); st["accounts"] += 1; st["standing_" + l["standing"]] += 1
    for who, role in () if full else (("x", "Executive board"), ("s", "Supervisory board")):
        for n in (j.get(who) or [])[:20]:
            n = re.sub(r"\s*\(.*?\)", "", n).strip(); w = norm(n)
            if len(w) < 2 or any(ch.isdigit() for ch in n): st["person_not_readable"] += 1; continue
            x = person_bid(f"DK-PERSON-LOCAL:{c}|{' '.join(w)}"); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "country": "DK", "method": "unresolved_local"})
            put({"from": x, "to": b, "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev}); st["directors"] += 1
    for h in j.get("rel") or []:
        n = " ".join(h["n"].split()); s = pct(h.get("p")); k = key("DK", n); o = (h.get("o") or "").strip(); cc = land(o) or ("DK" if o.upper() in TOWNS else None)
        if not n or len(norm(n)) < 1 or key("DK", nm) == k: continue
        t = re.sub(r"\D", "", h.get("c") or ""); hit = byname.get(k) or set()
        if len(t) == 8 and (t in R or t in LIVE): y, m, cf = company_bid("DK-CVR", t), "official_id", 1.0
        elif len(hit) == 1 and cc in (None, "DK"): y, m, cf = company_bid("DK-CVR", next(iter(hit))), "country+unique_legal_name", 0.9
        else:
            y, m, cf = foreign.bid(cc, None, n)[0], "name", 0.6; W.put("entities", y, no({"bid": y, "kind": "company", "name": n, "country": cc, "city": o or None, "identity": "unresolved", "ev": ev}))
        if y == b: continue
        put({"from": b, "to": y, "type": "controls" if s is None or s >= 25 else "holds_shares", "share_pct": s, "pct": s if s is not None and s < 25 else None, "relation": h.get("t"), "status": "active", "as_of": j.get("end"), "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["holdings"] += 1; st["holdings_matched" if m != "name" else "holdings_named_only"] += 1; st["holdings_with_stake"] += s is not None
print("denmark", dict(st), flush=True); W.close(dict(st))
