"""escat-v1: the companies, consortia, foundations and agencies the government of Catalonia owns or takes part in (its broadcaster, railways, water, health, finance and investment companies), with every holder and exact share, their administrators and the members of their governing bodies:
the public-sector register of the Generalitat, four open tables renewed as it changes: https://analisi.transparenciacatalunya.cat (gr39-ik6u, ex6p-6zmp, nmgt-rq9t, auai-ppkn).
Licence: Llicència oberta d'ús d'informació - Catalunya: reuse, distribution and derived works, "per a tot el món i sense cap limitació temporal", for "productes o serveis d'informació amb valor afegit"; name the source and its date (https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies).
The register exists, in its own words, to "garantir la publicitat de les dades inscrites".
Personal identity numbers stand in one column of the administrators' table: that column is NEVER asked for where the member is a person. Not kept either: addresses, telephone, e-mail.
A percentage is a share of the capital only where the register says so; elsewhere it is votes in the governing body and is written as that.   Prints counts only.   Usage: build_escat.py [test]"""
import collections, json, os, re, sys, time, urllib.parse as up
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from legalname import legal; from whoiswhat import firm as firmlike
st = collections.Counter(); H = "https://analisi.transparenciacatalunya.cat"; NAMES = "cognoms_representant_p_jur_dica,nom_representant_p_jur_dica,denominaci_social,c_rrec_en_l_rgan_de_govern_superior,data_inici_de_vig_ncia,data_final_de_vig_ncia,rgan_que_designa,n_mero_de_registre"
def get(i, q):
    time.sleep(1.2); d = json.loads(curl(f"{H}/resource/{i}.json?{up.quote(q, safe='=&$,')}&$limit=50000", 120))
    if not isinstance(d, list) or not d: raise SystemExit(f"{i} did not answer as expected, nothing written: {str(d)[:200]}")
    return d
