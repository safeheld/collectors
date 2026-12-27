"""frforeign-v1: companies from abroad that stand in the French register, with the people the register names for them, each joined to its record at home. A foreign company that opens an office in France, employs someone there or pays tax there
is registered itself (legal forms 3110 and 3120), and names its head abroad and its head in France: Intesa Sanpaolo, Eni, Leonardo, Turkish Airlines, Bank of China, Qatar Airways, First Abu Dhabi Bank, Infosys. Source: the State's own company search,
https://recherche-entreprises.api.gouv.fr (INSEE's Sirene and INPI's national register of companies, open licence 2.0, no key), the source of fr-v1. fr-v1 writes such a company as French; here it carries its home country.
Kept: name, French number, home country and town, date of entry, name and post of each person or firm. A person carries the key build_fr.py gives (name and birth month), so it is one person in both. Not kept: addresses, birth dates.
The tie to the home record: the whole name, legal form taken into account, belongs to one active company of the home country in the LEI file. groups.py must list this build. Prints counts only.   Usage: build_frforeign.py | build_frforeign.py test <file of records already read>"""
import collections, json, os, re, sys, time, urllib.parse
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from whoiswhat import firm as firmlike
API = "https://recherche-entreprises.api.gouv.fr/search?"; st = collections.Counter()
ISO = {"99" + x[:3]: x[3:] for x in "101DK 101FO 102IS 103NO 103SJ 103BV 104SE 105FI 106EE 107LV 108LT 109DE 110AT 111BG 112HU 113LI 114RO 116CZ 117SK 118BA 119HR 120ME 121RS 122PL 123RU 125AL 126GR 127IT 128SM 129VA 130AD 131BE 132GB 132JE 132IM 132GG 133GI 134ES 135NL 135AW 136IE 137LU 138MC 139PT 140CH 144MT 145SI 148BY 151MD 155UA 156MK 157XK 201SA 203IQ 204IR 205LB 206SY 207IL 208TR 212AF 213PK 214BT 215NP 216CN 217JP 219TH 220PH 222JO 223IN 224MM 225BN 226SG 227MY 229MV 230HK 231ID 232MO 234KH 235LK 236TW 238KP 239KR 240KW 241LA 242MN 243VN 246BD 247AE 248QA 249BH 250OM 251YE 252AM 253AZ 254CY 255GE 256KZ 257KG 258UZ 259TJ 260TM 261PS 262TL 301EG 302LR 303ZA 304GM 306SH 308IO 309TZ 310ZW 311NA 312CD 314GQ 315ET 316LY 317ER 318SO 321BI 322CM 323CF 324CG 326CI 327BJ 328GA 329GH 330GN 331BF 332KE 333MG 334MW 335ML 336MR 337NE 338NG 339UG 340RW 341SN 342SL 343SD 344TD 345TG 346ZM 347BW 348LS 349SS 350MA 351TN 352DZ 389EH 390MU 391SZ 392GW 393MZ 394ST 395AO 396CV 397KM 398SC 399DJ 401CA 404US 405MX 406CR 407CU 408DO 409GT 410HT 411HN 412NI 413PA 414SV 415AR 416BR 417CL 418BO 419CO 420EC 421PY 422PE 423UY 424VE 425VG 425TC 425MS 425KY 425BM 425AI 426JM 427GS 427FK 428GY 429BZ 430GL 431AN 432VI 432PR 433TT 434BB 435GD 436BS 437SR 438DM 439LC 440VC 441AG 442KN 443BQ 444CW 445SX 501AU 501NF 501HM 501CX 501CC 502NZ 502TK 502NU 502CK 503PN 505MP 505GU 505AS 506WS 507NR 508FJ 509TO 510PG 511TV 512SB 513KI 514VU 515MH 516FM 517PW".split()}   # INSEE's country codes, from its own list (v_pays_territoire_2025.csv)
ROLE = {"Dirigeant à l’étranger d’une personne morale étrangère": ("Head of the company abroad", .9), "Dirigeant en France d’une personne morale étrangère": ("Head of the company in France", .9), "Représentant social d’une entreprise personne étrangère sans établissement en France": ("Representative in France for social security", .6),
        "Personne ayant le pouvoir d’engager à titre habituel la société": ("Person with power to bind the company", .8), "Personne ayant le pouvoir d’engager l'établissement": ("Person with power to bind the French office", .8), "Autre": ("Officer named in the French register, post not stated", .6), "Gérant": ("Manager", .9), "Administrateur": ("Director", .9),
        "Directeur Général": ("Chief executive", .9), "Président du conseil d’administration": ("Chairman of the board", .9), "Président": ("Chairman", .9), "Directeur général délégué": ("Deputy chief executive", .9), "Gérant et associé indéfiniment responsable": ("Managing partner with unlimited liability", .9), "Liquidateur": ("Liquidator", .9), "Membre": ("Member", .7)}
def ask(p):
    for k in range(9):
        try: d = json.loads(curl(API + urllib.parse.urlencode(p), 60)); d["results"]; return d
        except (ValueError, KeyError): time.sleep(5 * (k + 1))
    raise SystemExit("the French company search did not answer: nothing written")
