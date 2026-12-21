import urllib.request, zipfile, io, csv, collections
def head(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=60); print("HEAD", u, r.status, r.headers.get("Content-Length"), r.headers.get("Content-Type"))
    except Exception as e: print("HEAD", u, "ERR", repr(e)[:150])
for u in ["https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_csv.zip", "https://www.inegi.org.mx/contenidos/masiva/denue/denue_09_csv.zip",
          "https://www.inegi.org.mx/contenidos/masiva/denue/2025_11/denue_00_csv.zip"]: head(u)
try:
    b = urllib.request.urlopen(urllib.request.Request("https://www.inegi.org.mx/contenidos/masiva/denue/denue_09_csv.zip", headers={"User-Agent": "Mozilla/5.0"}), timeout=600).read()
    z = zipfile.ZipFile(io.BytesIO(b)); print("files", [(i.filename, i.file_size) for i in z.infolist()][:10])
    f = [i for i in z.namelist() if i.lower().endswith(".csv") and "diccionario" not in i.lower()][0]
    rd = csv.reader(io.TextIOWrapper(z.open(f), encoding="latin-1")); h = next(rd); print("header", h)
    n = 0; rs = 0; forms = collections.Counter()
    ri = [x.lower() for x in h].index("raz_social")
    for r in rd:
        n += 1
        if r[ri].strip(): rs += 1; forms[" ".join(r[ri].upper().split()[-3:])] += 1
    print("rows", n, "with raz_social", rs); print("top endings", forms.most_common(25))
except Exception as e: print("ERR", repr(e)[:200])
