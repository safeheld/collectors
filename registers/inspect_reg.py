# headers and counts of four further national registers (no personal values) 
import subprocess, functools, re, json, zipfile, io, collections 
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36" 
def dl(u, f): subprocess.run(["curl", "-sSLk", "--retry", "4", "--max-time", "900", "-A", UA, "-o", f, u]); return f 
import sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "openpyxl"]); import openpyxl 
def book(f, tag, n=6): 
    w = openpyxl.load_workbook(f, read_only=True) 
    for s in w.worksheets[:3]: 
        k = 0; C = collections.defaultdict(collections.Counter) 
        for r in s.iter_rows(values_only=True): 
            k += 1 
            if k <= n: print(tag, s.title, k, [str(x)[:28] for x in r if x is not None][:40] if not any(re.search(r"\d{6}", str(x)) for x in r) else ["kinds"] + [type(x).__name__ + str(len(str(x))) for x in r][:40]) 
            elif k < 60000: 
                for i, x in enumerate(r): C[i][str(x)[:24]] += 1 
        print(tag, s.title, "rows", k, {i: v.most_common(7) for i, v in C.items() if len(v) < 60}) 
book(dl("https://mercadodevalores.supercias.gob.ec/reportes/excel/directorio_companias.xlsx", "/tmp/ec.xlsx"), "EC", 5) 
t = subprocess.run(["curl", "-sSLk", "-A", UA, "https://dataset.gov.md/ro/dataset/11736-date-din-registrul-de-stat-al-unitatilor-de-drept-privind-intreprinderile-inregistrate-in-repu"], capture_output=True).stdout.decode("utf8", "replace") 
L = re.findall(r'href="([^"]+\.(?:xlsx|csv|zip|xls))"', t); print("MD last", L[-5:]); book(dl(L[-1], "/tmp/md.xlsx"), "MD", 4) 
z = zipfile.ZipFile(dl("https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", "/tmp/do.zip")); print("DO", z.namelist()) 
b = z.open(z.namelist()[0]).read().decode("latin-1").split("\n"); C = collections.defaultdict(collections.Counter); print("DO rows", len(b)) 
for r in b: 
    x = r.strip("\r").split("|"); C["cols"][len(x)] += 1; C["idlen"][len(x[0])] += 1 
    for i in range(3, len(x)): 
        if len(C[i]) < 400: C[i][x[i][:30]] += 1 
print("DO", {k: v.most_common(8) for k, v in C.items()}) 
h = subprocess.run(["curl", "-sSLk", "-D", "-", "--max-time", "60", "-A", UA, "https://sudreg-data.gov.hr/api/javni/subjekti?limit=2"], capture_output=True).stdout.decode("utf8", "replace"); print("HR", re.sub(r"(ime|prezime)[^,]*,", "", h[:1800].replace("\n", " "))) 
p = subprocess.run(["curl", "-sSLk", "--max-time", "60", "-A", UA, "https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias"], capture_output=True).stdout.decode("utf8", "replace"); print("PY", re.findall(r'href="([^"]+ruc[^"]*\.zip[^"]*)"', p)[:4]) 
