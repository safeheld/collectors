"""People who trade in their own name, from tax and commercial registers their own authority publishes whole. One build a country: ar-trader-v1, pe-trader-v1, ec-trader-v1, do-trader-v1, se-trader-v1, co-trader-v1, tw-trader-v1, md-trader-v1, de-trader-v1, si-trader-v1.
 ar ARCA, Argentina: the file every buyer uses to check a supplier's tax standing, renewed weekly (https://www.arca.gob.ar/genericos/cInscripcion/archivoCompleto.asp). Law 27.275, article 2: public information may be reused and passed on freely. Its companies are kept too: the register of companies does not say who still trades
 pe SUNAT, Peru: reduced register, renewed daily, and the monthly open data file (https://www.datosabiertos.gob.pe, Open Data Commons Attribution): only those the second file calls a person WITH a business
 ec Servicio de Rentas Internas, Ecuador (as ecruc-v1, CC BY 4.0): the traders ecruc-v1 leaves out because they have no separate business name
 do DGII, Dominican Republic (as ecmd-v1): persons on the list of those who carry on a business      se Bolagsverket, Sweden (as se-v1): registered sole traders      co Confecamaras, Colombia (as coshops-v1, CC BY-SA 4.0): registered traders without a shop
 tw Ministry of Finance, Taiwan (as ww-v1): sole proprietorships      md Public Services Agency, Moldova (as ecmd-v1): individual enterprises and farms      de OffeneRegister (as de-v1, CC BY 4.0), registered merchants with their owner, as read from the courts between 2017 and early 2019
 si Financial Administration, Slovenia: companies and persons who carry on a business, renewed daily (https://www.fu.gov.si/e_storitve/seznami_davcnih_zavezancev; public information, free to reuse with the source named)
Kept: everybody trading today, and whoever stopped within five years where the file gives the time: that is how far back a check under money laundering law looks. Name, status, first and last day, town, trade.
A private trader's tax number is that person's identity number. It is never written: the record's own number is made from it with a secret that is kept outside this code, so that whoever already holds the number can ask for exactly this trader and nobody can read the number back.
Never kept: street, telephone, tax band, income, any number of a person. People registered as members of a cooperative or under a social scheme are left out. Prints counts only.   Usage: build_traders.py ar|pe|ec|do|se|co|tw|md|de|si [test]"""
import collections, csv, datetime, hashlib, hmac, io, os, re, sys, time, urllib.parse, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import one
C = ARGS[0]; CC = C.upper(); ROOT = f"{C}-trader-v1"; st = collections.Counter(); BACK = (datetime.date.today() - datetime.timedelta(days=5 * 365 + 1)).isoformat(); OK = re.compile(r"(19|20)\d\d-(0[1-9]|1[0-2])-([0-2]\d|3[01])$")
SALT = store.get("src/fin/keys/trader.key") or b""
if len(SALT) < 32: raise SystemExit("the secret for private traders' numbers is missing: nothing written")
KINDS = ["entities", "ids", *(["links"] if C == "de" else [])]; W = Trial(ROOT, KINDS) if TEST else core.Writer(ROOT, KINDS); seen = set(); T = os.environ.get("RUNNER_TEMP") or "/tmp"; by = collections.Counter()
LASTB = [None]
own = lambda n: hmac.new(SALT, f"{CC}|{n}".encode(), hashlib.sha256).hexdigest()[:24]
title = lambda s: s.title().replace(" De La ", " de la ").replace(" De Los ", " de los ").replace(" De ", " de ").replace(" Del ", " del ").replace(" Y ", " y ") if s.isupper() else s
dmy = lambda s: (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m else None)(re.match(r"(\d\d)/(\d\d)/((?:19|20)\d\d)$", s or ""))
def put(n, name, src, url, start=None, end=None, status="Active", day=None, number=None, **kw):
    name = clean(name).strip(" ,;\"'.-"); start = start if OK.match(start or "") and start <= DAY else None; end = end if OK.match(end or "") and end <= DAY else None
    if len(name) < (2 if C == "tw" else 5) or " " not in name and C not in ("se", "tw", "md") or re.fullmatch(r"[\W\d_]+", name): st["no usable name"] += 1; return
    b = company_bid(*(number or (f"{CC}-TRADER", own(n))))
    if b in seen: st["twice"] += 1; return
    seen.add(b); e = one.guard(no({"bid": b, "kind": "company", "one_person": True, "name": title(name), "ids": [":".join(number)] if number else None, "identity": None if number else "number_withheld", "country": CC, "status": status, "founded": start, "ended": end, **kw, "ev": {"src": src, "seen": day or DAY, "url": url}}), st)
    if not e: st["left out by the privacy guard"] += 1; return
    W.put("entities", b, e); LASTB[0] = b
    if number: W.put("ids", b, {"id": ":".join(number), "bid": b, "method": "official_id"})
    st["private traders"] += 1; st["trading" if status == "Active" else "stopped, or stopped for a time"] += 1; by[kw.get("region") or kw.get("legal_form") or "-"] += 1
