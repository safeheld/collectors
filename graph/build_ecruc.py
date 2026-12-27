"""ecruc-v1: Ecuador's tax register: every organisation, and every private trader who trades under a business name, trading or closed. Source: Servicio de Rentas Internas (https://www.sri.gob.ec/datasets, "Registro Unico de Contribuyente (RUC)", one file a province, renewed every month, no account).
Licence: Creative Commons Attribution 4.0, commercial use allowed, the Servicio de Rentas Internas named: stated on the tax office's own open-data page, https://www.sri.gob.ec/datos-abiertos , under "Clasificacion y licenciamiento de datos abiertos".
Organisations carry their tax number (EC-RUC), the one ecmd-v1 uses for companies, so the two meet. A private trader's tax number is that person's identity number: it is never written, nor used to make the record's own number; the record is `unresolved` and names the owner the register names.
Left out: private traders without a business name, or whose business name is their own name. Prints counts only.   Usage: build_ecruc.py [test] [province names as in the file, e.g. El_Oro]"""
import collections, csv, io, os, re, subprocess, sys, tempfile, urllib.parse, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
PAGE = "https://www.sri.gob.ec/datasets"; B = "https://descargas.sri.gob.ec/download/datosAbiertos/"; st = collections.Counter(); by = collections.Counter(); ev = {"src": "ec-sri-ruc", "seen": DAY, "url": PAGE}
L = sorted(set(re.findall(r"SRI_RUC_([^\"/]+?)\.zip", curl(PAGE, 120).decode("utf-8", "replace")))); print("provinces", len(L), flush=True)
if len(L) < 24: raise SystemExit("some provinces are missing from the page: nothing written")
lic = clean(re.sub(r"<[^>]+>", " ", curl("https://www.sri.gob.ec/datos-abiertos", 120).decode("utf-8", "replace")))
if "Creative Commons CC BY" not in lic or "permite un uso comercial" not in lic: raise SystemExit("the licence line has changed: nothing written")
d8 = lambda x: x[:10] if re.match(r"(19|20)\d\d-\d\d-\d\d", x or "") else None; STATE = {"ACTIVO": "active", "SUSPENDIDO": "Closed (tax registration suspended)", "PASIVO": "Closed (tax registration ended)"}
key = lambda n: " ".join(norm(n)); EMPTY = re.compile(r"(SIN NOMBRE|S N|SN|NO TIENE|NINGUNO|NINGUNA|N A|NA|X+|NO|NO APLICA|SIN|NO REGISTRA|SIN NOMBRE COMERCIAL|NO DISPONE|LOCAL COMERCIAL|MATRIZ|OFICINA|DOMICILIO|LOCAL|TIENDA|SUCURSAL)")
W = writer("ecruc-v1"); ORGS = {}
for p in ARGS or L:
    T = tempfile.mktemp(suffix=".zip"); curl(B + "SRI_RUC_" + urllib.parse.quote(p) + ".zip", 1800, T); z = zipfile.ZipFile(T); G = {}; m = z.infolist()[0]
    for r in csv.DictReader(io.TextIOWrapper(z.open(m), "utf-8", errors="replace", newline=""), delimiter="|", quoting=csv.QUOTE_NONE):
        st["establishments read"] += 1; ruc = r["NUMERO_RUC"]; own = clean(r["RAZON_SOCIAL"]); t = r["TIPO_CONTRIBUYENTE"]; nm = clean((r["NOMBRE_FANTASIA_COMERCIAL"] or "").replace('"', "")).strip(" .,-*'"); k = key(nm); s = r["ESTADO_CONTRIBUYENTE"]; live = s == "ACTIVO" and r["ESTADO_ESTABLECIMIENTO"] == "ABI"
        if len(ruc) != 13 or s not in STATE or t not in ("SOCIEDAD", "PERSONA NATURAL"): st["broken lines"] += 1; continue
        if t == "SOCIEDAD":
            o = ORGS.setdefault(ruc, [own, s, d8(r["FECHA_INICIO_ACTIVIDADES"]), d8(r["FECHA_SUSPENSION_DEFINITIVA"]), None, set(), 0, r["ESPECIAL"] == "S"]); o[6] += live
            if o[4] is None or r["NUMERO_ESTABLECIMIENTO"] == "1": o[4] = (r["DESCRIPCION_CANTON_EST"], r["DESCRIPCION_PROVINCIA_EST"], r["CODIGO_CIIU"], r["ACTIVIDAD_ECONOMICA"])
            if k and k != key(own) and len(o[5]) < 5: o[5].add(nm)
            continue
        if len(nm) < 3 or len(k) < 2 or EMPTY.fullmatch(k): st["private traders without a business name, left out"] += 1; continue
        if sorted(k.split()) == sorted(key(own).split()) or set(k.split()) <= set(key(own).split()) and len(k.split()) > 1: st["trades under the owner's own name, left out"] += 1; continue
        o = G.setdefault((ruc, k), [nm, own, s, live, d8(r["FECHA_INICIO_ACTIVIDADES"]), d8(r["FECHA_SUSPENSION_DEFINITIVA"]), r["DESCRIPCION_CANTON_EST"], r["DESCRIPCION_PROVINCIA_EST"], r["CODIGO_CIIU"], r["ACTIVIDAD_ECONOMICA"], 0]); o[3] |= live; o[10] += 1
    os.unlink(T)
    for (_, k), (nm, own, s, live, d0, d1, town, prov, ca, act, n) in G.items():
        b = company_bid("EC-SHOP", f"{prov}|{town}|{k}|{key(own)}|{d0}"); x = person_bid(f"EC-RUC-LOCAL:{prov}|{key(own)}|{d0}"); live = live and s == "ACTIVO"
        W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True, "name": nm, "country": "EC", "legal_form": "One-person business", "status": "active" if live else "Closed" if s == "ACTIVO" else STATE[s], "founded": d0, "dissolved": d1 if not live and s != "ACTIVO" else None, "city": clean(town).title() or None, "region": clean(prov).title() or None,
            "activity": clean(act).capitalize()[:160] or None, "activity_code": ca or None, "outlets": n if n > 1 else None, "identity": "unresolved", "ev": ev})); st["private traders' businesses"] += 1; st["private traders' businesses, trading"] += live; by[clean(prov).title()] += 1
        if len(own) > 6 and " " in own and not re.search(r"\d", own): W.put("entities", x, {"bid": x, "kind": "person", "name": own.title(), "method": "unresolved_local"}); link(W, {"type": "officer_of", "from": x, "to": b, "role": "Owner (registered trader)", "status": "active" if live else "ended", "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev}); st["owners named"] += 1
    print(p, dict(st), flush=True)
for ruc, (own, s, d0, d1, w, names, openn, big) in ORGS.items():
    if len(own) < 2: st["organisations without a name"] += 1; continue
    b = company_bid("EC-RUC", ruc); live = s == "ACTIVO"; kind = {"9": "Private organisation", "6": "Public body"}.get(ruc[2]); town, prov, ca, act = w
    W.put("entities", b, no({"bid": b, "kind": "company", "name": own, "ids": [f"EC-RUC:{ruc}"], "country": "EC", "legal_form": kind if kind == "Public body" else None, "status": STATE[s], "founded": d0, "dissolved": None if live else d1, "trading_names": sorted(names), "outlets": openn if openn > 1 else None, "city": clean(town).title() or None, "region": clean(prov).title() or None, "activity": clean(act).capitalize()[:160] or None, "activity_code": ca or None, "large_taxpayer": True if big else None, "ev": ev}))
    W.put("ids", b, {"id": f"EC-RUC:{ruc}", "bid": b, "method": "official_id"}); st["organisations"] += 1; st["organisations, active"] += live; st["with a public body's number"] += kind == "Public body"
print(by.most_common(6), flush=True)
if not TEST and (ARGS or st["organisations"] < 250_000): raise SystemExit(f"too few, or a trial of some provinces: {dict(st)}: nothing written")
W.close(dict(st))
