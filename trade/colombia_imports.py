"""Colombia DIAN import declarations (public flat files). Who buys from abroad, what, from which country, and the foreign supplier's own web domain and address.
The files do not print the supplier's name. They give its email: only the part after the @ is kept, and only when it is a company's own domain, never a personal mail service.
Importers are companies only (a company tax number: 9 digits starting 8 or 9). No person's name, email, phone or number is stored.
A declaration is printed once per description line with its full value and weight each time, so each declaration is counted once.
One line per importer, supplier, country and product in each file. Prints counts and headers only. Usage: colombia_imports.py YEAR [names of files, separated by commas]"""
import collections, csv, gzip, io, json, os, re, shutil, sys, tempfile, unicodedata, urllib.request, zipfile
import py7zr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
YEAR = sys.argv[1]; UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}; csv.field_size_limit(sys.maxsize)
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()
html = get("https://www.dian.gov.co/dian/cifras/Paginas/Registro-de-las-Declaraciones-de-Impo-Expo.aspx").decode("utf-8", "ignore")
links = sorted({l for l in re.findall(r'href="([^"]+\.(?:zip|7z))"', html, re.I) if "importaciones" in urllib.request.unquote(l.rsplit("/", 1)[-1]).lower() and YEAR in urllib.request.unquote(l.rsplit("/", 1)[-1])}); print("files for", YEAR, len(links), flush=True)
FREE = re.compile(r"^(gmail|googlemail|hotmail|outlook|live|msn|yahoo|ymail|rocketmail|icloud|me|mac|aol|qq|163|126|sina|sohu|foxmail|139|aliyun|naver|daum|hanmail|gmx|web|mail|protonmail|proton|yandex|zoho|terra|uol|bol|libero|orange|wanadoo|free|laposte|t-online|une|etb|telecom|noreply|correo|email|vip|263|21cn|yeah|tom|rediffmail|hinet|seed|btinternet|comcast|verizon|att|sbcglobal|bellsouth|cox)\.")
def norm(h): return re.sub(r"[^A-Z0-9]+", " ", unicodedata.normalize("NFKD", str(h or "")).encode("ascii", "ignore").decode().upper()).strip()
RULES = [("form", lambda h: h.startswith("NUMERO") and "FORMULARIO" in h and "ANTERIOR" not in h), ("nit", lambda h: "NIT" in h.split() and "IMPORTADOR" in h or ("IDENTIFICACION" in h and "IMPORTADOR" in h)), ("imp", lambda h: ("RAZON SOCIAL" in h or "NOMBRE" in h) and "IMPORTADOR" in h),
         ("sup", lambda h: ("RAZON SOCIAL" in h or "NOMBRE" in h) and ("EXPORTADOR" in h or "PROVEEDOR" in h)), ("addr", lambda h: "DIRECCION" in h and ("EXPORTADOR" in h or "PROVEEDOR" in h)), ("mail", lambda h: "MAIL" in h and ("PROVEEDOR" in h or "EXPORTADOR" in h)),
         ("city", lambda h: h == "CIUDAD" or "CIUDAD" in h and "EXPORTADOR" in h), ("ctry", lambda h: "PAIS EXPORTADOR" in h), ("orig", lambda h: "PAIS" in h and "ORIGEN" in h), ("hs", lambda h: "SUBPARTIDA" in h and "ARANCEL" in h), ("fob", lambda h: "VALOR FOB" in h), ("kg", lambda h: "PESO NETO" in h), ("date", lambda h: "FECHA LEVANTE" in h or "FECHA ACEPTACION" in h)]
def cols(hdr):
    m = {}
    for k, h in enumerate(hdr):
        H = norm(h)
        for n, t in RULES:
            if n not in m and t(H): m[n] = k; break
    return m if "nit" in m and ("mail" in m or "sup" in m or "ctry" in m) else None
def fl(x):
    try: return float(str(x).replace(",", ".")) if x not in (None, "") else 0.0
    except ValueError: return 0.0
def domain(x):
    m = re.search(r"@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)", str(x or "")); d = m.group(1).lower().strip(".") if m else None
    return None if not d or len(d) < 5 or FREE.match(d) or not re.search(r"\.[a-z]{2,}$", d) else d