def ar():
    U = "https://www.arca.gob.ar/genericos/cInscripcion/archivoCompleto.asp"; p = f"{T}/ar.zip"; curl("https://www.afip.gob.ar/genericos/cInscripcion/archivos/apellidoNombreDenominacion.zip", 3000, p); z = zipfile.ZipFile(p); m = max(z.infolist(), key=lambda x: x.file_size); day = "%d-%02d-%02d" % m.date_time[:3]; print("file of", day, flush=True)
    ACT = {"01": "Trade", "02": "Professional services", "03": "Services and crafts", "04": "Industry", "05": "Farming", "07": "Occasional trade", "08": "Services or letting", "10": "Sale of goods"}; GROUP = re.compile(r"^(CONSORCIO (DE )?(PROP|COPROP)|CONS\.? (DE )?(PROP|COPROP)|CONSORCIO PROP|SUCESION DE |SUC DE )")
    for raw in z.open(m):
        l = raw.decode("latin-1").rstrip("\r\n"); st["read"] += 1; n, nm, gan, iva, mono, emp, act = l[:11], clean(l[11:41]), l[41:43], l[43:45].strip(), l[45:47].strip(), l[48:49], l[49:51]
        if not n.isdigit() or len(l) < 49: st["broken lines"] += 1; continue
        if n[:2] in ("30", "33", "34"):
            if GROUP.match(nm) or len(nm) < 3: st["owners' associations of buildings and estates, left out"] += 1; continue
            b = company_bid("AR-CUIT", n)
            if b in seen: continue
            seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"AR-CUIT:{n}"], "country": "AR", "status": "Active", "employer": emp == "S" or None, "ev": {"src": "ar-arca", "seen": day, "url": U}})); W.put("ids", b, {"id": f"AR-CUIT:{n}", "bid": b, "method": "official_id"}); st["companies"] += 1; continue
        small = len(mono) == 1 and "A" <= mono <= "K"
        if not small and iva not in ("AC", "EX"): st["cooperative members, social schemes and people registered for income only, left out"] += 1; continue
        if GROUP.match(nm): st["owners' associations of buildings and estates, left out"] += 1; continue
        put(n, nm, "ar-arca", U, day=day, legal_form="Sole trader under the simplified scheme" if small else "Sole trader registered for VAT", activity=ACT.get(act) if small else None)
