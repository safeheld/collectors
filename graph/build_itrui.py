"""itrui-v1: who answers for Italy's insurance agencies, brokers and the banks that sell insurance: the single register of intermediaries (RUI) of the Italian insurance supervisor, IVASS. One file, new every day, Creative Commons Attribution 4.0
(licence stated in the supervisor's own catalogue: https://www.ivass.it/footer/open-data/Open_Data_IVASS.rdf ): https://ruipubblico.ivass.it/inquiry-public-manager/inquiry-public/esporta-registro
Kept: each agency, broker, bank and collaborating firm that is a legal entity, with its register number, town, province, website and since when it is listed; the legal representative, chief executive, general manager or responsible person the
register names; and which agency a collaborating firm works for. A person carries the register's own number, so one person who answers for several firms is one person. Not kept: birth dates and places, street addresses, people who work alone.
The register gives no tax number, so a firm is marked as not yet joined: resolve.py joins it to its national record where one company of the name exists. Banks and finance firms are joined to their LEI here (api.gleif.org, CC0). Prints counts only.   Usage: build_itrui.py [test] [the zip file]"""
import collections, csv, io, json, os, re, sys, time, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); URL = "https://ruipubblico.ivass.it/inquiry-public-manager/inquiry-public/esporta-registro"; FILE = next((a for a in ARGS if a.lower().endswith(".zip")), None)
Z = zipfile.ZipFile(io.BytesIO(open(FILE, "rb").read() if FILE else curl(URL, 900)))
def rows(name, need):
    b = Z.read(name + ".csv")
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("cp1252", "replace")
    R = csv.DictReader(io.StringIO(t, newline=""), delimiter=";")
    if set(need) - set(R.fieldnames or []): raise SystemExit(f"{name}: columns have changed, nothing written: {R.fieldnames}")
    for r in R: yield {k: clean(v) if isinstance(v, str) else "" for k, v in r.items() if k}
def eu(s): m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s or ""); return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None
SECTION = {"A": "Insurance agent", "B": "Insurance or reinsurance broker", "D": "Bank or financial firm that sells insurance", "E": "Firm that works for an insurance intermediary", "F": "Seller of insurance as a side business"}
FIRM, MAN = {}, {}
for r in rows("ELENCO_INTERMEDIARI", ("NUMERO_ISCRIZIONE_RUI", "RAGIONE_SOCIALE", "COGNOME_NOME", "DATA_ISCRIZIONE", "INOPERATIVO")):
    i = r["NUMERO_ISCRIZIONE_RUI"].upper(); st["entries"] += 1
    if r["RAGIONE_SOCIALE"]:
        if i[:1] in SECTION: FIRM[i] = {"name": r["RAGIONE_SOCIALE"], "since": eu(r["DATA_ISCRIZIONE"]), "idle": r["INOPERATIVO"] == "1"}
        else: st["foreign intermediaries of the annexed list, left out"] += 1
    elif r["COGNOME_NOME"]: MAN[i] = r["COGNOME_NOME"].strip(" '")
for r in rows("ELENCO_SEDI", ("NUMERO_ISCRIZIONE_INT", "TIPO_SEDE", "COMUNE_SEDE", "PROVINCIA_SEDE", "CAP_SEDE")):
    f = FIRM.get(r["NUMERO_ISCRIZIONE_INT"].upper())
    if f is not None and ("city" not in f or "legale" in r["TIPO_SEDE"].lower()): f.update(city=r["COMUNE_SEDE"].title(), region=r["PROVINCIA_SEDE"], postcode=r["CAP_SEDE"] if re.fullmatch(r"\d{5}", r["CAP_SEDE"]) else None)
for r in rows("ELENCO_SITO_INTERNET", ("NUMERO_ISCRIZIONE", "WEB_URL")):
    f = FIRM.get(r["NUMERO_ISCRIZIONE"].upper()); w = re.sub(r"^https?://|/$", "", r["WEB_URL"].lower())
    if f is not None and re.search(r"\.[a-z]{2,}", w) and not re.search(r"(facebook|instagram|linkedin|google|youtube|tiktok|twitter|wa)\.", w): f.setdefault("web", w[:200])
W = writer("itrui-v1"); seen = set(); ev = {"src": "it-ivass-rui", "seen": DAY, "as_of": DAY, "url": "https://ruipubblico.ivass.it/rui-pubblica/ng/#/home"}; done = set(); named = set()
bid = lambda i: company_bid("IT-RUI", i)
def firm(i):
    b = bid(i); f = FIRM[i]
    if b in seen: return b
    seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": f["name"], "ids": [f"IT-RUI:{i}"], "country": "IT", "identity": "unresolved", "region": f.get("region"), "city": f.get("city"), "postcode": f.get("postcode"), "website": f.get("web"), "activity": SECTION[i[0]], "status": "not trading at present" if f["idle"] else "active", "listed_since": f["since"], "ev": ev}))
    W.put("ids", b, {"id": f"IT-RUI:{i}", "bid": b, "method": "official_id"}); st["firms " + i[0]] += 1; return b
def man(key, name, method):
    x = person_bid(key)
    if x not in seen:   # the register writes the surname first; the order is kept, because a surname can be two words
        seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": name.title(), "name_order": "surname first", "method": method}); st["people"] += 1
    return x
