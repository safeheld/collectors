"""coshops-v1: every shop, workshop, restaurant, agency and branch on Colombia's commercial register, trading or closed, with its owner. Source: Confecamaras, RUES, "Establecimientos - Agencias - Sucursales" (https://www.datos.gov.co/d/nb3d-v3n7), renewed every month; owners' names from the same
register's file of traders (https://www.datos.gov.co/d/c82u-588k). Licence of both: Creative Commons Attribution Share Alike 4.0, the same as co-v1.
A shop of a private trader is a business of its own, tied to the trader who owns it; a shop of a company is an establishment tied to the company by its tax number (co-v1 holds the company). Kept: trade name, register number, trade code, chamber, opened, closed, last renewed.
Never kept: identity numbers (co-v1's company tax numbers aside), addresses, telephone. Left out: a shop that only carries its owner's name. Prints counts only.   Usage: build_coshops.py [test] [chamber codes]"""
import collections, csv, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
S = "https://www.datos.gov.co/resource/"; st = collections.Counter(); by = collections.Counter(); st2 = collections.Counter(); URL = "https://www.datos.gov.co/d/nb3d-v3n7"
if any("Share Alike 4.0" not in json.dumps(json.loads(curl(f"https://api.us.socrata.com/api/catalog/v1?ids={d}", 120))["results"][0]["metadata"].get("license") or "") for d in ("nb3d-v3n7", "c82u-588k")): raise SystemExit("the licence line has changed: nothing written")
only = f"codigo_camara in({','.join(repr(a.zfill(2)) for a in ARGS)})" if ARGS else None
def rows(d, cols, where=None):   # one chamber of commerce at a time, each counted against what the site states: a file that breaks off is read again
    for c in [x.zfill(2) for x in ARGS] or sorted(x["codigo_camara"] for x in json.loads(curl(f"{S}{d}.json?$select=codigo_camara&$group=codigo_camara&$limit=500", 300)) if x.get("codigo_camara")):
        w = " and ".join(x for x in (where, f"codigo_camara='{c}'") if x); q = urllib.parse.urlencode({"$select": cols, "$limit": "20000000", "$where": w}, safe="$,()'="); T = f"/tmp/coshops-{d}.csv"
        for t in range(8):
            curl(f"{S}{d}.csv?" + q, 1800, T); want = total(d, w)
            with open(T, encoding="utf-8", newline="") as f: got = sum(1 for _ in csv.reader(f)) - 1
            if got == want: break
            print("again", c, got, want, flush=True); time.sleep(10)
        else: raise SystemExit(f"chamber {c} does not come whole: nothing written")
        with open(T, encoding="utf-8", newline="") as f: yield from csv.DictReader(f)
        os.unlink(T)
def total(d, w=None): return int(json.loads(curl(f"{S}{d}.json?" + urllib.parse.urlencode({"$select": "count(*) as n", **({"$where": w} if w else {})}, safe="$,()'="), 300))[0]["n"])
day = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.match(r"(19|20)\d\d(0[1-9]|1[0-2])([0-3]\d)$", x or "") else None; num = lambda c, m: int(c) * 10**11 + int(m) if c.isdigit() and m.isdigit() and len(m) < 11 else None
OWN = {}; K = "PERSONA NATURAL"
for r in rows("c82u-588k", "codigo_camara,matricula,razon_social,primer_nombre,segundo_nombre,primer_apellido,segundo_apellido", f"organizacion_juridica='{K}'"):
    k = num(r["codigo_camara"], r["matricula"]); st["traders read"] += 1
    full = clean(" ".join((r["primer_nombre"], r["segundo_nombre"], r["primer_apellido"], r["segundo_apellido"]))) if r["primer_nombre"] and r["primer_apellido"] else clean(r["razon_social"])
    if k and len(full) > 6 and " " in full and not re.search(r"\d", full): OWN[k] = full.encode()
