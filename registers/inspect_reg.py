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
w = openpyxl.load_workbook(dl("https://mercadodevalores.supercias.gob.ec/reportes/excel/directorio_companias.xlsx", "/tmp/ec.xlsx"), read_only=True); s = w.worksheets[0]; s.reset_dimensions(); k = 0; C = collections.defaultdict(collections.Counter); H = None
for r in s.iter_rows(values_only=True):
    k += 1
    if H is None:
        if len([x for x in r if x is not None]) > 8: H = [str(x) for x in r]; print("EC head", k, H)
        continue
    if k < 9: print("EC kinds", [type(x).__name__ + str(len(str(x))) for x in r])
    if k < 80000:
        for i, x in enumerate(r): C[i][str(x)[:40]] += 1
print("EC rows", k); print("EC", {H[i]: v.most_common(12) for i, v in C.items() if len(v) < 90})