def pe():
    B = "https://www.datosabiertos.gob.pe"; PG = B + "/dataset/padr%C3%B3n-ruc-superintendencia-nacional-de-aduanas-y-de-administraci%C3%B3n-tributaria-sunat"; h = curl(PG, 200).decode("utf-8", "replace")
    if "opendatacommons.org/licenses/by" not in h and "Open Data Commons Attribution" not in h: raise SystemExit("the licence line has changed: nothing written")
    F = {}
    for u in re.findall(r'href="([^"]+\.(?:csv|zip)[^"]*)"', h, re.I):
        k = re.findall(r"(20\d\d)[-_ ]?(0[1-9]|1[0-2])", urllib.parse.unquote(u).split("/")[-1])
        if k: F["".join(k[-1])] = urllib.parse.urljoin(B, u)
    K = sorted(F); last = K[-1]; take = sorted({last, *K[:-1][::-6]}) if not TEST else [last]; print("monthly files", len(K), "read:", take, flush=True)
    who, acts, towns = {}, {}, {}; idx = lambda D, v: D.setdefault(v, len(D))   # tax number -> (last month it was listed as a person with a business, trade, town)
    for k in take:
        p = f"{T}/pe{k}"; curl(F[k], 3000, p); f = open(p, "rb")
        if f.read(2) == b"PK": z = zipfile.ZipFile(p); f = z.open(max(z.infolist(), key=lambda x: x.file_size))
        else: f.seek(0)
        R = csv.reader(io.TextIOWrapper(f, "utf-8", errors="replace", newline="")); H = [x.strip().strip("\ufeff").lower() for x in next(R)]
        if len(H) == 1: R = csv.reader(io.TextIOWrapper(f, "utf-8", errors="replace", newline=""), delimiter="|"); H = H[0].split("|")
        at = lambda *w: next((i for i, x in enumerate(H) if all(y in x for y in w)), None); r_, t_, a4, a3, d_, v_ = at("ruc"), at("tipo"), at("revision4", "principal"), at("revision3", "principal"), at("departamento"), at("provincia"); n = c = 0
        if None in (r_, t_, a3, d_, v_): print(k, "other headings, left aside", H, flush=True); continue
        for x in R:
            n += 1
            if len(x) <= v_ or "CON NEGOCIO" not in x[t_] or not x[r_].isdigit(): continue
            c += 1; a = x[a4] if a4 is not None and x[a4] not in ("", "NO DISPONIBLE") else x[a3]; who[int(x[r_])] = (k, idx(acts, a), idx(towns, (x[v_], x[d_])))
        print(k, "rows", n, "persons with a business", c, "so far", len(who), flush=True); os.unlink(p)
    acts, towns = list(acts), list(towns); p = f"{T}/pe.zip"; curl("https://www2.sunat.gob.pe/padron_reducido_ruc.zip", 3000, p); z = zipfile.ZipFile(p); m = max(z.infolist(), key=lambda x: x.file_size); day = "%d-%02d-%02d" % m.date_time[:3]; MON = "January February March April May June July August September October November December".split()
    for raw in z.open(m):
        l = raw.decode("latin-1").split("|", 4); st["read"] += 1
        if len(l) < 5 or l[0][:2] not in ("10", "15", "17") or not l[0].isdigit(): continue
        w = who.get(int(l[0]))
        if not w: st["persons without a business, or closed before the first file, left out"] += 1; continue
        k, a, t = w; prov, dep = towns[t]; s = l[2].strip().upper(); act = clean(acts[a]).capitalize()
        status = "Active" if s == "ACTIVO" and k == last else "Suspended for a time" if s.startswith("SUSPENSION") else f"Ended (last listed as trading in {MON[int(k[4:]) - 1]} {k[:4]})" if k != last else "Ended"
        if s == "ACTIVO" and k != last: st["still registered, no longer as a business"] += 1
        put(l[0], l[1], "pe-sunat-ruc", PG, status=status, day=day, legal_form="Sole trader", city=clean(prov).title() or None, region=clean(dep).title() or None, activity=act if act not in ("No disponible", "") else None)
