"""itpa-v1: every company and body in which an Italian public body holds a share, with the exact share of each holder, the people those bodies have named to its board, and its yearly accounts: Enel, Eni, Leonardo, Poste, the State railways, the
city energy, water and transport companies, airports, motorways, trade fairs, research bodies. From the census of public holdings of the Ministry of Economy and Finance, two CSV files a year: https://www.de.mef.gov.it/it/attivita_istituzionali/partecipazioni_pubbliche/open_data_partecipazioni/
Licence, on the page of each file: "I dati possono essere riutilizzati liberamente secondo i termini della licenza CC-BY 4.0". The newest year is that of 31 December 2023, published in March 2026: everything is written as stated on that day, never as today's.
Kept: company, tax number, legal form, town, trade; holder and exact direct share; representative, post and dates; equity, profit, turnover, staff. Not kept: sex, pay, services entrusted, plans to sell; holdings held only through other companies (no share is given).
Prints counts only.   Usage: build_itpa.py [partecipazioni.csv rappresentanti.csv] [test]"""
import collections, csv, io, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import dated
import leibid, leinames
csv.field_size_limit(10**8); st = collections.Counter(); H = "https://www.de.mef.gov.it"; P0 = H + "/it/attivita_istituzionali/partecipazioni_pubbliche/open_data_partecipazioni/"
def text(b): return b.decode("cp1252", "replace") if isinstance(b, bytes) else b
def get(u): b = curl(u, 900); time.sleep(3); return b
if ARGS: RAW = [open(a, "rb").read() for a in ARGS[:2]]; Y = max(re.findall(r"20\d\d", os.path.basename(ARGS[0])) or ["2023"]); PAGE = {k: f"{P0}dati_{k}_{Y}.html" for k in ("partecipazioni", "rappresentanti")}
else:
    front = text(get(P0)); Y = max(set(re.findall(r"dati_partecipazioni_(20\d\d)\.html", front)) & set(re.findall(r"dati_rappresentanti_(20\d\d)\.html", front))); PAGE = {k: f"{P0}dati_{k}_{Y}.html" for k in ("partecipazioni", "rappresentanti")}; RAW = []
    for k in PAGE:
        page = text(get(PAGE[k])); f = re.findall(r'href="([^"]+/dati_[^"]+\.csv)"', page)
        if len(f) != 1 or not re.search(r"CC.?BY", page): raise SystemExit(f"{k}: one file under CC-BY is expected, found {len(f)}: nothing written")
        RAW.append(get(f[0] if f[0].startswith("http") else H + f[0]))
AS = f"{Y}-12-31"; C, O = "Partecipata ", "Società/Ente "
def rows(b, need):
    R = csv.DictReader(io.StringIO(text(b), newline=""), delimiter=";")
    if set(need) - set(R.fieldnames or []): raise SystemExit(f"columns have changed, nothing written: {sorted(set(need) - set(R.fieldnames or []))}")
    return R
def number(s):   # 11 digits with the right check digit: an organisation. 16 letters and digits would be a person: never kept
    n = re.sub(r"[^0-9A-Za-z]", "", s or "")
    if not re.fullmatch(r"\d{11}", n) or not int(n): return None
    return n if (10 - (sum(int(d) for d in n[0:10:2]) + sum(sum(divmod(int(d) * 2, 10)) for d in n[1:10:2])) % 10) % 10 == int(n[10]) else None
def tidy(s): return re.sub(r"\s*\([A-Z]{2}\)$", "", re.sub(r"\s+", " ", s)).strip(" '\"-")
def num(s):
    try: return float((s or "").strip().replace(",", "."))
    except ValueError: return None
def date(s): d = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", (s or "").strip()); return f"{d[3]}-{d[2]}-{d[1]}" if d and "1900" < d[3] < "2100" else None
town = lambda s: re.sub(r"\s*\([A-Z]{2}\)$", "", clean(s))
FORM = {"Società per azioni": "Joint-stock company", "Società a responsabilità limitata": "Limited company", "Società consortile a responsabilità limitata": "Consortium company, limited", "Società consortile per azioni": "Consortium company, joint-stock", "Consorzio": "Consortium", "Ente pubblico": "Public body", "Fondazione": "Foundation", "Società cooperativa": "Cooperative", "Associazione": "Association", "Azienda speciale": "Municipal enterprise", "Istituzione": "Institution"}
STATE = {"In liquidazione volontaria o scioglimento": "In voluntary liquidation or being wound up", "Soggetta a procedure concorsuali": "In insolvency proceedings", "Inattiva": "Inactive", "Sospesa": "Suspended", "Cessata": "Closed"}
CO, HOLD, FIG = {}, {}, collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
def company(n, name, form, place, since, state, more=()):
    if n not in CO: CO[n] = no({"name": tidy(name), "legal_form": FORM.get(form) or (form if form and "Altra" not in form else None), "city": town(place) or None, "founded": since if re.fullmatch(r"1[5-9]\d\d|20[0-2]\d", since or "") else None, "note": f"{STATE[state]}, as stated for {AS}" if state in STATE else None, **dict(more)})