ROLE = {"rappresentante legale": "Legal representative", "amministratore delegato": "Chief executive", "direttore generale": "General manager", "responsabile dell'attivita di intermediazione": "Person responsible for the insurance business", "responsabile della distribuzione": "Head of insurance distribution"}
def role(q): w = q.lower().replace("à", "a"); return next((e for k, e in ROLE.items() if w.startswith(k)), None)
for r in rows("ELENCO_CARICHE", ("NUMERO_ISCRIZIONE_RUI_PF", "NUMERO_ISCRIZIONE_RUI_PG", "QUALIFICA_INTERMEDIARIO")):
    p, f, q = r["NUMERO_ISCRIZIONE_RUI_PF"].upper(), r["NUMERO_ISCRIZIONE_RUI_PG"].upper(), role(r["QUALIFICA_INTERMEDIARIO"]); st["posts"] += 1
    if f not in FIRM or p not in MAN or not q or (p, f, q) in done: st["posts left out (foreign firm, repeated, or number not in the register)"] += 1; continue
    done.add((p, f, q)); named.add(f); x = man(f"IT-RUI:{p}", MAN[p], "official_id"); st[q] += 1
    link(W, {"from": x, "to": firm(f), "type": "officer_of", "role": q, "as_of": DAY, "status": "active", "basis": "source_states", "conf": 0.95, "method": "official_id", "ev": ev})
for r in rows("ELENCO_RESP_DISTRIB_SEZ_D", ("NUMERO_ISCRIZIONE_D", "COGNOME_NOME_RESPONSABILE")):
    f, who = r["NUMERO_ISCRIZIONE_D"].upper(), r["COGNOME_NOME_RESPONSABILE"]; st["posts at banks"] += 1; k = " ".join(sorted(norm(who)))
    if f not in FIRM or len(norm(who)) < 2 or (k, f) in done: continue
    done.add((k, f)); named.add(f); x = man(f"IT-RUI-LOCAL:{f}|{k}", who, "unresolved_local"); st["Head of insurance distribution"] += 1
    link(W, {"from": x, "to": firm(f), "type": "officer_of", "role": "Head of insurance distribution", "as_of": DAY, "status": "active", "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": ev})
for r in rows("ELENCO_COLLABORATORI", ("NUM_ISCR_INTERMEDIARIO", "NUM_ISCR_COLLABORATORI_I_LIV", "NUM_ISCR_COLLABORATORI_II_LIV", "QUALIFICA_RAPPORTO")):   # who is in charge of a collaborating firm, and which agency, broker or bank it works for
    a, c, d = (r[k].upper() for k in ("NUM_ISCR_INTERMEDIARIO", "NUM_ISCR_COLLABORATORI_I_LIV", "NUM_ISCR_COLLABORATORI_II_LIV")); q = r["QUALIFICA_RAPPORTO"].lower()
    if q.startswith("responsabile di societ") and c in FIRM and d in MAN and (d, c, "in charge") not in done:
        done.add((d, c, "in charge")); named.add(c); st["Person in charge of a collaborating firm"] += 1
        link(W, {"from": man(f"IT-RUI:{d}", MAN[d], "official_id"), "to": firm(c), "type": "officer_of", "role": "Person responsible for the insurance business", "as_of": DAY, "status": "active", "basis": "source_states", "conf": 0.95, "method": "official_id", "ev": ev})
    if a in FIRM and c in FIRM and a != c and (a, c, "works for") not in done:
        done.add((a, c, "works for")); st["firms working for another firm"] += 1; link(W, {"from": firm(c), "to": firm(a), "type": "connected_to", "role": "Sells insurance on its behalf", "as_of": DAY, "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})
for i in FIRM: firm(i)
# banks and financial firms: joined to their international LEI number, where the short name (without the legal form) is the same and only one Italian company fits, or only one in the same town
import urllib.parse; from resolve_keys import skey; town = lambda s: " ".join(norm(s)); LEI = [i for i in sorted(FIRM) if i[0] == "D"]
for i in LEI:
    q = " ".join(norm(re.sub(r"\bS\.? ?(P\.? ?A|C|R\.? ?L|C\.? ?P\.? ?A)\b\.?|SOCIET.{1,2} COOPERATIVA.*|PER AZIONI", " ", FIRM[i]["name"], flags=re.I)))[:90]
    try: D = json.loads(curl("https://api.gleif.org/api/v1/lei-records?" + urllib.parse.urlencode({"filter[entity.legalName]": q, "filter[entity.legalAddress.country]": "IT", "page[size]": 15}), 60)).get("data") or []
    except (ValueError, SystemExit): st["LEI service gave no answer"] += 1; continue
    time.sleep(1.1); H = [(x["id"], x["attributes"]["entity"]) for x in D]; H = [(a, e) for a, e in H if e.get("status") == "ACTIVE" and e.get("category") != "BRANCH" and skey("IT", e["legalName"]["name"]) == skey("IT", FIRM[i]["name"])]
    if len(H) > 1: H = [(a, e) for a, e in H if town(e["legalAddress"].get("city")) == town(FIRM[i].get("city"))]
    if len(H) != 1: st["banks and finance firms without one LEI that fits"] += 1; continue
    st["banks and finance firms joined to their LEI"] += 1; link(W, {"from": bid(i), "to": company_bid("LEI", H[0][0]), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.9, "method": "country+legal_name_unique", "ev": ev})
st["firms with a named person in charge"] = len(named)
if not TEST and (len(FIRM) < 20_000 or len(named) < 18_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