def ec():
    PAGE = "https://www.sri.gob.ec/datasets"; B = "https://descargas.sri.gob.ec/download/datosAbiertos/"; L = sorted(set(re.findall(r"SRI_RUC_([^\"/]+?)\.zip", curl(PAGE, 120).decode("utf-8", "replace")))); lic = clean(re.sub(r"<[^>]+>", " ", curl("https://www.sri.gob.ec/datos-abiertos", 120).decode("utf-8", "replace")))
    if len(L) < 24 or "Creative Commons CC BY" not in lic or "permite un uso comercial" not in lic: raise SystemExit("some provinces are missing, or the licence line has changed: nothing written")
    key = lambda n: " ".join(norm(n)); d8 = lambda x: x[:10] if re.match(r"(19|20)\d\d-\d\d-\d\d", x or "") else None; NOT = re.compile(r"SIN ACTIVIDAD|RELACI[OÓ]N DE DEPENDENCIA|EMPLEAD[OA]S? P[UÚ]BLIC|JUBILAD|REMESAS|AMA DE CASA", re.I)
    named, G = set(), {}
    EMPTY = re.compile(r"(SIN NOMBRE|S N|SN|NO TIENE|NINGUNO|NINGUNA|N A|NA|X+|NO|NO APLICA|SIN|NO REGISTRA|SIN NOMBRE COMERCIAL|NO DISPONE|LOCAL COMERCIAL|MATRIZ|OFICINA|DOMICILIO|LOCAL|TIENDA|SUCURSAL)")
    for p in L[:2] if TEST else L:
        f = f"{T}/ec.zip"; curl(B + "SRI_RUC_" + urllib.parse.quote(p) + ".zip", 1800, f); z = zipfile.ZipFile(f)
        for r in csv.DictReader(io.TextIOWrapper(z.open(z.infolist()[0]), "utf-8", errors="replace", newline=""), delimiter="|", quoting=csv.QUOTE_NONE):
            if r["TIPO_CONTRIBUYENTE"] != "PERSONA NATURAL" or len(r["NUMERO_RUC"]) != 13: continue
            st["read"] += 1; ruc = r["NUMERO_RUC"]; o = clean(r["RAZON_SOCIAL"]); k = key(r["NOMBRE_FANTASIA_COMERCIAL"] or "")
            if len(k) >= 3 and not EMPTY.fullmatch(k) and not (sorted(k.split()) == sorted(key(o).split()) or set(k.split()) <= set(key(o).split()) and len(k.split()) > 1): named.add(ruc); G.pop(ruc, None); continue   # ecruc-v1 holds this trader's business under its own name
            s = r["ESTADO_CONTRIBUYENTE"]; end = d8(r["FECHA_SUSPENSION_DEFINITIVA"])
            if ruc in named or ruc in G and r["NUMERO_ESTABLECIMIENTO"] != "1": continue
            if NOT.search(r["ACTIVIDAD_ECONOMICA"] or ""): st["registered without a business, left out"] += 1; continue
            if s != "ACTIVO" and (end or "") < BACK: st["stopped more than five years ago, or no day given: left out"] += 1; continue
            G[ruc] = (o, s, d8(r["FECHA_INICIO_ACTIVIDADES"]), end, r["DESCRIPCION_CANTON_EST"], r["DESCRIPCION_PROVINCIA_EST"], sys.intern(clean(r["ACTIVIDAD_ECONOMICA"]).capitalize()[:120]))
        os.unlink(f); print(p, "traders so far", len(G), dict(st), flush=True)
    for ruc, (o, s, d0, d1, town, prov, act) in G.items():
        if ruc not in named: put(ruc, o, "ec-sri-ruc", PAGE, d0, None if s == "ACTIVO" else d1, "Active" if s == "ACTIVO" else "Ended", legal_form="Sole trader", city=clean(town).title() or None, region=clean(prov).title() or None, activity=act or None)
def do():
    p = f"{T}/do.zip"; curl("https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", 1800, p); z = zipfile.ZipFile(p); m = max(z.infolist(), key=lambda x: x.file_size); day = "%d-%02d-%02d" % m.date_time[:3]
    for l in z.open(m).read().decode("latin-1").split("\n"):
        x = [clean(v) for v in l.strip("\r").split("|")]
        if len(x) != 11 or not re.match(r"\d{11}$", x[0]): continue
        st["read"] += 1; s = x[9].upper()
        if s not in ("ACTIVO", "CESE TEMPORAL"): st["stopped, and the file gives no day: left out"] += 1; continue
        put(x[0], x[1], "do-dgii", "https://dgii.gov.do/herramientas/consultas/Paginas/RNC.aspx", dmy(x[8]), None, "Active" if s == "ACTIVO" else "Suspended for a time", day, legal_form="Sole trader", trading_name=title(x[2]) if len(x[2]) > 2 and x[2] != x[1] else None, activity=x[3].capitalize() or None)