BODY = {}
Q = "Quota partecipazione diretta (%)"
for r in rows(RAW[0], ("Amministrazione Codice Fiscale", "Amministrazione Denominazione", C + "Denominazione", C + "Codice Fiscale", C + "Forma Giuridica", C + "Stato Giuridico", Q, "Partecipazione ancora detenuta alla data di adozione del provvedimento", f"Fatturato {Y}")):
    st["rows of holdings"] += 1; n, a = number(r[C + "Codice Fiscale"]), number(r["Amministrazione Codice Fiscale"])
    if not n: st["left out: company without a valid Italian number"] += 1; continue
    company(n, r[C + "Denominazione"], r[C + "Forma Giuridica"], r[C + "Comune Sede"], r[C + "Anno di costituzione"], r[C + "Stato Giuridico"], {"industry": clean(r[C + "Divisione ATECO"]).capitalize() or None, "listed": True if r["Emittente Azioni Quotate"] == "SI" else None}.items())
    if a: BODY.setdefault(a, tidy(r["Amministrazione Denominazione"]))
    q = num(r[Q])
    if a and a != n and q and 0 < q <= 100: HOLD[a, n] = (q, r["Partecipazione ancora detenuta alla data di adozione del provvedimento"] == "NO")
    elif not q: st["left out: held only through another company, share not given"] += 1
    F = FIG[n]
    if r[C + "Bilancio di esercizio approvato"] == "SI" and r[C + "Tipo contabilità"].startswith("Contabilità economico"):
        for k, c in (("equity", "Patrimonio Netto - CO.E.P."), ("profit", "Risultato d'esercizio - CO.E.P."), ("employees", "Numero di addetti")):
            v = num(r[C + c]); v and F[int(Y)].setdefault(k, collections.Counter()).update([v])
    for y in range(int(Y) - 3, int(Y) + 1):
        if r.get(f"Partecipata bilancio di esercizio {y} approvato") != "SI": continue
        for k, c in (("turnover", f"Fatturato {y}"), ("profit", f"Risultato d'esercizio {y}")):
            v = num(r.get(c)); v and F[y].setdefault(k, collections.Counter()).update([v])
POST = [("Amministratore Unico", "Sole director"), ("Amministratore Delegato", "Chief executive"), ("Vicepresidente dell'organo amm", "Vice-chairman of the board"), ("Presidente dell'organo amm", "Chairman of the board"), ("Membro dell'organo amm", "Director"), ("Presidente dell'organo di contr", "Chairman of the board of statutory auditors"), ("Membro dell'organo di contr", "Statutory auditor"), ("Sindaco unico", "Sole statutory auditor"), ("Liquidatore", "Liquidator or special commissioner")]
SEAT = {}
for r in rows(RAW[1], ("Amministrazione Codice Fiscale", "Amministrazione Denominazione", O + "Codice Fiscale", "Rappresentante identificativo", "Rappresentante Cognome", "Rappresentante Nome", "Incarico Tipologia", "Incarico Data inizio", "Incarico Data fine")):
    st["rows of posts"] += 1; n, i = number(r[O + "Codice Fiscale"]), r["Rappresentante identificativo"].strip()
    if not n or not i: st["left out: post at a body without a valid Italian number"] += 1; continue
    role = next((e for p, e in POST if r["Incarico Tipologia"].startswith(p)), None)
    if not role: raise SystemExit(f"a kind of post this reader does not know, nothing written: {r['Incarico Tipologia'][:80]}")
    company(n, r["Società/ente in cui è nominato il rappresentante Denominazione"], r[O + "Forma Giuridica"], r[O + "Comune Sede"], r[O + "Anno di costituzione"], r[O + "Stato Giuridico"]); a, b = date(r["Incarico Data inizio"]), date(r["Incarico Data fine"])
    s = SEAT.setdefault((n, i, role), {"n": clean(f"{r['Rappresentante Nome']} {r['Rappresentante Cognome']}").title(), "l": r["Incarico Tipologia"], "a": None, "b": None, "by": set()}); s["by"].add(tidy(r["Amministrazione Denominazione"]).title())
    if a and a != f"{Y}-01-01": s["a"] = min(s["a"] or a, a)          # 1 January and 31 December of the year are how many bodies write "all year"
    if b and b != AS and b < "2099": s["b"] = max(s["b"] or b, b)
    elif b: s["open"] = True
