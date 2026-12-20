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
import csv as _csvmod; _csvmod.field_size_limit(sys.maxsize)
links = sorted(set(l for l in re.findall(r'href="([^"]+\.zip)"', html, re.I) if "exportaciones" in urllib.request.unquote(l.rsplit("/", 1)[-1]).lower() and YEAR in l))
print("files for", YEAR, len(links))
KEEP = {"C11RAZONSOCIALEXPORTAD": "exp", "C18NUMIDENTIFEXPORT": "exp_nit", "C38RAZONSOCIAL": "buyer",
        "C39DOMICILIODESTINATARIO": "buyer_addr", "C40CIUDAD": "buyer_city", "COD INT PAIS DESTINO FINAL C70": "dest",
        "C99SUBPARTIDA": "hs", "C112 DESCRIPCION": "desc", "C110 VALOR FOB U$": "fob", "C109 PESO NETO KGS.": "kg",
        "C83 FECHA ACEPTACIN": "date", "C177 NO. DEX": "dex", "C4NUMFORMULARIO": "form", "C98 NO. SERIE": "serie",
        "C67 CD. MODO TRANSPORTE": "mode", "C54 CD. TIPO EMBARQUE": "ship"}
PERSON_EXP = ["C7PRIMERAPELLIDO", "C9PRIMERNOMBRE"]; PERSON_BUY = ["C34PRIMERAPELLIDO", "C36PRIMERNOMBRE"]
# Column headers vary between months; match on the DIAN box number (e.g. C38) instead of the exact text.
CODE = {11: "exp", 18: "exp_nit", 38: "buyer", 39: "buyer_addr", 40: "buyer_city", 70: "dest", 99: "hs", 112: "desc",
        110: "fob", 109: "kg", 83: "date", 177: "dex", 4: "form", 98: "serie", 67: "mode", 54: "ship"}
PCODE_EXP, PCODE_BUY = {7, 9}, {34, 36}
import unicodedata
def _n(h): return unicodedata.normalize("NFKD", str(h or "")).encode("ascii", "ignore").decode().upper()
KW = [("exp_nit", lambda h: "NIT" in h and "EXPORT" in h or ("IDENTIFICACION" in h and "EXPORT" in h)),
      ("exp", lambda h: ("RAZON SOCIAL" in h or "NOMBRE" in h) and "EXPORT" in h),
      ("buyer", lambda h: ("RAZON SOCIAL" in h or "NOMBRE" in h) and ("DESTINATARIO" in h or "IMPORTADOR" in h or "COMPRADOR" in h)),
      ("buyer_city", lambda h: "CIUDAD" in h and ("DESTINATARIO" in h or "IMPORTADOR" in h)),
      ("dest", lambda h: "PAIS" in h and "DESTINO" in h and ("CODIGO" in h or "COD" in h)),
      ("dest_name", lambda h: "PAIS" in h and "DESTINO" in h and "NOMBRE" in h),
      ("hs", lambda h: "SUBPARTIDA" in h and "CODIGO" in h),
      ("desc", lambda h: "DESCRIPCION" in h and "MERCANCIA" in h),
      ("fob", lambda h: "FOB" in h and ("USD" in h or "DOLAR" in h or "US" in h)),
      ("kg", lambda h: "PESO" in h and "NETO" in h),
      ("date", lambda h: h.startswith("FECHA") and ("PRESENTACION" in h or "ACEPTACION" in h)),
      ("dex", lambda h: "IDENTIFICADOR DOCUMENTO" in h)]
BIZ = re.compile(r"\b(LTD|LIMITED|LLC|INC|CORP|CORPORATION|CO|COMPANY|SA|S A|SAS|SRL|SL|SPA|GMBH|AG|BV|NV|AB|AS|OY|KG|SARL|SAC|CIA|LTDA|EIRL|PTY|PLC|LLP|GROUP|TRADING|IMPORT|IMPORTS|EXPORT|FOODS|INTERNATIONAL|INDUSTRIES|DISTRIBUTORS?)\b")
def kwmap(hdr):
    m = {}
    for k, h in enumerate(hdr):
        H = _n(h)
        for name, test in KW:
            if name not in m and test(H): m[name] = k; break
    return m if ("exp" in m or "exp_nit" in m) and len(m) >= 4 else None
def boxno(h):
    m = re.search(r"\bC\s?(\d{1,3})", h.upper()); return int(m.group(1)) if m else None