def se():
    K = [k for k, _ in store.ls("src/reg/")]; day = sorted({k.split("/")[2] for k in K if k.count("/") > 3 and k.split("/")[3] == "se"})[-1]; blob = b"".join(store.get(p) for p in sorted(k for k in K if k.startswith(f"src/reg/{day}/se/bolagsverket_bulkfil.zip.part"))); z = zipfile.ZipFile(io.BytesIO(blob))
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="ignore"), delimiter=";"):
        if (r.get("organisationsform") or "").split("$")[0].replace("-ORGFO", "") != "E": continue
        st["read"] += 1; n = re.sub(r"\D", "", (r.get("organisationsidentitet") or "").split("$")[0]); names = (r.get("organisationsnamn") or "").split("|"); end = r.get("avregistreringsdatum") or None; a = (r.get("postadress") or "").split("$") + [""] * 5
        if end and end < BACK: st["stopped more than five years ago: left out"] += 1; continue
        put(n + "|" + names[0].split("$")[0], names[0].split("$")[0], "se-bolagsverket", "https://bolagsverket.se", r.get("registreringsdatum"), end, "Ended" if end else "Active", day, legal_form="Sole trader", city=clean(a[2]).title() or None)
def co():
    S = "https://www.datos.gov.co/resource/"; D = "c82u-588k"; Q = lambda d, q, t=1800, to=None: curl(f"{S}{d}." + ("csv" if to else "json") + "?" + urllib.parse.urlencode(q, safe="$,()'="), t, to)
    if any("Share Alike 4.0" not in json.dumps(json.loads(curl(f"https://api.us.socrata.com/api/catalog/v1?ids={d}", 120))["results"][0]["metadata"].get("license") or "") for d in ("nb3d-v3n7", D)): raise SystemExit("the licence line has changed: nothing written")
    day = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.match(r"(19|20)\d\d(0[1-9]|1[0-2])([0-3]\d)$", x or "") else None; cams = sorted(x["codigo_camara"] for x in json.loads(Q(D, {"$select": "codigo_camara", "$group": "codigo_camara", "$limit": "500"})) if x.get("codigo_camara")); SHOP = set(); f = f"{T}/co.csv"
    def rows(d, cols, w):
        for t in range(8):
            Q(d, {"$select": cols, "$limit": "20000000", "$where": w}, 1800, f); want = int(json.loads(Q(d, {"$select": "count(*) as n", "$where": w}))[0]["n"])
            with open(f, encoding="utf-8", newline="") as h: got = sum(1 for _ in csv.reader(h)) - 1
            if got == want: break
            print("again", got, want, flush=True); time.sleep(10)
        else: raise SystemExit("a chamber does not come whole: nothing written")
        with open(f, encoding="utf-8", newline="") as h: yield from csv.DictReader(h)
    for c in cams[:2] if TEST else cams:
        for r in rows("nb3d-v3n7", "codigo_camara_propietario,matr_cula_propietario", f"codigo_camara='{c}' and matr_cula_propietario is not null"): SHOP.add(f"{r['codigo_camara_propietario']}-{r['matr_cula_propietario']}")
    print("traders with a shop of their own", len(SHOP), flush=True)
    for c in cams[:2] if TEST else cams:
        for r in rows(D, "codigo_camara,camara_comercio,matricula,razon_social,primer_nombre,segundo_nombre,primer_apellido,segundo_apellido,estado_matricula,fecha_matricula,fecha_cancelacion,cod_ciiu_act_econ_pri", f"codigo_camara='{c}' and organizacion_juridica='PERSONA NATURAL'"):
            st["read"] += 1; k = f"{r['codigo_camara']}-{r['matricula']}"; live = r["estado_matricula"] == "ACTIVA"; end = day(r["fecha_cancelacion"])
            if k in SHOP: st["has a shop, held in coshops-v1"] += 1; continue
            if not live and (end or "") < BACK: st["stopped more than five years ago, or no day given: left out"] += 1; continue
            nm = clean(" ".join((r["primer_nombre"], r["segundo_nombre"], r["primer_apellido"], r["segundo_apellido"]))) if r["primer_nombre"] and r["primer_apellido"] else clean(r["razon_social"])
            put(None, nm, "co-rues-comerciantes", "https://www.datos.gov.co/d/c82u-588k", day(r["fecha_matricula"]), None if live else end, "Active" if live else "Ended", number=("CO-MAT", k), legal_form="Registered sole trader", region=clean(r["camara_comercio"]).title() or None, activity_code=r["cod_ciiu_act_econ_pri"] or None)