GEN = get("gr39-ik6u", "$select=denominaci,n_mero_de_registre,marca_o_acr_nim,naturalesa_jur_dica,nif,mesura_de_la_participaci,funcions_objecte,localitat,web,estat_registral"); PART = get("ex6p-6zmp", "$select=n_mero_de_registre,denominaci_part_cip_agregat,percentatge_participaci,categoritzaci_part_cip")
ADM = get("nmgt-rq9t", f"$select={NAMES},qualificador,cognoms_representant as sn,nom_representant as fn"); REP = get("auai-ppkn", f"$select={NAMES},qualificador_de_persona_f_sica_jur_dica_o_vacant as qualificador,cognoms as sn,nom as fn")   # no identity numbers: the column is not named here
cif = lambda s: (lambda n: n if re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", n) else None)(re.sub(r"[^0-9A-Z]", "", (s or "").upper()))
FORM = {"Societat mercantil": "Company", "Fundació": "Foundation", "Consorci": "Consortium of public bodies"}; day = lambda s: s[:10] if s and s[:4].isdigit() and "1900" < s[:4] < "2100" else None; key = lambda s: " ".join(norm(re.sub(r"\([^)]*\)", " ", s)))
ORG = {r["n_mero_de_registre"]: r for r in GEN}; BYNAME = {key(r["denominaci"]): r["n_mero_de_registre"] for r in GEN}; st["entities"] = len(ORG)
if not TEST and (len(ORG) < 350 or len(ADM) < 900 or len(REP) < 2800): raise SystemExit(f"too few: {dict(st)}, {len(ADM)}, {len(REP)}: nothing written")
VAGUE = re.compile(r"(?i)\baltres?\b|persones f[íi]siques|persones jur[íi]diques|patrons? |institucions i empreses|membres|representants|socis|accionistes|entitats (?:de|del|que|sense)|empreses (?:de|del|que)|diversos|autocartera|vocals?|designa|independents|experts")
names = {r["denominaci"] for r in GEN} | {r.get("denominaci_part_cip_agregat", "") for r in PART} | {r["denominaci_social"] for r in ADM + REP if r.get("denominaci_social")}
N = leinames.load({("ES", re.sub(r"\s*\([^)]*\)", "", n)) for n in names if n}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("escat-v1"); seen = set(); EV = {"src": "es-cat-public-sector", "seen": DAY, "as_of": DAY}; link_to = lambda i: dict(EV, url=f"{H}/d/{i}")
def firm(name, ev):   # one of the register's own entities, else a Spanish company with an LEI, else the name as written
    if key(name) in BYNAME: return BID[BYNAME[key(name)]], "official_id", .98
    n = clean(re.sub(r"\s*\([^)]*\)", "", name)); h = N.find("ES", n)
    if h: st["holders and members joined to an LEI"] += 1; return of(h[0]), "country+legal_name_unique", h[2]
    b = foreign.bid("ES", None, n)[0]
    if b not in seen: seen.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": n, "country": "ES", "identity": "unresolved", "ev": ev})
    return b, "country+name", .8
BID = {}
for k, r in sorted(ORG.items()):
    n = cif(r.get("nif")); BID[k] = b = company_bid("ES-NIF", n) if n else foreign.bid("ES", None, r["denominaci"])[0]; ev = link_to("gr39-ik6u"); st["entities with a tax number"] += bool(n); st[FORM.get(r.get("naturalesa_jur_dica"), "Public agency or body")] += 1
    if b in seen: continue
    seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": clean(r["denominaci"]), "trade_name": clean(r.get("marca_o_acr_nim")) or None, "ids": [f"ES-NIF:{n}"] if n else None, "country": "ES", "region": "Catalonia", "city": clean(r.get("localitat")) or None, "legal_form": FORM.get(r.get("naturalesa_jur_dica"), "Public agency or body"), "website": re.sub(r"^https?://", "", clean(r.get("web")).lower()).rstrip("/") or None, "business": clean(r.get("funcions_objecte"))[:300] or None, "identity": None if n else "unresolved", "ev": ev}))
    if n: W.put("ids", b, {"id": f"ES-NIF:{n}", "bid": b, "method": "official_id"})
    h = N.find("ES", re.sub(r"\s*\([^)]*\)", "", r["denominaci"]))
    if h and h[0] and re.sub(r"\W", "", N.info[h[0]][3] or "") != n: st["entities tied to an LEI by a unique name"] += 1; link(W, {"from": b, "to": of(h[0]), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .93, "method": "country+legal_name_unique", "ev": ev})
held = set()
for r in PART:
    k, n, q = r["n_mero_de_registre"], clean(r.get("denominaci_part_cip_agregat")), float(r.get("percentatge_participaci") or 0)
    if k not in ORG or not n or not 0 < q <= 100: st["shares left out: none stated"] += 1; continue
    if VAGUE.search(n) or r.get("categoritzaci_part_cip") == "SECTOR PRIVAT" and not (firmlike(n) or legal("ES", n)[1]) and key(n) not in BYNAME: st["shares left out: a group of holders, or a private name that is not a firm's"] += 1; continue
    cap = ORG[k].get("mesura_de_la_participaci") == "Participació en el capital social"; big = q >= 25
    if not cap and not big: st["votes of less than 25%, left out"] += 1; continue
    ev = link_to("ex6p-6zmp"); x, how, sure = firm(n, ev)
    if x == BID[k]: continue
    st["shares of the capital" if cap else "votes of 25% or more in a governing body"] += 1; st["shares of the capital, 25% or more"] += cap and big; held.add(k)
    link(W, no({"from": x, "to": BID[k], "type": "controls" if big else "holds_shares", "role": "Shareholder" if cap else "Holds votes in the governing body", "share_pct": q if big else None, "pct": None if big else q, "share_of": None if cap else "votes", "as_of": DAY, "status": "active", "basis": "source_states", "conf": min(sure, .97), "method": how, "ev": ev}))
POST = [(r"president/a - conseller|^\d*-?president|^president", "Chairman"), (r"vicepresident", "Vice-chairman"), (r"vicesecret", "Deputy secretary"), (r"conseller/a deleg", "Chief executive"), (r"conseller/a secret", "Director and secretary"), (r"secret", "Secretary"), (r"administrador/a [úu]nic", "Sole director"), (r"administrador", "Director"), (r"conseller|vocal|membre", "Director"), (r"patr", "Trustee"), (r"liquidador", "Liquidator"), (r"director|gerent", "Managing director")]
named = set(); done = set()
for src, L in (("nmgt-rq9t", ADM), ("auai-ppkn", REP)):
    for r in L:
        k = r["n_mero_de_registre"]; ev = link_to(src); t = clean(re.sub(r"^\d+-", "", r.get("c_rrec_en_l_rgan_de_govern_superior") or "")); a, z = day(r.get("data_inici_de_vig_ncia")), day(r.get("data_final_de_vig_ncia"))
        if k not in ORG: continue
        role = next((e for p, e in POST if re.search(p, t.lower())), "Member of the governing body"); person = clean(f"{r.get('fn') or ''} {r.get('sn') or ''}") or None; body = clean(r.get("denominaci_social")) or None; behind = clean(f"{r.get('nom_representant_p_jur_dica') or ''} {r.get('cognoms_representant_p_jur_dica') or ''}") or None
        if person and not person_name(person): person = None
        if not person and not body: st["seats without a name"] += 1; continue
        over = bool(z and z < DAY); base = {"to": BID[k], "type": "officer_of", "role_local": t or None, "from_date": a, "to_date": z if over else None, "term_ends": None if over else z, "named_by": clean(r.get("rgan_que_designa")) or None, "as_of": DAY, "status": "ended" if over else "active", "basis": "source_states", "ev": ev}
        def man(n):
            x = person_bid(f"ES-CAT-LOCAL:{k}|{key(n)}")
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev}); st["people"] += 1
            return x
        for x, how, sure, rl in ([(man(person), "unresolved_local", .95, role)] if person else [(*firm(body, ev), role)] + ([(man(behind), "unresolved_local", .95, f"Represents {body} on the board")] if behind and person_name(behind) else [])):
            if x == BID[k] or (x, k, rl, a) in done: continue
            done.add((x, k, rl, a)); st["posts whose term has run out" if over else "posts today"] += 1; named |= set() if over else {k}; link(W, no(dict(base, **{"from": x, "role": rl, "method": how, "conf": sure})))
st["entities with a named holder"] = len(held); st["entities with a named person or member today"] = len(named); W.close(dict(st))
