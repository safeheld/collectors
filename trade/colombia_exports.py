"""Colombia DIAN export declarations (public flat files, 2019 onwards).
Keeps company-level trade facts only: exporter (name, NIT), foreign buyer (name, address, city), destination,
HS code, description, value, weight, date. Rows where exporter or buyer is a natural person are reduced to
the company side only; individual names, officials' names and ID numbers of people are never stored.
Usage: colombia_exports.py YEAR"""
import io, os, re, sys, json, gzip, time, tempfile, urllib.request
import py7zr, openpyxl
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
YEAR = sys.argv[1]
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
html = get("https://www.dian.gov.co/dian/cifras/Paginas/Registro-de-las-Declaraciones-de-Impo-Expo.aspx").decode("utf-8", "ignore")
links = sorted(set(l for l in re.findall(r'href="([^"]+\.zip)"', html, re.I) if "xport" in l and YEAR in l))
print("files for", YEAR, len(links))
KEEP = {"C11RAZONSOCIALEXPORTAD": "exp", "C18NUMIDENTIFEXPORT": "exp_nit", "C38RAZONSOCIAL": "buyer",
        "C39DOMICILIODESTINATARIO": "buyer_addr", "C40CIUDAD": "buyer_city", "COD INT PAIS DESTINO FINAL C70": "dest",
        "C99SUBPARTIDA": "hs", "C112 DESCRIPCION": "desc", "C110 VALOR FOB U$": "fob", "C109 PESO NETO KGS.": "kg",
        "C83 FECHA ACEPTACIN": "date", "C177 NO. DEX": "dex", "C4NUMFORMULARIO": "form", "C98 NO. SERIE": "serie",
        "C67 CD. MODO TRANSPORTE": "mode", "C54 CD. TIPO EMBARQUE": "ship"}
PERSON_EXP = ["C7PRIMERAPELLIDO", "C9PRIMERNOMBRE"]; PERSON_BUY = ["C34PRIMERAPELLIDO", "C36PRIMERNOMBRE"]
total = 0
for i, l in enumerate(links):
    u = (l if l.startswith("http") else "https://www.dian.gov.co" + l).replace(" ", "%20")
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", urllib.request.unquote(u.rsplit("/", 1)[-1].rsplit(".", 1)[0]))[:80]
    try:
        raw = get(u); d = tempfile.mkdtemp(); p = d + "/a"
        open(p, "wb").write(raw)
        if raw[:2] == b"PK":
            import zipfile; zipfile.ZipFile(p).extractall(d + "/x")
        else:
            with py7zr.SevenZipFile(p) as z: z.extractall(d + "/x")
        out = []
        for root, _, files in os.walk(d + "/x"):
            for f in files:
                fp = os.path.join(root, f)
                if f.lower().endswith(".xlsx"):
                    wb = openpyxl.load_workbook(fp, read_only=True)
                    for ws in wb.worksheets:
                        it = ws.iter_rows(values_only=True); hdr = [str(h).strip() if h else "" for h in next(it)]
                        ix = {h: k for k, h in enumerate(hdr)}
                        for r in it:
                            g = lambda c: (r[ix[c]] if c in ix and ix[c] < len(r) else None)
                            rec = {v: g(k) for k, v in KEEP.items() if g(k) not in (None, "")}
                            if any(g(c) for c in PERSON_EXP): rec.pop("exp", None); rec.pop("exp_nit", None)
                            if any(g(c) for c in PERSON_BUY): rec.pop("buyer", None); rec.pop("buyer_addr", None)
                            for k in ("date",):
                                if k in rec: rec[k] = str(rec[k])[:10]
                            if rec.get("exp") or rec.get("buyer"): out.append(rec)
        body = gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False, default=str) for x in out) + "\n").encode())
        try: store.put(f"oe/co-exp-{name}.jl.gz", body)
        except SystemExit: print("upload failed", name, len(body), flush=True); continue
        total += len(out)
        print(i + 1, name, len(out), flush=True)
    except Exception as e:
        print(i + 1, name, "error", repr(e)[:200], flush=True)
print("year", YEAR, "rows", total)