def tw():   # the business has a name and a number of its own: neither is its owner's
    p = f"{T}/tw.zip"; curl("https://eip.fia.gov.tw/data/BGMOPEN1.zip", 1800, p); z = zipfile.ZipFile(p); roc = lambda d: f"{int(d[:3]) + 1911}-{d[3:5]}-{d[5:7]}" if re.fullmatch(r"\d{7}", d or "") else None
    for r in csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))), encoding="utf-8-sig", errors="replace", newline="")):
        if len(r) < 9 or not re.fullmatch(r"\d{8}", r[1]): continue
        st["read"] += 1; by["form " + r[6].strip()[:14]] += 1
        if "獨資" not in r[6]: continue
        put(None, r[3], "tw-mof", "https://data.gov.tw/dataset/9400", roc(r[5].strip()), number=("TW-BAN", r[1]), legal_form="Sole proprietorship", city=clean(r[0])[:3] or None, activity_code=clean(r[8]) or None)
def md():   # the state number of an enterprise (thirteen digits that begin with 1) is not its owner's personal number
    import openpyxl
    t = curl("https://dataset.gov.md/ro/dataset/11736-date-din-registrul-de-stat-al-unitatilor-de-drept-privind-intreprinderile-inregistrate-in-repu", 300).decode("utf-8", "replace"); L = sorted(set(re.findall(r'href="(https://[^"]+/company_(\d{4}\.\d\d\.\d\d)\.xlsx)"', t)), key=lambda x: x[1]); p = f"{T}/md.xlsx"; curl(L[-1][0], 1800, p); day = L[-1][1].replace(".", "-"); d10 = lambda x: x[:10] if OK.match(x[:10]) else dmy(x[:10])
    s = openpyxl.load_workbook(p, read_only=True).worksheets[0]; s.reset_dimensions(); H = False
    for r in s.iter_rows(values_only=True):
        r = ["" if x is None else str(x).strip() for x in r] + [""] * 12
        if not H: H = r[0].startswith("IDNO"); continue
        n = re.sub(r"\D", "", r[0]); f = " ".join(norm(r[3])); st["read"] += 1
        if not re.fullmatch(r"1\d{12}", n) or not ("INDIVIDUAL" in f or "TARANEASCA" in f): continue
        end = d10(r[10])
        if end and end < BACK: st["stopped more than five years ago: left out"] += 1; continue
        ad = [x.strip() for x in r[4].split(",")]; put(None, r[2], "md-asp", "https://dataset.gov.md", d10(r[1]), end, "Ended" if end else "Active", day, number=("MD-IDNO", n), legal_form="Farm run by one household" if "TARANEASCA" in f else "Individual enterprise", city=(ad[1] if len(ad) > 1 and ad[0].startswith("MD-") else ad[0]).title()[:40] or None)
def si():   # the tax office's daily lists: legal persons, and persons who carry on a business. The register number is the business's own; a person's tax number is not kept
    U = "https://www.fu.gov.si/e_storitve/seznami_davcnih_zavezancev"; h = curl(U, 300).decode("utf-8", "replace"); L = {k: urllib.parse.urljoin(U, m[1]) for k in ("PO", "DEJ") for m in [re.search(r"""href=["']([^"']+zavezanci_%s[^"']*csv\.zip)["']""" % k, h, re.I)] if m}
    town = lambda a: (lambda m: clean(m[1]).title() if m else None)(re.search(r"\b\d{4} ([^,\d]{2,40})$", clean(a)))
    for k in ("PO", "DEJ"):
        p = f"{T}/si.zip"; curl(L[k], 900, p); z = zipfile.ZipFile(p); m = z.infolist()[0]; day = "%d-%02d-%02d" % m.date_time[:3]
        for r in csv.DictReader(io.TextIOWrapper(z.open(m), "utf-8-sig", errors="replace", newline=""), delimiter=";"):
            r = {clean(a): clean(b) for a, b in r.items() if a and isinstance(b, str)}; st["read"] += 1; n = re.sub(r"\D", "", r.get("Matična številka", ""))[:7]; nm = r.get("Ime zavezanca", "")
            if len(n) != 7: st["no register number: left out"] += 1; continue
            if k == "DEJ": put(None, nm, "si-furs", U, day=day, number=("SI-MAT", n), legal_form="Sole trader", city=town(r.get("Naslov zavezanca")), activity_code=r.get("Šifra dejavnosti")); continue
            b = company_bid("SI-MAT", n); t = re.sub(r"\D", "", r.get("Davčna številka zavezanca", ""))
            if b in seen or len(nm) < 3: st["a further unit of the same company"] += 1; continue
            seen.add(b); ids = [f"SI-MAT:{n}"] + ([f"SI-TAX:{t}"] if len(t) == 8 else []); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": ids, "country": "SI", "status": "Active", "city": town(r.get("Naslov zavezanca")), "activity_code": r.get("Šifra dejavnosti"), "ev": {"src": "si-furs", "seen": day, "url": U}})); st["companies"] += 1
            for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