total = 0
DIAG = []
for i, l in enumerate(links):
    u = (l if l.startswith("http") else "https://www.dian.gov.co" + l).replace(" ", "%20")
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", urllib.request.unquote(u.rsplit("/", 1)[-1].rsplit(".", 1)[0]))[:80]
    try:
        d = tempfile.mkdtemp(); raw = get(u); p = d + "/a"
        open(p, "wb").write(raw)
        if raw[:2] == b"PK":
            import zipfile; zipfile.ZipFile(p).extractall(d + "/x")
        else:
            with py7zr.SevenZipFile(p) as z: z.extractall(d + "/x")
        gzp = d + "/out.jl.gz"; gz = gzip.open(gzp, "wt", encoding="utf-8"); cnt = [0]
        class _Out:
            def append(self, x): gz.write(json.dumps(x, ensure_ascii=False, default=str) + "\n"); cnt[0] += 1
            def __bool__(self): return cnt[0] > 0
            def __len__(self): return cnt[0]
        out = _Out()
        def take(hdr, it):
            hdr = [str(h).strip() if h else "" for h in hdr]; bx = {}
            for k, h in enumerate(hdr):
                n = boxno(h)
                if n is not None and n not in bx: bx[n] = k
            # destination: prefer the international (ISO) country code column over DIAN's own numeric code
            for k, h in enumerate(hdr):
                H = h.upper()
                if "COD INT" in H and "DESTINO" in H: bx[70] = k
            if not any(n in bx for n in (11, 38)): print("  unmatched header", [h[:30] for h in hdr[:12]], flush=True); return
            for r in it:
                g = lambda n: (r[bx[n]] if n in bx and bx[n] < len(r) else None)
                rec = {v: g(n) for n, v in CODE.items() if g(n) not in (None, "")}
                if any(g(n) for n in PCODE_EXP): rec.pop("exp", None); rec.pop("exp_nit", None)
                if any(g(n) for n in PCODE_BUY): rec.pop("buyer", None); rec.pop("buyer_addr", None)
                if "date" in rec: rec["date"] = str(rec["date"])[:10]
                if rec.get("exp") or rec.get("buyer"): out.append(rec)
        kinds = []
        for root, _, files in os.walk(d + "/x"):
            for f in files:
                fp = os.path.join(root, f); ext = f.lower().rsplit(".", 1)[-1]; kinds.append(ext)
                if ext in ("xlsx", "xlsm"):
                    wb = openpyxl.load_workbook(fp, read_only=True)
                    for ws in wb.worksheets:
                        ws.reset_dimensions()   # some files store a wrong sheet size, which hides most columns
                        it = ws.iter_rows(values_only=True)
                        # header may sit below title rows: take the first row that carries DIAN box numbers
                        for ri, hdr in enumerate(it):
                            if sum(1 for h in hdr if h and boxno(str(h)) is not None) >= 5: take(hdr, it); break
                            km = kwmap([str(h) if h is not None else "" for h in hdr])
                            if km:
                                if not DIAG: print("  keyword header", sorted(km), [str(h)[:28] for h in hdr if h is not None], flush=True)
                                for r in it:
                                    rec = {nm: r[k] for nm, k in km.items() if k < len(r) and r[k] not in (None, "")}
                                    if "dest" in rec and len(str(rec["dest"])) != 2: rec["dest_code"] = rec.pop("dest")
                                    if "date" in rec: rec["date"] = str(rec["date"])[:10].replace("-", "")
                                    # no person-name columns in this layout: keep an exporter only with a company NIT (9 digits, starts 8 or 9)
                                    nit = re.sub(r"\D", "", str(rec.get("exp_nit") or "").split(".")[0])
                                    if not (len(nit) == 9 and nit[0] in "89"): rec.pop("exp", None); rec.pop("exp_nit", None)
                                    else: rec["exp_nit"] = nit
                                    if rec.get("buyer") and not BIZ.search(_n(rec["buyer"])): rec.pop("buyer", None)
                                    if rec.get("exp") or rec.get("buyer") or rec.get("exp_nit"): out.append(rec)
                                break
                            if ri < 2 and not DIAG: print("  row", ri, "cells", len(hdr), [str(h)[:24] for h in hdr[:10] if h is not None and not any(ch.isdigit() for ch in str(h))], flush=True)
                            if ri > 30: break
                        DIAG.append(1) if not out else None
                elif ext in ("csv", "txt", "dat"):
                    import csv as _csv
                    raw_t = open(fp, "rb").read().decode("latin-1")
                    delim = max([";", "|", "\t", ","], key=lambda c: raw_t[:5000].count(c))
                    rows_it = _csv.reader(io.StringIO(raw_t), delimiter=delim)
                    for hdr in rows_it:
                        if sum(1 for h in hdr if h and boxno(h) is not None) >= 5: take(hdr, rows_it); break
                elif ext == "xls":
                    import xlrd
                    for sh in xlrd.open_workbook(fp).sheets():
                        it = (sh.row_values(i) for i in range(sh.nrows))
                        for hdr in it:
                            if sum(1 for h in hdr if h and boxno(str(h)) is not None) >= 5: take([str(h) for h in hdr], it); break
        if not out: print("  file types", sorted(set(kinds)), flush=True)
        gz.close(); body = open(gzp, "rb").read()
        try: store.put(f"oe/co-exp-{name}.jl.gz", body)
        except SystemExit: print("upload failed", name, len(body), flush=True); continue
        total += len(out)
        print(i + 1, name, len(out), flush=True)
    except Exception as e:
        print(i + 1, name, "error", repr(e)[:200], flush=True)
    finally:
        import shutil; shutil.rmtree(d, ignore_errors=True) if "d" in dir() else None
print("year", YEAR, "rows", total)