print("traders", st["traders read"], "with a usable name", len(OWN), flush=True)
SHUT = {"CANCELADA": "Closed", "MATRÍCULA CANCELADA LEY 1429": "Closed (struck off for not renewing)", "MATRÍCULA CANCELADA POR TRASLADO DE DOMICILIO": "Closed, moved to another chamber", "INACTIVA POR CIERRE DEL ESTABLECIMIENTO": "Closed", "INACTIVA": "Inactive", "MATRICULA INACTIVA POR PERDIDA DE CALIDAD DE COMERCIANTE": "Inactive"}
W = writer("coshops-v1"); seen, had = set(), set(); ev = {"src": "co-rues-establecimientos", "seen": DAY, "url": URL}; n = 0
for r in rows("nb3d-v3n7", "codigo_camara,camara_comercio,matricula,razon_social,estado_matricula,fecha_matricula,fecha_cancelacion,ultimo_ano_renovado,cod_ciiu_act_econ_pri,categoria_matricula,clase_identificacion,numero_identificacion,nit_propietario,codigo_camara_propietario,matr_cula_propietario"):
    n += 1; c, m, nm, s = r["codigo_camara"], clean(r["matricula"]), clean(r["razon_social"]).strip(" .,-*\"'"), r["estado_matricula"]; k = f"{c}-{m}"; u = num(c, m) or k
    if not m or u in seen: st["no number, or twice"] += 1; continue
    if r["categoria_matricula"] not in ("ESTABLECIMIENTO DE COMERCIO", "AGENCIA", "SUCURSAL"): st["not a shop or branch"] += 1; continue
    if len(nm) < 2 or not re.search(r"[^\W\d_]", nm) or re.fullmatch(r"(?i)(SIN NOMBRE|NN|N\.?N\.?|XX+|NO TIENE|NO REPORTA|NINGUNO)", nm): st["no name"] += 1; continue
    x = re.sub(r"\D", "", r["numero_identificacion"] if r["clase_identificacion"] == "NIT" else r["nit_propietario"] or "").lstrip("0"); x = x[:9] if len(x) == 10 and x[0] in "89" else x; nit = x if len(x) == 9 and x[0] in "89" else None
    o = None if nit else OWN.get(num(r["codigo_camara_propietario"], r["matr_cula_propietario"])); o = o.decode() if o else None
    if o and sorted(norm(o)) == sorted(norm(nm)) or not nit and not o and re.fullmatch(r"(?i)(LUIS|JOSE|JUAN|CARLOS|MARIA|JORGE|ANA|LUZ|MARTHA|ROSA|CLAUDIA|SANDRA|DIANA|ALBA|GLORIA|HERNANDO|ALVARO|GUSTAVO|JAIME|PEDRO|ALFONSO|RAFAEL|MIGUEL|LUISA|BLANCA|OLGA|NELSON|OSCAR|JAIRO|FERNANDO)( [A-ZÑÁÉÍÓÚ]{3,}){2,3}", nm): st["only a person's name, left out"] += 1; continue
    seen.add(u); b = company_bid("CO-MAT", k); live = s == "ACTIVA"; end = None if live else day(r["fecha_cancelacion"])
    W.put("entities", b, no({"bid": b, "kind": "establishment" if nit else "company", "one_person": True if o else None, "name": nm, "ids": [f"CO-MAT:{k}"], "country": "CO", "legal_form": "Branch or agency" if r["categoria_matricula"] != "ESTABLECIMIENTO DE COMERCIO" else "Registered shop or place of business", "status": "active" if live else SHUT.get(s, clean(s).capitalize() or None),
        "founded": day(r["fecha_matricula"]), "dissolved": end, "last_renewed": r["ultimo_ano_renovado"] if "1900" < (r["ultimo_ano_renovado"] or "") < "2100" else None, "activity_code": r["cod_ciiu_act_econ_pri"] or None, "region": clean(r["camara_comercio"]).title() or None, "ev": ev}))
    W.put("ids", b, {"id": f"CO-MAT:{k}", "bid": b, "method": "official_id"}); st["shops of companies" if nit else "businesses of private traders" if o else "businesses, owner not in the file"] += 1; st["trading"] += live; st["closed"] += not live; st["closed, with the day"] += bool(end); st2["trading, not a company's"] += live and not nit; by[clean(r["camara_comercio"]).title()] += 1
    if nit: link(W, {"type": "branch_parent_of", "from": company_bid("CO-NIT", nit), "to": b, "status": "active" if live else "ended", "method": "official_id", "conf": 0.98, "ev": ev}); st["tied to a company by tax number"] += 1
    elif o:
        q = num(r["codigo_camara_propietario"], r["matr_cula_propietario"]); p = person_bid(f"CO-MAT-LOCAL:{r['codigo_camara_propietario']}-{r['matr_cula_propietario']}")
        if q not in had: had.add(q); W.put("entities", p, {"bid": p, "kind": "person", "name": o.title(), "method": "unresolved_local"}); st["different owners"] += 1   # one trader with several shops is one person
        link(W, {"type": "officer_of", "from": p, "to": b, "role": "Owner (registered trader)", "status": "active" if live else "ended", "to_date": end, "basis": "source_states", "conf": 0.9, "method": "register_number", "ev": ev}); st["owners named"] += 1
want = total("nb3d-v3n7", only); print("rows", n, "stated", want, by.most_common(8), dict(st2), flush=True)
if abs(n - want) > 2000: raise SystemExit("the file did not come whole: nothing written")
if not TEST and (ARGS or st["trading"] < 1_700_000): raise SystemExit(f"too few, or a trial of some chambers: {dict(st)}: nothing written")
W.close({**dict(st), **dict(st2)})