def de():   # registered merchants (eingetragener Kaufmann, e.K.): a commercial register entry, open to everybody, that names its owner. Those struck off before the file was read are older than five years
    import bz2, subprocess
    F = f"{T}/de.bz2"; MONTHS = "January February March April May June July August September October November December".split(); SOLE = re.compile(r"\bE\.? ?K(FM|FR|FFR)?\.?(\s*[,(]|$)|\bEINGETRAGENER? KAUF(MANN|FRAU)", re.I)
    for t in range(20):
        subprocess.run(["curl", "-sSL", "-C", "-", "--retry", "3", "-A", UA, "-o", F, "https://daten.offeneregister.de/de_companies_ocdata.jsonl.bz2"])
        if os.path.exists(F) and os.path.getsize(F) >= 260_455_433: break
        time.sleep(10)
    else: raise SystemExit("file not complete")
    for line in bz2.open(F, "rt", encoding="utf-8"):
        if '"Inhaber"' not in line and not re.search(r"e\.? ?K|Kaufmann|Kauffrau", line, re.I): continue
        r = json.loads(line); a = r.get("all_attributes") or {}; n0 = clean(a.get("native_company_number")); nm = clean(r.get("name")); off = [o for o in r.get("officers") or [] if o.get("position") == "Inhaber" and not o.get("end_date") and len(clean(o.get("name"))) > 4]
        if not n0 or not (SOLE.search(nm) or off): continue
        st["read"] += 1; ret = (r.get("retrieved_at") or "")[:7]; asof = f"{MONTHS[int(ret[5:7]) - 1]} {ret[:4]}" if re.match(r"\d{4}-\d\d$", ret) else "2019"
        if r.get("current_status") != "currently registered": st["struck off before 2019: left out"] += 1; continue
        n = st["private traders"]; put(None, nm, "de-offeneregister", "https://offeneregister.de", status=f"Registered (as read in {asof})", day=ret or "2019-02", number=("DE-HR", n0), legal_form="Registered merchant", city=clean(a.get("registered_office")) or None)
        if st["private traders"] == n: continue
        ev = {"src": "de-offeneregister", "seen": ret or "2019-02"}
        for o in off[:2]:
            on = clean(o["name"]); x = person_bid(f"DE-PERSON-LOCAL:{n0.upper()}|{' '.join(norm(on)) or on}"); W.put("entities", x, {"bid": x, "kind": "person", "name": on, "method": "unresolved_local"}); st["owners named"] += 1
            link(W, {"from": x, "to": LASTB[0], "type": "controls", "share_pct": 100 if len(off) == 1 else None, "control": ["sole owner of the business"], "role": "Owner (registered merchant)", "status": "active", "basis": "source_states", "conf": 0.9, "method": "register_number", "ev": ev})
{"ar": ar, "pe": pe, "ec": ec, "do": do, "se": se, "co": co, "tw": tw, "md": md, "de": de, "si": si}[C]()
print(C, dict(st), by.most_common(6), flush=True)
if not TEST and st["private traders"] < {"ar": 4_000_000, "pe": 2_200_000, "ec": 800_000, "do": 80_000, "se": 300_000, "co": 500_000, "tw": 300_000, "md": 20_000, "de": 50_000, "si": 80_000}[C]: raise SystemExit("too few: nothing written")
W.close(dict(st))