def big(fp):   # the rows of a workbook too large for the fast reader, one row in memory at a time
    from lxml import etree
    Z = zipfile.ZipFile(fp); N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; S = []
    if "xl/sharedStrings.xml" in Z.namelist():
        for _, e in etree.iterparse(Z.open("xl/sharedStrings.xml"), tag=N + "si", huge_tree=True):
            S.append("".join(x.text or "" for x in e.iter(N + "t"))); e.clear()
            while e.getprevious() is not None: del e.getparent()[0]
    def rows(name):
        for _, e in etree.iterparse(Z.open(name), tag=N + "row", huge_tree=True):
            R, k = [], -1
            for x in e:
                ref = x.get("r")
                if ref:
                    k = 0
                    for ch in ref:
                        if ch.isdigit(): break
                        k = k * 26 + ord(ch) - 64
                    k -= 1
                else: k += 1
                v = x.find(N + "v"); y = x.get("t"); w = v.text if v is not None else None
                if y == "s" and w is not None: w = S[int(w)]
                elif y == "inlineStr": w = "".join(z.text or "" for z in x.iter(N + "t"))
                while len(R) <= k: R.append(None)
                R[k] = w
            e.clear()
            while e.getprevious() is not None: del e.getparent()[0]
            yield R
    return [rows(n) for n in sorted(Z.namelist()) if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
ONLY = set(sys.argv[2].split(",")) if len(sys.argv) > 2 and sys.argv[2] else None
SKIP = {x[1:] for x in ONLY or [] if x.startswith("-")}; ONLY = {x for x in ONLY or [] if not x.startswith("-")} or None   # a minus in front of a name: all files but that one
if ONLY == {"missing"}:   # only what is not held yet
    ONLY = None; SKIP |= {re.search(r"co-imp-(.*)\.jl\.gz$", k).group(1) for k, _ in store.ls("oe/") if re.search(r"co-imp-.*\.jl\.gz$", k)}; print("held already", len(SKIP), flush=True)
total = collections.Counter(); shown = 0
for i, l in enumerate(links):
    u = (l if l.startswith("http") else "https://www.dian.gov.co" + l).replace(" ", "%20"); name = re.sub(r"[^A-Za-z0-9._-]+", "-", unicodedata.normalize("NFKD", urllib.request.unquote(u.rsplit("/", 1)[-1].rsplit(".", 1)[0])).encode("ascii", "ignore").decode())[:80]
    if ONLY and name not in ONLY or name in SKIP: continue
    d = tempfile.mkdtemp(); A = {}; seen = set(); st = collections.Counter()
    try:
        p = d + "/a"; open(p, "wb").write(get(u))
        zipfile.ZipFile(p).extractall(d + "/x") if open(p, "rb").read(2) == b"PK" else py7zr.SevenZipFile(p).extractall(d + "/x")
        def take(it):
            global shown
            for ri, hdr in enumerate(it):
                m = cols(hdr)
                if m: break
                if ri > 30: st["no_header"] += 1; return
            else: return
            if shown < 2: shown += 1; print("  columns", {n: norm(hdr[k])[:30] for n, k in m.items()}, flush=True)
            for r in it:
                g = lambda n: r[m[n]] if n in m and m[n] < len(r) else None
                nit = re.sub(r"\D", "", str(g("nit") or "").split(".")[0]); st["rows"] += 1
                if not (len(nit) == 9 and nit[0] in "89"): st["importer_not_a_company"] += 1; continue
                dom = domain(g("mail")); st["with_supplier_domain"] += bool(dom); sup = str(g("sup") or "").strip()[:160] or None
                hs = re.sub(r"\D", "", str(g("hs") or "").split(".")[0]); hs = (hs.zfill(10) if len(hs) == 9 else hs)[:6]; ct = str(g("ctry") or "").split(".")[0].strip()
                a = A.setdefault((nit, dom, sup, ct, hs), {"n": 0, "fob": 0.0, "kg": 0.0, "f": "9", "l": "0", "orig": collections.Counter()}); fm = g("form"); u = (str(fm), hs, str(g("fob")), str(g("kg"))) if fm not in (None, "") else None
                if u is None or u not in seen: a["n"] += 1; a["fob"] += fl(g("fob")); a["kg"] += fl(g("kg")); st["declarations"] += 1; u and seen.add(u)
                dt = re.sub(r"\D", "", str(g("date") or "").split(".")[0])[:8]
                if len(dt) == 8: a["f"] = min(a["f"], dt); a["l"] = max(a["l"], dt)
                if g("orig"): a["orig"][str(g("orig")).split(".")[0]] += 1
                if g("imp") and "imp" not in a: a["imp"] = str(g("imp"))[:160]
                if dom and g("addr") and "addr" not in a: a["addr"] = str(g("addr"))[:160]; a["city"] = str(g("city") or "")[:60]
        for root, _, fs in os.walk(d + "/x"):
            for f in fs:
                fp = os.path.join(root, f); e = f.lower().rsplit(".", 1)[-1]
                if e in ("xlsx", "xlsm"):
                    import python_calamine
                    try: wb = python_calamine.CalamineWorkbook.from_path(fp); sheets = [wb.get_sheet_by_name(s).iter_rows() for s in wb.sheet_names]
                    except python_calamine.CalamineError as x:   # too many cells, or a packing fault the fast reader refuses
                        if not re.search("Cell limit|Zip", type(x).__name__ + str(x)): raise
                        sheets = big(fp); st["read_row_by_row"] += 1
                    for s in sheets: take(s)
                elif e in ("csv", "txt", "dat"):
                    s = open(fp, "rb").read(5000).decode("latin-1"); take(csv.reader(open(fp, encoding="latin-1", newline=""), delimiter=max(";|\t,", key=s.count)))
                elif e == "xls":
                    import xlrd
                    for sh in xlrd.open_workbook(fp).sheets(): take(sh.row_values(q) for q in range(sh.nrows))
                else: st["other_" + e] += 1
        if A:
            body = "\n".join(json.dumps({"nit": k[0], "dom": k[1], "sup": k[2], "ctry": k[3], "hs": k[4], **{x: v for x, v in a.items() if x != "orig"}, "fob": round(a["fob"]), "kg": round(a["kg"]), "orig": a["orig"].most_common(1)[0][0] if a["orig"] else None}, ensure_ascii=False) for k, a in A.items())
            store.put(f"oe/co-imp-{name}.jl.gz", gzip.compress((body + "\n").encode()))
        total += st; print(i + 1, name, dict(st), "lines", len(A), "usd m", round(sum(a["fob"] for a in A.values()) / 1e6),  "domains", len({k[1] for k in A if k[1]}), flush=True)
    except (Exception, SystemExit) as e: print(i + 1, name, "error", type(e).__name__, str(e)[:120], flush=True)
    finally: shutil.rmtree(d, ignore_errors=True)
print("year", YEAR, dict(total)); assert total["rows"] or not links or SKIP