st["companies and bodies"] = len(CO)
if not TEST and (len(CO) < 6000 or len(HOLD) < 25000 or len(SEAT) < 10000): raise SystemExit(f"too few: {dict(st)}: nothing written")
N = leinames.load({("IT", c["name"]) for c in CO.values()}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); same = lambda a, b: " ".join(norm(a or "")) == " ".join(norm(b or "")) != ""
W = writer("itpa-v1"); ev = {"src": "it-mef-holdings", "seen": DAY, "as_of": AS, "url": PAGE["partecipazioni"]}; ep = dict(ev, url=PAGE["rappresentanti"]); B = lambda n: company_bid("IT-CF", n)
for n in sorted(set(CO) | {a for a, _ in HOLD}):
    c = CO.get(n) or {"name": BODY[n], "legal_form": "Public body"}; b = B(n); W.put("entities", b, no({"bid": b, "kind": "company", "ids": [f"IT-CF:{n}"], "country": "IT", **c, "ev": ev})); W.put("ids", b, {"id": f"IT-CF:{n}", "bid": b, "method": "official_id"})
for n, c in sorted(CO.items()):   # many Italian LEI records carry the VAT number, which can differ from the tax number (Leonardo): there the name must be the only one in Italy AND the town the same. Equal numbers are joined by resolve.py
    h = N.find("IT", c["name"])
    if not h: continue
    lei = h[0]; _, _, city, reg = N.info[lei][:4]; reg = re.sub(r"\D", "", reg or "")
    if reg == n: st["LEI with the same number (resolve.py joins it)"] += 1; continue
    if not same(city, c.get("city")): st["LEI of the same name in another town, not joined"] += 1; continue
    st["joined to an LEI by unique name and town"] += 1; link(W, {"from": B(n), "to": of(lei), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .93, "method": "country+legal_name_unique", "ev": dict(ev, name=c["name"], home_name=N.info[lei][0])})
NM = lambda n: (CO.get(n) or {}).get("name") or BODY[n]
own = collections.Counter(); big = set()
for (a, n), (q, gone) in sorted(HOLD.items()):
    top = q >= 25; own[n] += q; big |= {n} if top else set(); st["shares of 25% or more" if top else "shares of less than 25%"] += 1; st["shares sold since, as the holder says"] += gone
    link(W, {"from": B(a), "to": B(n), "type": "controls" if top else "holds_shares", "role": "Shareholder", "share_pct": q if top else None, "pct": None if top else q, "as_of": AS, "status": "ended", **({} if gone else dated.owner(AS, NM(a), NM(n), q, "The census of public holdings of the Italian Ministry of Economy")), "basis": "source_states", "conf": .97, "method": "official_id", "ev": ev})
st["companies with a holder and exact share"] = len(own); st["companies with a holder of 25% or more"] = len(big); st["companies whose listed holders own 95% or more together"] = sum(v >= 95 for v in own.values())
P, named = {}, set()
for (n, i, role), s in sorted(SEAT.items()):
    x = person_bid(f"IT-MEF-REP:{i}")
    if i not in P: P[i] = 1; W.put("entities", x, {"bid": x, "kind": "person", "name": s["n"], "method": "official_id", "ev": ep})
    over = s["b"] and s["b"] < AS and not s.get("open"); st["posts that ended in the year" if over else "posts held at the end of the year"] += 1; st[role] += not over; named |= set() if over else {n}
    link(W, {"from": x, "to": B(n), "type": "officer_of", "role": role, "role_local": s["l"], "from_date": s["a"], "to_date": s["b"] if over else None, "term_ends": None if over else s["b"], "named_by": sorted(s["by"])[:3], "as_of": AS, "status": "ended" if over else dated.WORD, "basis": "source_states", "conf": .97, "method": "official_id", "ev": ep})
st["people"] = len(P); st["companies and bodies with a named person"] = len(named); st["with a holder and a named person"] = len(named & set(own))
for n, F in sorted(FIG.items()):
    for y, f in sorted(F.items()):
        v = {k: c.most_common(1)[0][0] for k, c in f.items() if c}   # several holders report the same company: the figure most of them give; a zero is left out, because the big listed companies are entered as zero
        if not any(v.get(k) for k in ("equity", "turnover", "profit")): continue
        st["yearly accounts"] += 1; b = B(n); W.put("links", b, {"from": b, "to": b, "type": "accounts", "status": "filed", "to_date": f"{y}-12-31", "scope": "the company alone", "currency": "EUR", "standing": "not_graded", "figures": {k: round(x) for k, x in v.items()}, "basis": "source_states", "conf": .9, "method": "official_id", "ev": ev})
W.close(dict(st))
