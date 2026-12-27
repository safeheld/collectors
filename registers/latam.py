"""Latin America's published tax registers. look: sizes and counts only, nothing saved.
ar  Argentina, ARCA: whole file of registered taxpayers with names (weekly)      https://www.arca.gob.ar/genericos/cInscripcion/archivoCompleto.asp
pe  Peru, SUNAT: reduced register (names, status) and the monthly open data file (activity, staff, legal form; ODC-By)
py  Paraguay, DNIT: RUC list, ten files                                          https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias
do  Dominican Republic, DGII: RNC list"""
import collections, io, os, re, ssl, subprocess, sys, time, urllib.parse, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Buckingham company register reader"}
T = os.environ.get("RUNNER_TEMP") or "/tmp"
def page(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read().decode("utf-8", "replace")
def fetch(u, name):
    p = f"{T}/{name}"
    for i in range(4):
        r = subprocess.run(["curl", "-sSL", "--fail", "-A", UA["User-Agent"], "--retry", "3", "--connect-timeout", "40", "-C", "-", "-o", p, u], capture_output=True, text=True)
        if r.returncode in (0, 33): return p
        print(name, "try", i, "curl", r.returncode, r.stderr[-160:].strip(), flush=True); time.sleep(20)
    raise SystemExit(f"{name}: the site does not give the file")
def pe_open():   # newest monthly open data file, from the dataset's own page
    h = page("https://www.datosabiertos.gob.pe/dataset/padr%C3%B3n-ruc-superintendencia-nacional-de-aduanas-y-de-administraci%C3%B3n-tributaria-sunat")
    L = re.findall(r'href="([^"]+\.(?:csv|zip)[^"]*)"', h, re.I); print("pe open files listed", len(L), flush=True)
    key = lambda u: max(re.findall(r"20\d{2}[-_]?\d{2}", urllib.parse.unquote(u).split("/")[-1]) or [""], key=lambda x: re.sub(r"\D", "", x))
    L.sort(key=lambda u: re.sub(r"\D", "", key(u))); return [urllib.parse.urljoin("https://www.datosabiertos.gob.pe/", u) for u in L]
def shape(line): return re.sub(r"[A-Za-zÀ-ÿ]", "a", re.sub(r"\d", "9", line))[:260]
def look(k):
    if k == "ar":
        z = zipfile.ZipFile(fetch("https://www.afip.gob.ar/genericos/cInscripcion/archivos/apellidoNombreDenominacion.zip", "ar.zip"))
        for n in z.infolist(): print("ar", n.filename, n.file_size, n.date_time, flush=True)
        c = collections.Counter(); m = collections.Counter(); n = 0
        with z.open(max(z.infolist(), key=lambda x: x.file_size)) as f:
            for b in f:
                l = b.decode("latin-1").rstrip("\r\n"); n += 1
                if n < 4: print("shape", len(l), shape(l))
                c[l[:2]] += 1; m[("company" if l[:2] in ("30", "33", "34") else "person", l[41:43], l[43:45], l[45:47].strip() not in ("NI", "") and "mono", l[48:49])] += 1
        print("ar rows", n, c.most_common(20)); [print("  ", k, v) for k, v in m.most_common(60)]
    if k == "pe":
        z = zipfile.ZipFile(fetch("https://www2.sunat.gob.pe/padron_reducido_ruc.zip", "pe.zip")); c = collections.Counter(); s = collections.Counter(); n = 0
        for i in z.infolist(): print("pe", i.filename, i.file_size, i.date_time, flush=True)
        with z.open(max(z.infolist(), key=lambda x: x.file_size)) as f:
            for b in f:
                l = b.decode("latin-1").rstrip("\r\n"); n += 1
                if n == 1: print("header", l); continue
                if n < 4: print("shape", shape(l))
                p = l.split("|"); c[l[:2]] += 1; s[(l[:2], p[2] if len(p) > 2 else "?", p[3] if len(p) > 3 else "?")] += 1
        print("pe rows", n, c.most_common(12)); [print("  ", k, v) for k, v in s.most_common(50)]
    if k == "peopen":
        L = pe_open(); print(*[u.split("/")[-1] for u in L[-4:]], sep="\n")
        p = fetch(L[-1], "peopen.bin"); print("size", os.path.getsize(p)); f = open(p, "rb")
        if f.read(2) == b"PK": z = zipfile.ZipFile(p); f = z.open(max(z.infolist(), key=lambda x: x.file_size))
        else: f.seek(0)
        n = 0; C = collections.defaultdict(collections.Counter); H = None
        for b in f:
            l = b.decode("utf-8", "replace").rstrip("\r\n"); n += 1
            if n == 1: print("header", l); H = re.split(r"[,;|]", l); sep = max(",;|", key=l.count); continue
            if n < 4: print("shape", shape(l))
            v = l.split(sep)
            for a, x in list(zip(H, v))[1:]:
                if len(C[a]) < 400: C[a][x[:60]] += 1
                elif x[:60] in C[a]: C[a][x[:60]] += 1
            C["first two"][v[0].strip('"')[:2]] += 1
        print("rows", n)
        for a in C: print("  ", a, C[a].most_common(14))
    if k == "py":
        h = page("https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias"); L = sorted(set(re.findall(r'href="([^"]*/ruc\d\.zip/[^"]*)"', h))); print("py files", len(L)); c = collections.Counter(); s = collections.Counter(); n = 0
        for i, u in enumerate(L):
            z = zipfile.ZipFile(fetch(urllib.parse.urljoin("https://www.dnit.gov.py/", u.replace("&amp;", "&")), f"py{i}.zip"))
            for m in z.infolist():
                if i == 0: print(m.filename, m.file_size)
                for j, b in enumerate(z.open(m)):
                    l = b.decode("utf-8", "replace").rstrip("\r\n"); n += 1
                    if i == 0 and j < 3: print("shape", shape(l))
                    p = l.split("|"); c["company" if re.match(r"80\d{6}$", p[0]) else "other"] += 1; s[p[4] if len(p) > 4 else "?"] += 1
        print("py rows", n, dict(c), s.most_common(12))
    if k == "do":
        for u in ("https://dgii.gov.do/app/WebApps/Consultas/RNC/RNC_CONTRIBUYENTES.zip", "https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip"):
            try: z = zipfile.ZipFile(fetch(u, u.split("/")[-1]))
            except SystemExit as e: print(e); continue
            for i in z.infolist(): print("do", i.filename, i.file_size, i.date_time)
            c = collections.Counter(); s = collections.Counter(); n = 0
            for b in z.open(max(z.infolist(), key=lambda x: x.file_size)):
                l = b.decode("latin-1").rstrip("\r\n"); n += 1
                if n < 4: print("shape", shape(l))
                p = re.split(r"\|", l) if "|" in l else l.split('","'); c[len(re.sub(r"\D", "", p[0]))] += 1; s[tuple(x.strip(' "')[:22] for x in p[-2:])] += 1
            print("do rows", n, c.most_common(6), s.most_common(15))
def shapes(k):   # two more tax offices, Pakistan and Slovenia. Letters and figures are masked before anything is printed: only the form of a line and the counts are seen
    U = {"pk": "https://www.fbr.gov.pk/download-atl/132041", "si": "https://www.fu.gov.si/e_storitve/seznami_davcnih_zavezancev"}[k]; h = page(U)
    L = [urllib.parse.urljoin(U, x.replace("&amp;", "&")) for x in sorted(set(re.findall(r"""href=["']([^"']+\.(?:zip|xlsx|csv|rar)[^"']*)["']""", h, re.I)))]; print(k, "files linked on the page", len(L), [u.rsplit("/", 1)[-1][:60] for u in L][:20], flush=True)
    for i, u in enumerate(L[:5]):
        try: p = fetch(u, f"{k}{i}")
        except SystemExit: print("not given", i); continue
        print("file", i, os.path.getsize(p), "zip" if zipfile.is_zipfile(p) else "plain")
        if not zipfile.is_zipfile(p): continue
        z = zipfile.ZipFile(p)
        for m in z.infolist()[:4]:
            c = collections.Counter(); w = collections.Counter(); n = 0
            if m.filename.lower().endswith((".csv", ".txt")):
                for l in z.open(m):
                    l = l.decode("utf-8", "replace").rstrip("\r\n"); n += 1; c[len(re.sub(r"\D", "", re.split(r"[,;|\t]", l)[0]))] += 1; w[len(re.split(r"[,;|\t]", l))] += 1
                    if n in (5, 6): print("   form", shape(l))
            elif m.filename.lower().endswith(".xlsx") or m.filename.startswith("xl/"): 
                if m.filename.startswith("xl/"): continue
                import openpyxl; b = openpyxl.load_workbook(io.BytesIO(z.read(m)), read_only=True)
                for s_ in b.worksheets:
                    s_.reset_dimensions()
                    for r in s_.iter_rows(values_only=True):
                        r = [str(x or "").strip() for x in r]; n += 1; c[tuple(len(re.sub(r"\D", "", x)) for x in r[:2])] += 1; w[sum(bool(x) for x in r)] += 1
                        if n in (5, 6): print("   form", [shape(x)[:60] for x in r[:8]])
            print("  lines", n, "figures in the first field", c.most_common(6), "fields", w.most_common(4), flush=True)
def portal():   # the India Data Portal (Indian School of Business): which files it lists about companies, with size, day and licence
    import json; B = "https://ckandev.indiadataportal.com/api/3/action/"; g = lambda p: json.loads(page(B + p))["result"]
    for q in ("company registrations", "udyam", "msme", "llp", "enterprises", "directors", "gst", "epfo"):
        r = g("package_search?rows=8&q=" + urllib.parse.quote(q)); print("##", q, r["count"])
        for p in r["results"]:
            print("  ", p["name"], "|", (p.get("organization") or {}).get("title"), "|", len(p["resources"]), "files")
            for x in p["resources"][:12] if q in ("company registrations", "udyam", "msme", "llp") else []: print("      ", x.get("name", "")[:70], x.get("format"), x.get("size"), x.get("license") or x.get("licence") or p.get("license_title"), str(x.get("last_modified"))[:10], x["url"][-70:], flush=True)
def korea():   # does the Korean government's own download site answer this machine? Its robots file is read first; one small file is asked for, and only its size and headings are looked at
    for u in ("https://file.localdata.go.kr/robots.txt", "https://file.localdata.go.kr/file/martial_arts_dojo/info"):
        r = subprocess.run(["curl", "-sSL", "-m", "60", "-A", UA["User-Agent"], "-w", "\n%{http_code} %{size_download} %{url_effective}", u], capture_output=True); t = r.stdout.decode("utf-8", "replace"); print(u, "curl", r.returncode, r.stderr[-120:].decode("utf-8", "replace"), t.rsplit("\n", 1)[-1])
        if u.endswith("robots.txt"): print(t[:600] if "<html" not in t.lower() else "a page, no robots file")
        else: print(sorted(set(re.findall(r"""(?:href|action|src)=["']([^"']*(?:down|file|csv|xls)[^"']*)["']""", t, re.I)))[:20], re.findall(r"""(?:fetch|location\.href|open)\(["'`]([^"'`]+)""", t)[:10])
def heads():   # Slovenia: the names of the columns only, never a line of the list
    U = "https://www.fu.gov.si/e_storitve/seznami_davcnih_zavezancev"; h = page(U)
    for x in sorted(set(re.findall(r"""href=["']([^"']+zavezanci_(?:PO|DEJ|FO)[^"']*csv\.zip)["']""", h, re.I))):
        z = zipfile.ZipFile(fetch(urllib.parse.urljoin(U, x), "si.zip")); os.unlink(f"{T}/si.zip")
        for m in z.infolist():
            c = collections.Counter(); n = 0
            for i, l in enumerate(z.open(m)):
                l = l.decode("utf-8-sig", "replace").strip()
                if i == 0: print(m.filename, m.file_size, "columns:", l if not re.search(r"\d{3}", l) else "no heading"); continue
                n += 1; c[l.count(";") + 1] += 1
                if i in (2, 3): print("   form", shape(l))
            print("   lines", n, "fields", c.most_common(3))
if __name__ == "__main__" and sys.argv[1] == "heads": heads()
if __name__ == "__main__" and sys.argv[1] == "korea": korea()
if __name__ == "__main__" and sys.argv[1] == "portal": portal()
if __name__ == "__main__" and sys.argv[1] == "shapes": shapes(sys.argv[2])
if __name__ == "__main__" and sys.argv[1] == "look": look(sys.argv[2])