def records():
    if ARGS: yield from (json.loads(l) for l in open(ARGS[0], encoding="utf-8") if l.endswith("}\n")); return
    for nj in ("3110", "3120"):
        for s in "ABCDEFGHIJKLMNOPQRSU":   # line of business: no part holds more than the 10,000 the service will page through
            p = 1
            while True:
                d = ask({"nature_juridique": nj, "section_activite_principale": s, "per_page": 25, "page": p, "etat_administratif": "A"})
                if d.get("total_results", 0) >= 10000: st["parts with 10,000 or more, not read whole"] += p == 1
                for r in d["results"]:
                    g = r["siege"]; yield {"s": r["siren"], "n": r["nom_raison_sociale"] or r["nom_complet"], "nj": nj, "a": r["activite_principale"], "dc": r["date_creation"], "mr": r["date_mise_a_jour_rne"], "cc": g.get("code_pays_etranger"), "city": g.get("libelle_commune_etranger"), "fc": g.get("libelle_commune"),
                           "d": [[x.get("type_dirigeant"), x.get("nom") or x.get("denomination"), x.get("prenoms"), (x.get("date_de_naissance") or "")[:7], x.get("qualite"), None, x.get("siren")] for x in r["dirigeants"]]}
                if not d["results"] or p >= d.get("total_pages", 0): break
                p += 1; time.sleep(.17)
R = {}
for r in records():
    if re.fullmatch(r"\d{9}", r["s"] or ""): R.setdefault(r["s"], r)
if not TEST and len(R) < 20000: raise SystemExit(f"only {len(R)} companies read: nothing written")
HAND = {"775753338": ("789000EV8M3BL7ZPFB03", "Türk Hava Yolları Anonim Ortaklığı: the French register adds the English name; same head office, Yeşilköy, Istanbul")}   # looked at one by one
def tie(s, r, hit):   # the two names groups.py knows: a strong tie where the legal form or the home town agrees too, else one that is taken only where no number has placed the record
    a, b = " ".join(norm(r["city"])), " ".join(norm(N.info[hit[0]][2])) if hit[0] in N.info else ""; strong = s in HAND or hit[2] >= .85 or len(b) > 3 and (b in a or a in b and len(a) > 3); st["ties: strong" if strong else "ties: only where nothing else places the record"] += 1
    return "country+legal_name_unique" if strong else "country+exact_legal_name_unique"
own = lambda n: (lambda m: clean(m[2]) if m else n)(re.match(r"^(.*?)\s*\(([^()]+)\)$", n))   # "BIRTH NAME (NAME IN USE)", often the same twice
bare = lambda n: re.sub(r"\s*\([^()]*\)\s*$", "", clean(n)) or clean(n)
N = leinames.load({(ISO.get(r["cc"]), bare(r["n"])) for r in R.values() if ISO.get(r["cc"])}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("frforeign-v1"); seen = set(); named = set()
for s, r in sorted(R.items()):
    b = company_bid("FR-SIREN", s); c = ISO.get(r["cc"]); st["companies"] += 1; day = (r["mr"] or "")[:10]; ev = {"src": "fr-recherche-entreprises", "seen": DAY, "as_of": day, "url": f"https://annuaire-entreprises.data.gouv.fr/entreprise/{s}"}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": bare(r["n"]), "ids": [f"FR-SIREN:{s}"], "country": c, "city": clean(r["city"]).title(), "legal_form": "Company from abroad, registered in France", "registered_in": "FR", "office_in": clean(r["fc"]).title(), "status": "active", "founded_note": f"In the French register since {r['dc']}" if r["dc"] else None, "ev": ev}))
    W.put("ids", b, {"id": f"FR-SIREN:{s}", "bid": b, "method": "official_id"}); hit = (HAND[s][0], "looked at one by one", .95) if s in HAND else N.find(c, bare(r["n"])) if c else None; st["companies with a home country"] += bool(c)
    if hit: st["joined to the home record"] += 1; link(W, {"from": b, "to": of(hit[0]), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": hit[2], "method": tie(s, r, hit), "ev": dict(ev, home_name=HAND[s][1] if s in HAND else N.info[hit[0]][0])})
    for kind, nom, pren, dob, q, _, os_ in r["d"]:
        nom, pren, q = clean(nom), clean(pren), clean(q)
        if not nom or re.search(r"(?i)commissaire aux comptes|comptable", q): continue
        role, sure = next(((v[0], v[1]) for k, v in ROLE.items() if q.split(",")[0] == k), ("Officer named in the French register, post not stated" if not q else q, .7)); e2 = dict(ev, post=q or None)
        if kind == "personne physique":
            k1, k2 = " ".join(norm(nom)), " ".join(norm(pren))
            x, how = (person_bid(f"FR-PERSON:{k1}|{k2}|{dob}"), "name+dob") if len(dob or "") == 7 else (person_bid(f"FR-PERSON-LOCAL:{s}|{k1}|{k2}"), "unresolved_local")
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": f"{pren} {own(nom)}".strip().title(), "method": how, "ev": ev}); st["people"] += 1
        elif re.fullmatch(r"\d{9}", os_ or ""): x, how = company_bid("FR-SIREN", os_), "official_id"
        else:
            x, how = foreign.bid(None, None, nom)[0], "name_only"
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "company", "name": nom, "identity": "unresolved", "ev": ev})
        if x == b: continue
        named.add(s); st[role] += 1; link(W, no({"from": x, "to": b, "type": "officer_of", "role": role, "as_of": day, "status": "active", "basis": "source_states", "conf": sure, "method": how, "ev": e2}))
    st["joined to the home record, with a named person"] += bool(hit) and s in named; st["joined, head abroad named"] += bool(hit) and any((q or "").startswith("Dirigeant à l’étranger") or q in ("Administrateur", "Directeur Général", "Président du conseil d’administration") for *_, q, _, _ in r["d"])
st["companies with a named person"] = len(named)
if not TEST and len(named) < 8000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
