"""Prints the column headers of one recent DIAN import declaration file (no data values)."""
import re, os, tempfile, urllib.request, py7zr, zipfile, openpyxl
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
html = get("https://www.dian.gov.co/dian/cifras/Paginas/Registro-de-las-Declaraciones-de-Impo-Expo.aspx").decode("utf-8", "ignore")
links = [l for l in re.findall(r'href="([^"]+\.zip)"', html, re.I) if os.environ.get("PROBE", "importaciones") in urllib.request.unquote(l.rsplit("/", 1)[-1]).lower()]
print("import files", len(links))
for l in sorted(links, key=lambda x: (os.environ.get("PROBE_YEAR", "2025") not in x, x))[:1]:
    u = (l if l.startswith("http") else "https://www.dian.gov.co" + l).replace(" ", "%20"); print("file", urllib.request.unquote(u.rsplit("/", 1)[-1]))
    d = tempfile.mkdtemp(); p = d + "/a"; open(p, "wb").write(get(u))
    (zipfile.ZipFile(p).extractall(d + "/x") if open(p, "rb").read(2) == b"PK" else py7zr.SevenZipFile(p).extractall(d + "/x"))
    for root, _, fs in os.walk(d + "/x"):
        for f in fs:
            print("member", f, flush=True)
            if f.lower().rsplit(".", 1)[-1] in ("csv", "txt", "dat"):
                print("row 0", open(os.path.join(root, f), "rb").readline()[:6000].decode("latin-1"), flush=True)
            if f.lower().endswith(".xlsx"):
                ws = openpyxl.load_workbook(os.path.join(root, f), read_only=True).worksheets[0]; ws.reset_dimensions()
                for i, r in enumerate(ws.iter_rows(values_only=True)):
                    print("row", i, [str(h)[:40] for h in r if h is not None and not str(h).replace('.', '').isdigit()][:200], flush=True); 
                    if i >= 0: break
# imports
