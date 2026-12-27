"""escatngo-v1: every association, foundation, federation and professional body registered in Catalonia, where its tax number is given (37,622 of 91,225 on 27 December 2026), and, only when asked for, the trustees of the foundations: the register of legal entities of the Department of Justice, renewed daily:
https://analisi.transparenciacatalunya.cat (y6fz-g3ff entities, i46c-ebpp governing bodies).
Licence: Llicència oberta d'ús d'informació - Catalunya (https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies): reuse and derived works for the whole world without limit of time, source and date named. It asks that a purpose be stated for the reuse of personal data, and this register states none: hence the word `trustees`, for the lawyer.
Kept: name, kind, tax number, town, day of registration, field, website. NOT kept: address (often the chairman's home), telephone, e-mail, founders, links with a party.
People: never those of associations, federations or religious bodies, whose boards would show a person's religion, politics or health; of foundations only with the word `trustees`, and not where the name or field points to one of these.
The register also gives yearly accounts (tjhe-8syr): NOT read, because its amounts have lost the decimal point and the last zero (109,131,967.20 is written 1091319672), so their size cannot be trusted.   Prints counts only.   Usage: build_escatngo.py [trustees] [test]"""
import collections, json, os, re, sys, time, urllib.parse as up
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import leibid, leinames
st = collections.Counter(); H = "https://analisi.transparenciacatalunya.cat"; WHO = "trustees" in ARGS
def get(i, q):
    time.sleep(1.2); d = json.loads(curl(f"{H}/resource/{i}.json?{up.quote(q, safe='=&$,')}", 300))
    if not isinstance(d, list): raise SystemExit(f"{i} did not answer as expected, nothing written: {str(d)[:200]}")
    return d
cif = lambda s: (lambda n: n if re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", n) and not n[1:8] == "0000000" else None)(re.sub(r"[^0-9A-Z]", "", (s or "").upper()))
KIND = {"Associació": "Association", "Fundació": "Foundation", "Associació estatal": "Association", "Federació": "Federation of associations", "Col·legi professional": "Professional body", "Delegació associació": "Branch of an association", "Entitat religiosa": "Religious body", "Delegació fundació": "Branch of a foundation", "Delegació associació estrangera": "Branch of a foreign association", "Delegació fundació estrangera": "Branch of a foreign foundation", "Consell col·legis": "Council of professional bodies", "Acadèmia": "Academy", "Federació estatal": "Federation of associations"}
FIELD = {"Cultura": "Culture", "Cultural": "Culture", "Foment i defensa dels drets cívics, socials i de la persona": "Civic, social and personal rights", "Interessos de sectors econòmics, geogràfics o professionals": "Interests of trades, professions or places", "Ensenyament, formació i investigació": "Education, training and research", "Ordenació de l'espai, ecologia i habitatge": "Planning, environment and housing", "Assistència social": "Social care", "Assistència Social": "Social care", "Assistencial": "Care", "Salut": "Health", "Docent": "Education", "Fins Científics": "Science"}
E, off = [], 0
while True:
    d = get("y6fz-g3ff", f"$select=id_entitat,tipus_entitat,cif,nom_entitat,num_inscripcio,data_inscripcio,nom_poblacio,classificacio_general,pagina_web,estat&$order=id_entitat&$limit=50000&$offset={off}"); E += d; off += 50000
    if len(d) < 50000: break
st["rows"] = len(E); W = writer("escatngo-v1"); G = {}; FND = {}; SECRET = re.compile(r"(?i)relig|esgl[eé]s|iglesia|parr[oò]qui|cat[oò]lic|crist|evang|isl[aà]m|musulm|jue[uv]|jud[ií]|bisbat|di[oò]ces|jesu[iï]t|monest|convent|germandat|partit pol|pol[ií]tic|sindica|malal|salut|salud|hospital|sida|vih|c[aà]ncer|discapac|disminu|al·?coh|drog|gai|lesb|lgbt|trans|immigr|inmigr|gitan|[eè]tni|refugi")
for r in E:
    n, k = cif(r.get("cif")), KIND.get(r.get("tipus_entitat")); name = clean(r.get("nom_entitat")).strip(' "')
    if not n or not k or len(name) < 3: st["left out: no valid tax number or a damaged row"] += 1; continue
    if n in G: st["left out: a second entry with the same tax number"] += 1; continue
    G[n] = r; st[k] += 1
    if k == "Foundation" and not SECRET.search(name + " " + (r.get("classificacio_general") or "")): FND[r["id_entitat"]] = n
if not TEST and len(G) < 30000: raise SystemExit(f"too few: {dict(st)}: nothing written")
N = leinames.load({("ES", clean(r["nom_entitat"]).strip(' "')) for r in G.values()}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); ev = {"src": "es-cat-entities", "seen": DAY, "as_of": DAY, "url": f"{H}/d/y6fz-g3ff"}
for n, r in sorted(G.items()):
    b = company_bid("ES-NIF", n); name = clean(r["nom_entitat"]).strip(' "'); web = re.sub(r"^https?://|/$", "", clean(r.get("pagina_web")).lower()); d = (r.get("data_inscripcio") or "")[:10]
    W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": [f"ES-NIF:{n}"], "country": "ES", "region": "Catalonia", "city": clean(r.get("nom_poblacio")) or None, "legal_form": KIND[r["tipus_entitat"]], "status": "active" if r.get("estat") == "Inscrita" else None, "registered": d if d[:2] in ("18", "19", "20") else None, "industry": FIELD.get(clean(r.get("classificacio_general"))), "website": web if re.fullmatch(r"[\w.-]+\.\w{2,}(/\S*)?", web) else None, "ev": ev})); W.put("ids", b, {"id": f"ES-NIF:{n}", "bid": b, "method": "official_id"})
    h = N.find("ES", name)
    if h:
        num, city = N.info[h[0]][3] or "", N.info[h[0]][2] or ""
        if re.sub(r"\W", "", num) == n: st["LEI with the same number"] += 1
        elif " ".join(norm(city)) == " ".join(norm(clean(r.get("nom_poblacio")))) != "": st["tied to an LEI by unique name and town"] += 1; link(W, {"from": b, "to": of(h[0]), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .93, "method": "country+legal_name_unique", "ev": ev})
POST = [(r"^(?:sots|vice)-?president", "Vice-chairman of the trustees"), (r"^president[a]? d'honor", None), (r"^president", "Chairman of the trustees"), (r"no patr", "Secretary, not a trustee"), (r"secret", "Secretary of the trustees"), (r"tresor", "Treasurer"), (r"director|gerent", "Director"), (r"fundador", None), (r"", "Trustee")]
st["foundations open to a trustees' list"] = len(FND)
if WHO:
    ids = sorted(FND); seen = set(); named = set(); ep = dict(ev, url=f"{H}/d/i46c-ebpp")
    for i in range(0, len(ids), 150):
        q = ",".join("'" + re.sub(r"\D", "", x) + "'" for x in ids[i:i + 150])
        for r in get("i46c-ebpp", f"$select=id_entitat,carrec,persona&$where=id_entitat in ({q})&$limit=50000"):
            p, t = clean(r.get("persona")), clean(r.get("carrec")); role = next((e for a, e in POST if re.search(a, t.lower())), None); n = FND.get(r["id_entitat"])
            if not role or not n: st["honorary posts and founders, left out"] += 1; continue
            if not person_name(p): st["seats held by an organisation, left out"] += 1; continue
            x = person_bid(f"ES-CAT-LOCAL:{n}|{' '.join(norm(p))}")
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": p, "method": "unresolved_local", "ev": ep}); st["people"] += 1
            st["posts"] += 1; named.add(n); link(W, {"from": x, "to": company_bid("ES-NIF", n), "type": "officer_of", "role": role, "role_local": t, "as_of": DAY, "status": "active", "basis": "source_states", "conf": .95, "method": "unresolved_local", "ev": ep})
    st["foundations with a named trustee"] = len(named)
W.close(dict(st))
